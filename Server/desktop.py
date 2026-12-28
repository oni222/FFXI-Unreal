"""Console-free, six-seat launcher. Keep the account state in this process."""
import ctypes
import json
import msvcrt
import os
from pathlib import Path
from multiprocessing.connection import Listener
import secrets
import subprocess as sp
import sys
import threading
from play import Link, auth, character, roster, server, seat_folder

root = Path(__file__).resolve().parents[1]
hidden = sp.CREATE_NO_WINDOW


class Session:
    def __init__(self,second=False):
        self.second=second
        self.account = self.link = None
        self.choices = {}
        self.page = 0

    remote=None
    def request(self, action, *fields):
        if self.remote:
            result=self.remote.call(action,*fields)
            self.page=result[0]
            self.link=self.remote if self.page==6 else None
            return result
        if self.link and action=="logout":
            link,self.link=self.link,None
            link.close()
            action="roster"
        if self.link:
            raise ValueError("Already playing")
        if action in ("back", "signup"):
            self.account = None
            self.choices = {}
            self.page = int(action == "signup")
            return [self.page, "", []]
        if action in ("login", "register"):
            name, password = fields
            self.account = None
            if action == "register":
                auth(name, password, True)
            self.account = auth(name, password)
            action = "roster"
        if not self.account:
            raise ValueError("Please sign in again.")
        if action == "new":
            self.page = 3
            return [3, "", []]
        if action == "create":
            character(self.account, fields[0], fields[1] == "1", fields[2:3] == ("1",), fields[3:4] == ("1",))
            action = "roster"
        if action == "roster":
            self.choices = roster(self.account)
            self.page = 2
            return [2, "", list(self.choices.values())]
        if self.page == 2 and action.isdecimal() and int(action) < len(self.choices):
            char = list(self.choices)[int(action)]
            self.link = Link(self.account, char, self.second)
            return [6, "", []]
        raise ValueError("Choose a character from this account.")

    def serve(self, listener, startup):
        try:
            with listener.accept() as pipe:
                ready = False
                while True:
                    if not ready:
                        ready = startup is None or startup.wait() == 0
                        if ready and not self.remote and not (server/"rill-dialog.json").exists():
                            import runpy
                            runpy.run_path(str(root/"Server/dialog.py"))
                        result = [0, "", []] if ready else [5, "Server startup failed. Check the local server logs.", []]
                    else:
                        try:
                            result = self.request(*json.loads(pipe.recv_bytes(1024)))
                        except (ValueError, RuntimeError, OSError) as exc:
                            message = str(exc) if isinstance(exc, ValueError) else "Server unavailable. Try again."
                            if message.startswith("AirSkyBoat rejected"):
                                message = "Account unavailable. Try another name." if self.page == 1 else "Check your account name and password."
                            result = [self.page, message, list(self.choices.values())]
                    pipe.send_bytes(json.dumps(result).encode())
                    if not ready:
                        pipe.recv_bytes(128)
                        startup = start_server()
        except (EOFError, OSError, KeyError, RuntimeError):
            return


def start_server():
    return sp.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                     "-File", root/"Server/Start.ps1"], cwd=root, creationflags=hidden,
                    stdout=sp.DEVNULL, stderr=sp.DEVNULL, stdin=sp.DEVNULL)


def launch(editor):
    import contextlib
    with contextlib.ExitStack() as locks:
        alias=os.getenv('RILL_SSH_HOST')
        folders=(server/'remote'/'second',) if alias else tuple(map(seat_folder,range(6)))
        for folder in folders:
            folder.mkdir(exist_ok=True)
            lock=locks.enter_context((folder/"rill.lock").open("a+b"))
            try:
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
                break
            except OSError: pass
        else: raise RuntimeError("All available seats are occupied.")
        session = Session(folders.index(folder))
        address = r'\\.\pipe\Rill-' + secrets.token_hex(16)
        key = secrets.token_bytes(32)
        with Listener(address, family="AF_PIPE", authkey=key) as listener:
            if alias:
                from remote import Stream
                session.remote=Stream(folder,alias)
                locks.callback(session.remote.close)
                startup=None
            else:
                startup = start_server()
            worker = threading.Thread(target=session.serve, args=(listener, startup), daemon=True)
            worker.start()
            args = [editor, root/"Rill.uproject", "/Game/Sandy/SouthernSanDoria", "-game",
                    "-windowed", "-ResX=1280", "-ResY=720", "-nop4", "-stdout",
                    "-FullStdOutLogOutput", "-RillLocal", "-RillLogin"]
            env = dict(os.environ, RILL_PIPE=address, RILL_KEY=key.hex(), RILL_FEED=str(folder/"rill-npcs.tsv"))
            env.pop("RILL_CITY", None)
            try:
                with sp.Popen(args, env=env, cwd=root, creationflags=hidden, stdin=sp.DEVNULL,
                              stdout=sp.PIPE, stderr=sp.STDOUT, text=True, errors="replace") as game:
                    try:
                        for line in game.stdout:
                            link=session.link
                            if link:
                                link.update(line)
                    except Exception:
                        game.terminate()
                        raise
                if game.returncode:
                    raise RuntimeError("Unreal closed unexpectedly. Check Saved/Logs/Rill.log.")
            finally:
                if session.link and not session.remote:
                    session.link.close()


if __name__ == "__main__":
    try:
        launch(sys.argv[1])
    except Exception as exc:
        ctypes.windll.user32.MessageBoxW(None, str(exc) if isinstance(exc, RuntimeError) else
            "Unable to start the local client. Check your Unreal and AirSkyBoat installations.", "Rill", 16)
