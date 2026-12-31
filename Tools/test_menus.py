"""Exercise viewport input and outgoing requests without starting Unreal."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Content/Python'))
from character_state import Player, Item
from menu_input import page_cursor


class MenuTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)
        modules=patch.dict(sys.modules,{'unreal':MagicMock()})
        modules.start()
        self.addCleanup(modules.stop)
        from character_menu import Menu,u
        self.ui=u
        self.pc=u.GameplayStatics.get_player_controller.return_value
        self.pc.is_input_key_down.return_value=False
        self.menu=m=Menu(temp.name)
        m.player=Player(7,'Example',1,50,0,0,[30,35,20,20,0,3000,12,100],[1]*11,60,100,{}, {})
        m.poll=100
        m.navigation.update=MagicMock()
        self.city=MagicMock(clock=1,combat=None,radar=[])
        self.city.talk.seq=10
        self.city.talk.near={}
        self.city.talk.file=self.path/'reply'
        self.city.talk.item=str
        self.city.travel.zone=100

    def tick(self,*click):
        self.ui.RillLogin.consume.return_value=click
        self.menu.tick(self.city)

    def test_exit_only_after_same_option_twice(self):
        self.menu.switch('Commands',self.pc)
        self.tick('Right')
        self.tick('cmd11')
        self.tick('cmd10')
        self.ui.SystemLibrary.execute_console_command.assert_not_called()
        self.assertFalse(self.menu.logout)
        self.tick('Q')
        self.assertIsNone(self.menu.confirm)
        self.tick('cmd11')
        self.tick('Enter')
        self.assertTrue(self.menu.logout)

    def test_view_house_reference_help_and_back(self):
        m=self.menu
        m.snapshot={'id':7,'storage':[]}
        m.switch('View House',self.pc)
        m.index=9
        self.tick()
        self.assertEqual(m.view[7],'Remove or store items in your third Mog Wardrobe.')
        self.tick('cmd9')
        self.assertEqual(m.tab,'Storage')
        self.tick('Q')
        self.assertEqual((m.tab,m.index),('View House',9))

    def test_ability_reference_help(self):
        m=self.menu
        m.switch('Abilities',self.pc)
        m.snapshot={'id':7,'abilities':[['1','1','activate','1200','7','1']]}
        self.tick('cmd0')
        self.assertEqual(m.view[7],'Calls forth your automaton.')

    def test_local_ability_help_and_icon(self):
        import character_menu
        m=self.menu
        m.switch('Abilities',self.pc)
        m.snapshot={'id':7,'abilities':[['1','1','mighty_strikes','3600','16','1']]}
        with patch.dict(character_menu.ACTION_HELP,{'mighty strikes':'Local help'}), \
             patch.dict(character_menu.ACTION_ICONS,{'mighty strikes':-12}):
            self.tick('cmd0')
            self.assertEqual(m.view[7],'Local help')
            self.assertEqual(m.view[8],[-12])

    def test_zone_pages_confirmation_and_transfer_failure(self):
        m=self.menu
        m.switch('Zones',self.pc)
        m.zone_list=list(range(100,113))
        m.index=8
        self.tick('Right')
        self.assertEqual(m.index,12)
        self.tick('cmd9')
        self.assertIsNone(m.confirm)
        self.tick('cmd2')
        self.assertEqual(m.confirm,112)
        self.tick('cmd1')
        self.city.travel.request.assert_not_called()
        self.city.travel.request.side_effect=ValueError('Zone terrain unavailable.')
        self.tick('Enter')
        self.assertEqual(m.view[7],'Zone terrain unavailable.')
        self.assertIsNone(m.confirm)
        self.city.travel.request.side_effect=None
        self.tick('Enter')
        self.tick('Enter')
        self.city.travel.request.assert_called_with(111)
        self.assertIsNone(m.tab)

    def test_ally_target_and_page_controls_are_independent(self):
        m=self.menu
        m.switch('Magic',self.pc)
        m.peer.party=('Ally',1,30,0,0)
        m.actions_list=(10,[('Spell',i,3,[]) for i in range(1,14)])
        m.cursor=0
        self.tick('Right')
        self.tick('PageDown')
        self.tick('cmd9')
        self.assertEqual(m.cursor,10)
        self.assertFalse(m.pending)
        self.tick('cmd2')
        self.ui.log.assert_called_with('RillTalk 11 17719296 10 139999')

    def test_magic_preview_opens_on_displayed_page(self):
        m=self.menu
        m.snapshot={'id':7,'spells':[['6',f'spell_{i}','4',str(i),'1'] for i in range(1,14)]}
        m.switch('Magic',self.pc)
        self.tick('PageDown')
        self.assertIn('Spell 11',m.view[4][1])
        self.tick('Enter')
        self.assertEqual(m.view[2][0],'Spell 11')
        self.tick('PageUp')
        self.tick('Q')
        self.tick()
        self.assertEqual(m.storage_page,0)

    def test_chat_cast_keeps_target_and_deadline_after_closing(self):
        m=self.menu
        m.snapshot={'id':7,'spells':[['2','fire','8','20','4']]}
        self.city.combat=MagicMock(target=4099,request=False)
        m.switch('Chat',self.pc)
        self.tick('say','/ma Fire <t>')
        self.assertIsNone(m.tab)
        self.assertEqual((m.pending,m.until,m.effect_target),(11,5,3))
        self.city.clock=2
        self.tick()
        self.assertEqual(m.pending,11)
        self.city.talk.file.write_text('11\t17719296\tCasting started\tEND')
        self.tick()
        self.city.combat.play_field.assert_called_once_with('mb',2,3)
        self.assertEqual((m.pending,m.effect_target,m.phase),(0,0,None))

    def test_storage_empty_row_does_not_wrap_to_other_item(self):
        from client_storage import Storage
        m=self.menu
        m.switch('Storage',self.pc)
        m.storage=Storage(7,'Mog Wardrobe')
        m.player.inventory={i:Item(i,240+i,1,1,1,1,1) for i in range(1,14)}
        self.tick('Right')
        self.tick('PageDown')
        self.tick('bag19')
        self.assertEqual(m.storage.cursor[1],10)
        self.tick('bag12')
        self.assertEqual(m.storage.cursor[1],12)

    def test_bazaar_stale_click_cannot_select_another_listing(self):
        m=self.menu
        m.switch('Bazaar',self.pc)
        m.shopping=True
        feed=self.path/'rill-market.tsv'
        rows=[f'1 {i} {i} 688 2 7\n' for i in range(1,14)]
        feed.write_text('7\n'+''.join(rows)+'END\n')
        self.tick('PageDown')
        feed.write_text('7\n'+''.join(rows[:-1])+'END\n')
        self.tick('cmd2')
        self.assertEqual(m.index,10)
        self.assertFalse(m.confirm)
        self.assertFalse(m.pending)

    def test_trade_short_page_does_not_wrap_click_to_confirm(self):
        m=self.menu
        m.switch('Trade',self.pc)
        m.peer.name='Partner'
        m.peer.can_trade=True
        m.peer.offers=[0]*6
        m.peer.revision=3
        m.player.inventory={i:Item(i,240+i,1,1,1,1,1) for i in range(1,12)}
        self.tick('PageDown')
        self.tick('cmd3')
        self.assertEqual(m.index,10)
        self.assertFalse(m.pending)

    def test_page_wrap_and_short_last_page(self):
        for count in (1,9,10,11,20,27,301):
            for index in range(count):
                for key,delta in (('PageDown',1),('PageUp',-1)):
                    selected=page_cursor(index,count,key)
                    self.assertLess(selected,count)
                    self.assertEqual(selected//10,(index//10+delta)%((count+9)//10))
        self.assertEqual(page_cursor(0,0,'End'),0)


if __name__=='__main__': unittest.main()
