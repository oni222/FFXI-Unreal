"""Map importer and client navigation checks, run without starting Unreal."""
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock,patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Content/Python'))
from map_pages import map_origin,share_pages

with patch.dict(sys.modules,{'unreal':MagicMock()}):
    import client_navigation as nav


class MapTests(unittest.TestCase):
    def test_expansion_record(self):
        data=bytearray(256)
        data[17:33]=data[-128:-112]=b'ex2_datam_035_01'
        struct.pack_into('<10h',data,len(data)-92,-424,-424,88,-424,-424,88,88,88,512,512)
        self.assertEqual(map_origin(data),(424,424))
        data[-92]=0
        self.assertIsNone(map_origin(data))

    def test_gates(self):
        # Server zonelines in metres and corresponding 512 px map exits.
        for zone,x,y,px,py in [(48,120,40,368,240),(244,-104.576,187.365,188,154),
                               (245,-121.659,-198.247,191,367),(246,-158.194,97.573,177,178),
                               (246,52.497,-.004,346,256),(34,-20,-355.482,256,270)]:
            a,b=nav.project(zone,x*100,y*100)
            self.assertAlmostEqual(a,px,delta=1)
            self.assertAlmostEqual(b,py,delta=1)

    def test_shared_maps(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            pages={22000:'ferry',18500:'city',18600:'other',29500:'native'}
            origins={18500:(144,216)}
            for key in pages: (folder/f'{key}.png').write_bytes(str(key).encode())
            share_pages(folder,pages,origins)
            self.assertEqual(pages[22700],'ferry')
            self.assertNotIn(22700,origins)
            self.assertEqual(origins[29400],origins[18500])
            self.assertEqual(nav.page_projection(294,18500),nav.page_projection(185,18500))
            self.assertEqual((folder/'29500.png').read_bytes(),b'29500')

    def test_entries(self):
        import json
        zones=json.loads(Path(nav.__file__).with_name('zones.json').read_text())
        for zone,pages in nav.LAYOUT.items():
            if not any(p in nav.ORIGINS for p in pages): continue
            entry=zones[str(zone)].get('entry')
            if not entry: continue
            x,_,y=entry
            a,b=nav.project(zone,x*100,y*100)
            self.assertTrue(0<=a<512 and 0<=b<512,(zone,a,b))

    def test_port_and_ronfaure(self):
        # Port entrance, auction counters and the two eastern forest exits.
        for zone,x,z,px,py in [(232,-107.682,-132.215,186,314),(232,-10.014,-159.593,264,336),
                               (101,-16.472,140.003,197,220),(101,81.582,-199.921,216,288)]:
            a,b=nav.project(zone,x*100,z*100)
            self.assertAlmostEqual(a,px,delta=.6)
            self.assertAlmostEqual(b,py,delta=.6)

    def test_overlapping_page_edge(self):
        # The first page's centre is nearer but its bottom edge is too far north.
        with patch.dict(nav.LAYOUT,{28:[2801,2802]}):
            self.assertEqual(nav.map_floor(28,-16408.4,-31871.2),1)
            self.assertEqual(nav.project(28,-16408.4,-31871.2),(44.7328,510.9696))

    def test_menu(self):
        ui=nav.u
        loc=NS(x=-42000,y=38000)
        ui.GameplayStatics.get_player_pawn.return_value.get_actor_location.return_value=loc
        ui.GameplayStatics.get_player_camera_manager.return_value.get_camera_rotation.return_value.yaw=0
        c=NS(clock=0,world=None,travel=NS(zone=6,routes={(6,35):()}),enemies={})
        menu=NS(tab='Map',index=0,view=None,settings={'Compass':True})
        navigation=nav.Navigation()
        with patch.object(nav,'PAGES',{35:[3501,3502,3503,3504]}),patch.object(nav,'NO_MAP',True):
            def press(key):
                navigation.update(c,None,menu,key)
                return ui.RillLogin.navigate.call_args.args
            self.assertEqual(press(None)[0],23900)
            self.assertFalse(press('cmd0')[3])
            self.assertFalse(navigation.pin)
            menu.tab=None
            radar=press(None)
            self.assertRegex(radar[4],r'^\d\d:\d\d$')
            self.assertEqual(len(radar[3]),1)
            menu.tab='Map'
            self.assertEqual([press('cmd2')[0] for i in range(8)],
                             [13501,13502,13503,13504,230,231,100,23900])
            c.travel.zone=35
            self.assertEqual(len(press('cmd0')[3]),2)
            c.radar=[('',1,'',-42000,38000,0,0),('',2,'',42000,38000,0,0)]
            self.assertEqual(len(press('cmd1')[3]),3)
            self.assertEqual(len(press('cmd2')[3]),0)


if __name__=='__main__': unittest.main()
