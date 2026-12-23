from pathlib import Path
import sys, tempfile, os, unittest
root=Path(__file__).resolve().parents[1]
sys.path.extend([str(root/".testdeps"),str(root/"Content/Python")])
import snapshot
from records import decode,demo,timeline

class Tests(unittest.TestCase):
    def test_demo(self):
        frames=timeline(b"".join(demo()))
        self.assertEqual(len(frames),482)
        self.assertEqual(frames[0][:2],(0,41))
        self.assertAlmostEqual(frames[0][3],135,places=4)
        self.assertEqual(frames[0][-2:],(100,80))

    def test_corrupt(self):
        for bad in [b"x",bytes(4),next(demo())[:-1],bytes.fromhex("5b020000")]:
            with self.assertRaises(ValueError): list(decode(bad))
        for bad in [b"", b"RILL1\t230\nEND\t1\n",b"RILL1\t230\nEND\t0"]:
            with self.assertRaises(ValueError): snapshot.parse(bad)

    def test_export(self):
        from lupa.luajit21 import LuaRuntime
        lua=LuaRuntime()
        lua.execute("""
        package.preload["modules/module_utils"]=function() end
        Module={new=function(self,name) return self end,
          addOverride=function(self,name,fn) assert(name=='xi.server.onTimeServerTick') tick=fn end}
        calls=0
        function super() calls=calls+1 end
        function IsZoneActive(id) return id==230 end
        p={getPos=function() return {x=2,y=-1,z=3,rot=64} end}
        for k,v in pairs({ID=41,HP=123,MP=45,TP=6,HPP=82,MPP=90}) do
          p['get'..k]=function() return v end
        end
        players={p}
        function GetZone(id) return {getPlayers=function() return players end} end
        """)
        lua.execute((root/"Server/rill.lua").read_text())
        with tempfile.TemporaryDirectory() as d:
            old=os.getcwd()
            try:
                os.chdir(d)
                lua.execute("tick()")
                path=Path("rill-state.tsv")
                self.assertEqual(snapshot.read(path),(230,{41:(200,300,100,64,123,45,6,82,90)}))
                (root/"Saved").mkdir(exist_ok=True)
                (root/"Saved/test.tsv").write_bytes(path.read_bytes())
                lua.execute("players={} tick() assert(calls==2)")
                self.assertEqual(snapshot.read(path),(230,{}))
            finally: os.chdir(old)
if __name__=="__main__": unittest.main()
