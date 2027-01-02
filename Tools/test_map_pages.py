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
            x,h,y=entry
            for altitude in (None,-h*100):
                a,b=nav.project(zone,x*100,y*100,altitude)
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

    def test_garden_quadrants_with_missing_page(self):
        pages={35:[3501,3503,3504]}
        with patch.dict(nav.LAYOUT,pages),patch.dict(nav.PAGES,pages):
            self.assertEqual(nav.map_floor(35,42000,38000),1)
            self.assertEqual(nav.map_floor(35,42000,-34000),2)
            self.assertFalse(nav.has_position(35,nav.map_floor(35,-42000,-34000)))
            self.assertEqual(nav.project(35,42000,38000),(256,272))

    def test_hall_of_the_gods_north_approach(self):
        # The north exit from Ru'Aun Gardens projects above the parchment.
        # Keep the compass working and avoid a fictitious A-1 or H-1 marker.
        ui=nav.u
        loc=NS(x=.5,y=36201.8,z=164)
        ui.GameplayStatics.get_player_pawn.return_value.get_actor_location.return_value=loc
        ui.GameplayStatics.get_player_camera_manager.return_value.get_camera_rotation.return_value.yaw=0
        c=NS(clock=0,world=None,travel=NS(zone=251),enemies={})
        menu=NS(tab='Map',index=0,view=None,settings={'Compass':True})
        navigation=nav.Navigation()
        def press(key):
            navigation.update(c,None,menu,key)
            return ui.RillLogin.navigate.call_args.args
        with patch.dict(nav.PAGES,{251:[25100]}):
            self.assertEqual(press('cmd0')[3:5],([], ''))
            self.assertFalse(navigation.pin)
            self.assertIn('outside this map',menu.view[7])
            menu.tab=None
            self.assertRegex(press(None)[4],r'^\d\d:\d\d$')
            menu.tab='Map'
            loc.y=25073.1
            self.assertEqual(press('cmd1')[3:5],([], ''))
            loc.y=14931.6
            self.assertEqual(len(press('cmd0')[3]),2)

    def test_tower_floors(self):
        # Repeated floor plans and the three lower shafts, in upward metres.
        for zone,x,y,height,page in [
            (184,460,20,-16,15),(184,460,20,0,1),(184,460,20,16,2),(184,460,20,32,3),
            (157,20,20,48,4),(157,20,20,64,5),(157,20,20,80,6),
            (157,-420,20,96,7),(157,-420,20,112,8),(157,-420,20,128,9),
            (158,-300,20,144,1),(158,-300,20,160,2),(158,-300,20,176,3),
            (158,-291.555,27.635,109.008,4),(158,12.098,27.683,102.408,5),
            (158,251.863,27.592,40.981,6)]:
            with self.subTest(zone=zone,page=page):
                floor=nav.map_floor(zone,x*100,y*100,height*100)
                self.assertEqual(nav.LAYOUT[zone][floor],zone*100+page)
        # Without a Z measurement preserve the existing XY-only lookup.
        self.assertEqual(nav.map_floor(184,46000,2000),0)
        with patch.dict(nav.LAYOUT,{184:[18402,18415]}):
            self.assertEqual(nav.map_floor(184,46000,2000,-1600),1)

    def test_multilevel_gates(self):
        # Horizontal X/Z and vertical Y from the server's zonelines.
        for zone,x,y,h,page in [
            (143,4.923,59.551,-2.383,1),(143,114.483,-140,-42,3),
            (147,-297.109,96.002,.008,1),(147,-34.844,59.775,22.357,15),
            (92,-297.109,96.002,.008,1),(145,-135.904,-300.668,-5.788,1),
            (155,62.014,-19.989,-1.907,1),(162,-555.996,59.989,-71.691,4)]:
            with self.subTest(zone=zone,page=page):
                floor=nav.map_floor(zone,x*100,y*100,-h*100)
                self.assertEqual(nav.LAYOUT[zone][floor],zone*100+page)
        self.assertEqual(nav.project(143,12000,2000,1600),(256,280))
        self.assertEqual(nav.project(143,12000,2000,3200),(256,264))

    def test_section_landmarks(self):
        # Gate, NPC and monster coordinates in world metres, with positive
        # heights upward. The pawn's capsule centre is above the floor.
        for zone,x,y,h,page,px,py in [
            (26,7.424,155.009,31.201,2,278,164), # Lufaise Meadows
            (26,-46.465,158.105,32.599,2,235,162),
            (26,27.971,43.735,14.068,3,278,221), # Phomiuna Aqueducts
            (26,-.173,-39.706,9.572,3,256,288),
            (26,73.59,38.87,36.15,1,315,225),    # Home Point #3
            (42,-98.199,.039,26.751,2,193,288),
            (42,23.871,44.276,12.546,3,275,221),
            (167,99.978,72.867,25.647,15,256,198),
            (167,128,64.037,25.5,15,278,205),    # Cell Door
            (167,-380,-237.249,9.351,16,136,303),
            (167,-140.013,-218.379,-16.919,17,232,295),
            (204,99.98,275.993,1.768,15,296,162),
            (204,-97.576,219.98,15.905,14,217,184), # Strange Apparatus
            (204,-180.003,-196.945,25.671,1,184,351),
            (151,-239.447,-19.98,1.813,1,192,264),
            (99,-239.447,-19.98,1.813,1,192,264),
            (151,-162.895,-139.923,-22.136,15,223,312),
            (151,-100,-45,74,4,248,226),          # Brass Door
            (151,-101,-84,39,3,248,290),
            (151,59,-152,1,5,264,253),(99,-210,143,1,6,268,247),
            (161,412.02,-19.964,13.611,1,325,264),
            (138,-181.969,19.995,35.542,2,199,248),
            (161,-37.26,34.977,-18.5,16,257,242),
            (138,91,175,8,3,308,186)]:
            with self.subTest(zone=zone,x=x,y=y,page=page):
                for height in (h*100,h*100+91):
                    floor=nav.map_floor(zone,x*100,y*100,height)
                    self.assertEqual(nav.LAYOUT[zone][floor],zone*100+page)
                    a,b=nav.project(zone,x*100,y*100,height)
                    self.assertAlmostEqual(a,px,delta=.6)
                    self.assertAlmostEqual(b,py,delta=.6)

    def test_scan_and_pins_stay_on_their_floor(self):
        ui=nav.u
        loc=NS(x=46000,y=2000,z=1691)
        ui.GameplayStatics.get_player_pawn.return_value.get_actor_location.return_value=loc
        ui.GameplayStatics.get_player_camera_manager.return_value.get_camera_rotation.return_value.yaw=0
        c=NS(clock=0,world=None,travel=NS(zone=184),enemies={},
             radar=[(0,1,'',46000,2000,0,0),(0,2,'',46000,2000,1600,0)])
        menu=NS(tab='Map',index=0,view=None,settings={'Compass':True})
        navigation=nav.Navigation()
        def press(key):
            navigation.update(c,None,menu,key)
            code,_,_,points,*_=ui.RillLogin.navigate.call_args.args
            return code,len(points)
        with patch.object(nav,'PAGES',{184:[18401,18402,18403,18415]}):
            self.assertEqual(press(None),(28402,1))
            self.assertEqual(press('cmd0'),(28402,2))
            self.assertEqual(press('cmd1'),(28402,3))
            self.assertEqual(press('cmd2'),(28403,0))
            menu.tab=None
            press(None)
            loc.z=3291
            menu.tab='Map'
            self.assertEqual(press(None),(28403,1))
            loc.z=1691
            c.clock+=1
            self.assertEqual(press(None),(28402,2))
            self.assertEqual(press('cmd2'),(28403,0))
            loc.z=91
            c.clock+=1
            self.assertEqual(press(None),(28403,0))

    def test_missing_garden_page_menu(self):
        ui=nav.u
        loc=NS(x=-42000,y=-34000,z=0)
        ui.GameplayStatics.get_player_pawn.return_value.get_actor_location.return_value=loc
        ui.GameplayStatics.get_player_camera_manager.return_value.get_camera_rotation.return_value.yaw=0
        c=NS(clock=0,world=None,travel=NS(zone=35,routes={(35,230):()}),enemies={})
        menu=NS(tab='Map',index=0,view=None,settings={'Compass':True})
        navigation=nav.Navigation()
        pages={35:[3501,3503,3504]}
        with patch.multiple(nav,PAGES=pages,LAYOUT=pages,NO_MAP=True):
            def press(key):
                navigation.update(c,None,menu,key)
                return ui.RillLogin.navigate.call_args.args
            self.assertEqual(press('cmd0')[0],23900)
            self.assertFalse(navigation.pin)
            helptext=ui.RillLogin.character_panel.call_args.args[7]
            self.assertIn('Map unavailable',helptext)
            self.assertNotIn('4/3',helptext)
            for expected in (13501,13503,13504,230,231,100,23900,13501):
                args=press('cmd2')
                self.assertEqual(args[0],expected)
                self.assertFalse(args[3])
            menu.tab=None
            radar=press(None)
            self.assertRegex(radar[4],r'^\d\d:\d\d$')
            self.assertEqual(len(radar[3]),1)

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
