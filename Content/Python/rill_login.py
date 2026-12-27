"""Slate login flow. The desktop host owns the local game session."""
import os
import json
import unreal as u
from multiprocessing.connection import Client


class Login:
    def __init__(self):
        address = os.environ.pop("RILL_PIPE")
        self.pipe = Client(address, family="AF_PIPE", authkey=bytes.fromhex(os.environ.pop("RILL_KEY")))
        self.world = None
        self.waiting = True
        self.city = None

    def tick(self, dt):
        if self.city:
            self.city.tick(dt)
            if self.city.menu.logout:
                import city_live
                world=self.city.world
                self.city=city_live.live=None
                self.world=None
                self.waiting=True
                self.pipe.send_bytes(json.dumps(["logout"]).encode())
                u.GameplayStatics.open_level(world,"/Game/Sandy/SouthernSanDoria")
            return
        if not self.world:
            world = next((w for w in u.ObjectIterator(u.World) if w.get_name()=="SouthernSanDoria"), None)
            if not world or not u.GameplayStatics.get_player_controller(world, 0):
                return
            self.world = world
            u.RillLogin.present(4, "Starting AirSkyBoat on this PC...", [])
        request = list(u.RillLogin.consume())
        if request and request[0] == "exit":
            u.RillLogin.dismiss()
            u.SystemLibrary.execute_console_command(self.world, "quit")
            return
        if not self.pipe:
            return
        try:
            if self.waiting and self.pipe.poll():
                page, message, names = json.loads(self.pipe.recv_bytes(65536))
                self.waiting = False
                if page == 6:
                    import city_live
                    self.city = city_live.City(os.environ["RILL_FEED"])
                    city_live.live = self.city
                    u.RillLogin.dismiss()
                    u.log("Rill entered world")
                    return
                u.RillLogin.present(page, message, names)
                u.log("Rill menu page " + str(page))
            elif request and not self.waiting:
                self.pipe.send_bytes(json.dumps(request).encode())
                self.waiting = True
                u.RillLogin.present(4, "Connecting to AirSkyBoat...", [])
        except (OSError, EOFError):
            self.pipe = None
            u.RillLogin.present(4, "Connection closed. Exit and reopen the desktop shortcut.", [])
