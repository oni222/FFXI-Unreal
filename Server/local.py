"""Prepare an isolated, loopback-only AirSkyBoat development build on Windows."""
import os, subprocess as sp, shutil, secrets, time, sys
from pathlib import Path

home = Path(os.environ["LOCALAPPDATA"]) / "RillASB"
server = home / "server"
binpath = home / "mariadb-11.4.14-winx64/bin"
data = home / "data"
port = 33316
pin = "6aaefe352ad86e5b876b839a498bb78873709152"

def attach():
    # A local map process hosts every region on the same desktop as Unreal.
    # Give global NPC updates headroom without removing the hang watchdog
    # or changing the timeout on the account, search or world services.
    kernel=server/"src/common/kernel.cpp"
    code=kernel.read_bytes()
    if b'rillWatchdogTimeout' not in code:
        before=b'auto watchdog = Watchdog(2000ms, [&]()'
        after=(b'const auto rillWatchdogTimeout = std::string(argv[0]).find("xi_map") != std::string::npos ? 10000ms : 2000ms;\n'
               b'        auto watchdog = Watchdog(rillWatchdogTimeout, [&]()')
        report=b'ShowCritical("Process main tick has taken 2000ms or more.");'
        if code.count(before)!=1 or code.count(report)!=1: raise RuntimeError("Unknown AirSkyBoat watchdog")
        kernel.write_bytes(code.replace(before,after).replace(report,
            b'ShowCritical("Process main tick has taken %u ms or more.", static_cast<unsigned>(rillWatchdogTimeout.count()));'))
    p=server/"src/map/map.cpp"
    raw=p.read_bytes()
    shutil.copyfile(Path(__file__).with_name("rill_training.h"),p.with_name("rill_training.h"))
    p.touch()  # MSBuild may miss changes to the injected header.
    if b'#include "rill_training.h"' not in raw:
        marker=b'    CTaskMgr::getInstance()->AddTask("time_server"'
        assert marker in raw and b'const char* MAP_CONF_FILENAME' in raw
        raw=raw.replace(b'const char* MAP_CONF_FILENAME',b'#include "rill_training.h"\nconst char* MAP_CONF_FILENAME')
        p.write_bytes(raw.replace(marker,b'    CTaskMgr::getInstance()->AddTask("rill", server_clock::now(), nullptr, CTaskMgr::TASK_INTERVAL, rill_tick, 50ms);\n'+marker))

def build(map_only=False):
    if sp.check_output(["git","rev-parse","HEAD"],cwd=server,text=True).strip()!=pin:
        raise RuntimeError("Unexpected AirSkyBoat version")
    for path,old,new in [
        ("src/login/handler.h","asio::ip::tcp::v4(), port","asio::ip::address_v4::loopback(), port"),
        ("src/map/map.cpp","makeBind_udp(INADDR_ANY,","makeBind_udp(0x7F000001u,"),
        ("src/search/search.cpp","getaddrinfo(nullptr,", 'getaddrinfo("127.0.0.1",')]:
        p=server/path
        raw=p.read_bytes()
        if new.encode() not in raw:
            if raw.count(old.encode())!=1: raise RuntimeError(path)
            p.write_bytes(raw.replace(old.encode(),new.encode()))
    attach()
    vs=Path(os.environ["ProgramFiles(x86)"])/"Microsoft Visual Studio"
    ide=sp.check_output([vs/"Installer/vswhere.exe","-latest","-products","*","-requires","Microsoft.VisualStudio.Component.VC.Tools.x86.x64","-property","installationPath"],text=True).strip()
    cmake=Path(ide)/"Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe"
    sp.run([cmake,"-S",".","-B","build","-G","Visual Studio 17 2022","-A","x64"],cwd=server,check=True)
    targets=["--target","xi_map"] if map_only else []
    sp.run([cmake,"--build","build","--config","Release","--parallel","6",*targets],cwd=server,check=True)

if __name__=="__main__" and sys.argv[1]=="build": build("--map-only" in sys.argv[2:])

def query(sql, db=None, user="root"):
    cmd=[binpath/"mariadb.exe",f"--defaults-file={home / (user+'.ini')}","-BN","--default-character-set=utf8mb4"]
    if db: cmd.append(db)
    r=sp.run(cmd,creationflags=sp.CREATE_NO_WINDOW,input=sql.encode() if isinstance(sql,str) else sql,stdout=sp.PIPE,stderr=sp.PIPE)
    if r.returncode:
        raise RuntimeError(r.stderr.decode(errors="replace").splitlines()[-1][:140])
    return r.stdout.decode().strip()

def database():
    ini=home/"root.ini"
    if not data.exists():
        pw=secrets.token_hex(24)
        ini.write_text(f"[client]\nuser=root\npassword={pw}\nhost=127.0.0.1\nport={port}\n")
        if sp.call([binpath/"mariadb-install-db.exe",f"--datadir={data}",f"--port={port}",f"--password={pw}"]):
            raise RuntimeError("Database initialization failed")
    if not ini.exists(): raise RuntimeError("Missing local database settings")
    try: query("SELECT 1")
    except RuntimeError:
        with (home/"maria.log").open("ab") as log:
            proc=sp.Popen([binpath/"mariadbd.exe","--no-defaults",f"--datadir={data}",f"--port={port}","--bind-address=127.0.0.1","--console"],stdout=log,stderr=log,creationflags=sp.CREATE_NO_WINDOW)
        for _ in range(60):
            time.sleep(.5)
            if proc.poll()!=None: raise RuntimeError("Check maria.log")
            try: query("SELECT 1"); break
            except RuntimeError: pass
        else: raise RuntimeError("Database not ready")
    if Path(query("SELECT @@datadir")).resolve()!=data.resolve(): raise RuntimeError("Wrong database server")
    if not query("SHOW DATABASES LIKE 'xidb'"):
        pw=secrets.token_hex(20)
        query(f"CREATE DATABASE xidb CHARACTER SET utf8mb4; CREATE USER 'rill'@'127.0.0.1' IDENTIFIED BY '{pw}'; GRANT ALL ON xidb.* TO 'rill'@'127.0.0.1'")
        (home/"rill.ini").write_text(ini.read_text().replace("user=root","user=rill").split("password=")[0]+f"password={pw}\nhost=127.0.0.1\nport={port}\n")
        for src in (server/"settings/default").glob("*.lua"):
            dest=src.parent.parent/src.name
            if dest.exists(): raise RuntimeError("Existing settings")
            text=src.read_text(encoding="utf8")
            if src.name=="network.lua":
                text=text.replace("0.0.0.0","127.0.0.1").replace("3306,",str(port)+",").replace('"root"','"rill"',1).replace('"root"',f'"{pw}"',1)
            dest.write_text(text,encoding="utf8")
        for directory in ["sql","modules/era/sql","modules/era/sql_dynamis"]:
            for file in sorted((server/directory).glob("*.sql")):
                print(file.name,flush=True)
                query(file.read_bytes(),"xidb")
        (home/"schema.ready").touch()
    if not (home/"schema.ready").exists(): raise RuntimeError("Incomplete initial import. Inspect before retrying.")
    print("Tables:",len(query("SHOW TABLES","xidb","rill").splitlines()))

if __name__=="__main__" and sys.argv[1]=="db": database()
