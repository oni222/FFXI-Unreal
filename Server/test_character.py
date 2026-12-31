"""Offline contract tests for the local character adapter and desktop bridge."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"Content/Python"))
from character_state import LocalPlayer, parse
from play import Link

FRAME = """RILL1 7 9 Example 1 1 0 0 65 500 25 31 0 0 0 8 7 6 7 5 5 6 12 18 3 3 30
I 0 65535 100 999999999 0 0 0
I 1 12631 1 1 32 1 4194303
I 2 16534 1 1 3 1 2209777
E 5 0 1 12631
END 7""".replace(" ", "\t")


class InventoryTest(unittest.TestCase):
    def test_snapshot(self):
        p = parse(FRAME)
        self.assertEqual(p.gil, 100)
        self.assertEqual(p.vitals, [25,31,0,0,0,3000,65,500])
        self.assertEqual(p.attributes[8], 18)
        self.assertEqual(len(p.inventory), 2)
        self.assertEqual(p.worn(p.inventory[1]), 5)
        self.assertEqual(p.inventory[2].destinations(), [0,1])

    def test_torn_and_invalid(self):
        for data in (FRAME[:-6], FRAME.replace("END\t7", "END\t8"),
                     FRAME.replace("I\t2", "I\t1"), FRAME.replace("E\t5", "E\t16")):
            with self.assertRaises(ValueError):
                parse(data)

    def test_equipment_must_match_bag(self):
        for slot in (1,2,3):
            with self.assertRaises(ValueError):
                parse(FRAME.replace("E\t5\t0\t1\t12631",f"E\t5\t0\t{slot}\t16534"))

    def test_action_routes(self):
        link = Link.__new__(Link)
        for slot in (0,5,15):
            for source in (0,1,80):
                line = LocalPlayer.command(17,slot,source,16534)
                link.update("LogPython: "+line)
                self.assertEqual(link.request, f"17 17719296 6 {165340000+slot*100+source}")
        for line in ("18 17719296 3 100","19 17186822 4 0","20 17187490 2 1"):
            link.update("LogPython: RillTalk "+line)
            self.assertEqual(link.request,line)
        for line in ("21 17719296 3 10000","22 17187490 6 1234567"):
            link.update("LogPython: RillTalk "+line)
            self.assertEqual(link.request,"20 17187490 2 1")
        for line in ("23 17719296 9 160000","24 17719296 10 10000","25 17719296 11 2"):
            link.update("LogPython: RillTalk "+line)
            self.assertEqual(link.request,line)
        for dest,source in ((16,1),(0,81),(-1,0)):
            with self.assertRaises(ValueError):
                LocalPlayer.command(17,dest,source,16534)


class MenuTest(unittest.TestCase):
    def test_field_targeting(self):
        from unittest.mock import MagicMock,patch
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        with TemporaryDirectory() as tmp,patch.dict(sys.modules,{'unreal':MagicMock()}):
            from character_menu import Menu,u
            m=Menu(tmp)
            p=parse(FRAME.replace("END\t7","WS\t1\nEND\t7"))
            self.assertEqual(p.weapon_skills,{1})
            c=SimpleNamespace(talk=SimpleNamespace(seq=100),clock=1,combat=SimpleNamespace(target=17186822))
            from client_commands import resolve
            m.peer.party=('Ally',1,30,0,0)
            data={'id':p.id,'spells':[['6','cure','8','1','95']],
                  'weapons':[['1','5','combo','02','0','1']],
                  'abilities':[['1','1','mighty_strikes','3600','16','1']]}
            self.assertEqual(resolve('/ws "Combo" <t>',p,data,c,m.peer),(12,10006,None))
            self.assertEqual(resolve('/ma "Cure" <p1>',p,data,c,m.peer),(10,19999,'mw'))
            self.assertEqual(resolve('/ja "Mighty Strikes" <me>',p,data,c,m.peer),(9,160000,None))
            with self.assertRaises(ValueError): resolve('/ma "Fire" <t>',p,data,c,m.peer)
            m.switch('Abilities',MagicMock())
            m.actions_list=(12,[('Combo',1,4,[])])
            m.cursor=0
            m.actions(c,None,'Enter',p)
            u.log.assert_called_with('RillTalk 101 17719296 12 10006')
            m.tab='Magic'
            m.actions_list=(10,[('Cure',1,95,[]),('Cure II',2,95,[]),('Cure III',3,95,[])])
            m.peer.party=('Ally',1,30,0,0)
            m.actions(c,None,'Right',p)
            self.assertEqual(m.cursor,0)
            m.actions(c,None,'Enter',p)
            u.log.assert_called_with('RillTalk 102 17719296 10 19999')

    def test_local_chat_and_trade(self):
        from unittest.mock import MagicMock,patch
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp,patch.dict(sys.modules,{'unreal':MagicMock()}):
            from character_menu import Menu,u
            menu=Menu(tmp)
            menu.player=parse(FRAME)
            menu.poll=10
            menu.navigation.update=MagicMock()
            city=MagicMock(clock=1,combat=None)
            pc=u.GameplayStatics.get_player_controller.return_value
            pc.is_input_key_down.return_value=False
            menu.switch('Target',pc)
            u.RillLogin.consume.side_effect=[['cmd0'],['say','Hello!'],['cmd5']]
            menu.tick(city)
            self.assertEqual(menu.tab,'Chat')
            menu.tick(city)
            self.assertEqual(menu.navigation.history,['Example : Hello!'])
            self.assertIsNone(menu.tab)
            menu.switch('Target',pc)
            city.talk.near={17719385:'NPC'}
            menu.tick(city)
            city.talk.send.assert_called_once_with()
            self.assertEqual(city.talk.target,17719385)
            u.RillLogin.consume.side_effect=None

    def test_market_and_shell_menus(self):
        from unittest.mock import MagicMock,patch
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp,patch.dict(sys.modules,{'unreal':MagicMock()}):
            from character_menu import Menu,u
            from client_market import show,totals,u as market_ui
            self.assertEqual(totals(333,3,500),(999,49,1048))
            from client_commands import run
            p=parse(FRAME)
            m=Menu(tmp)
            c=MagicMock(clock=1,combat=None)
            c.talk.seq=10
            c.talk.item=str
            m.snapshot={'id':p.id,'shells':[['Social','0','72']]}
            m.peer.name=None
            m.shell=72
            run(m,c,p,'/l out of range')
            self.assertEqual((Path(tmp)/'rill-say.txt').read_text(),'/l 72 out of range')
            m.peer.name='Shop'
            m.shopping=True
            m.tab='Bazaar'
            feed=Path(tmp)/'rill-market.tsv'
            def offer(quote,cost):
                feed.write_text(f'9\n1 1 {quote} 688 2 {cost}\nEND\n')
            m.peer.tax=2000
            offer(30,7)
            show(m,c,None,p,'Enter')
            self.assertTrue(m.confirm)
            self.assertIn('Tax (20%)   2',m.view[4])
            self.assertIn('Total   16 gil',m.view[4])
            offer(31,8)
            show(m,c,None,p,'Enter')
            self.assertFalse(m.confirm)
            self.assertFalse(m.pending)
            show(m,c,None,p,'Enter')
            show(m,c,None,p,'Enter')
            self.assertEqual(m.pending,11)
            market_ui.log.assert_called_with('RillTalk 11 17719296 17 31002')
            m.pending=m.until=0
            for key in ('Enter','Left','Left','Enter'): show(m,c,None,p,key)
            market_ui.log.assert_called_with('RillTalk 12 17719296 17 31001')

    def test_navigation_and_containers(self):
        from unittest.mock import MagicMock,patch
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        with TemporaryDirectory() as tmp,patch.dict(sys.modules,{'unreal':MagicMock()}):
            import unreal
            from client_navigation import project,grid,radar_offset,map_floor
            from math import pi
            self.assertEqual(radar_offset(0,780,0),(-10,0))
            self.assertAlmostEqual(radar_offset(780,0,pi/2)[0],10)
            self.assertAlmostEqual(radar_offset(0,780,pi/2)[1],-5)
            from character_menu import u as unreal
            from client_storage import read_storage,Storage
            from character_menu import Menu
            for level,(x,y,px,py) in enumerate([(-420,380,256,272),(-420,-340,256,240),(420,380,256,272),(100,-340,128,240)]):
                self.assertEqual(map_floor(35,x*100,y*100),level)
                self.assertEqual(project(35,x*100,y*100),(px,py))
            self.assertEqual(project(232,0,-16000),(272,336))
            self.assertEqual(project(101,0,14000),(200,220))
            self.assertEqual(grid(*project(230,0,4200)),'I-7')
            self.assertEqual(grid(*project(230,-11046,-5447)),'F-10')
            self.assertEqual(grid(*project(100,-12588,27410)),'I-6')
            self.assertEqual(grid(*project(230,0,4664)),'I-7')
            self.assertEqual(grid(*project(230,893,-3103)),'I-9')
            self.assertEqual(grid(*project(100,-17219,38000)),'I-5')
            self.assertEqual(grid(*project(231,-24889,4403)),'C-8')
            self.assertEqual(grid(*project(231,1,-3247)),'J-10')
            for zone,x,y,u,v in [(231,-16925,27437,169,85),(230,-29412,10300,53,190),(100,-45057,-21997,220,292)]:
                px,py=project(zone,x,y)
                self.assertAlmostEqual(px,u,delta=1)
                self.assertAlmostEqual(py,v,delta=1)
            self.assertEqual(grid(*project(100,-45057,-21997)),'G-9')
            path=Path(tmp)/'rill-storage.tsv'
            path.write_text('RILLBAG 9 120\n8 0 0 80\nEND 120\n')
            self.assertEqual(read_storage(path,9)[8],(80,[]))
            with self.assertRaises(ValueError): read_storage(path,10)
            menu=Menu(tmp)
            player=parse(FRAME)
            fake=SimpleNamespace(clock=1,talk=SimpleNamespace(seq=100,item=str))
            store=Storage(7,'Mog Wardrobe')
            for key in ('Right','Manual','Down','Enter'): store.tick(fake,menu,player,key)
            self.assertEqual(store.order[1],[2,1])
            self.assertFalse(menu.pending)
            store.tick(fake,menu,player,'Auto')
            self.assertEqual(store.order[1],[1,2])
            for key in ('Enter','Enter'): store.tick(fake,menu,player,key)
            self.assertFalse(menu.pending)
            for key in ('Down','Enter'): store.tick(fake,menu,player,key)
            self.assertFalse(menu.pending)
            store.tick(fake,menu,player,'Enter')
            unreal.log.assert_called_with('RillTalk 101 17719296 7 165340802')
            path.write_text('RILLBAG 9 121\n8 0 0 80\n8 1 16534 1\nEND 121\n')
            menu.pending=0
            menu.until=0
            for key in ('Left','Enter','Enter'): store.tick(fake,menu,player,key)
            unreal.log.assert_called_with('RillTalk 102 17719296 8 165340801')
            path.write_text('RILLBAG 9 121\n8 0 0 80\nEND 120\n')
            with self.assertRaises(ValueError): read_storage(path,9)

class JournalTest(unittest.TestCase):
    def test_bit_offsets(self):
        from journal import journal
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            root=Path(d)
            (root/'globals').mkdir()
            (root/'enum').mkdir()
            for k in ('quest','mission'):
                (root/'globals'/(k+'s.lua')).write_text(
                    f'TOWN = 1,\nxi.{k}.area = {{}}\n[xi.{k}.area[xi.{k}.log_id.TOWN]] = {{\nTEST_NAME = 9,\n}}')
            (root/'enum/key_item.lua').write_text('RIGHT = 513,\nWRONG = 1,')
            data=journal(root,bytes(65)+bytes([2]),bytes(70)+bytes([9])+bytes(69),bytes(128)+bytes([2]))
            self.assertEqual(data,{'quests':{1:['Test Name']},'missions':{1:['Test Name']},'keys':['Right']})
            data=journal(root,bytes(97)+bytes([2]),b'',bytes(64)+bytes([2]))
            self.assertEqual(data['quests'][1],['Done   Test Name'])
            self.assertFalse(data['keys'])

if __name__ == "__main__":
    unittest.main()
