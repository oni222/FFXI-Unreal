"""Exercise viewport input and outgoing requests without starting Unreal."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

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
        self.city=MagicMock(clock=1,combat=SimpleNamespace(active=None,target=None,request=False),radar=[])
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

    def test_movement_locks_balance_across_field_and_blocking_menus(self):
        for tab in ('Target','Abilities','Magic',None):
            self.menu.switch(tab,self.pc)
        self.pc.set_ignore_move_input.assert_not_called()
        self.assertEqual(self.pc.set_ignore_look_input.call_args_list,[call(True),call(False)])
        for tab in ('Commands','Magic','Abilities','Inventory','Chat',None):
            self.menu.switch(tab,self.pc)
        self.assertEqual(self.pc.set_ignore_move_input.call_args_list,
                         [call(True),call(False),call(True),call(False)])

    def test_tab_can_select_an_enemy_in_an_open_ability_list(self):
        from city_combat import Combat
        self.ui.Paths.convert_relative_path_to_full.return_value=str(Path(__file__).resolve().parents[1])
        self.ui.Key.side_effect=lambda: MagicMock()
        battle=self.city.combat=Combat(self.path)
        battle.path.write_text('7 30 35 50 12 0 0 0 0 END')
        self.city.menu=self.menu
        self.city.talk.wait=0
        self.city.enemies={17186822:('Wild_Rabbit',(100,0,0),0,1,100,0)}
        self.city.assigned={0:17186822}
        pawn=self.ui.GameplayStatics.get_player_pawn.return_value
        pawn.get_actor_location.return_value=SimpleNamespace(x=0,y=0,z=0)
        pawn.get_velocity.return_value.length.return_value=0
        self.menu.snapshot={'id':7,'abilities':[['1','5','provoke','30','35','4']]}
        self.menu.switch('Abilities',self.pc)
        self.tick('Enter')
        self.assertIn('Tab',self.menu.view[7])
        self.pc.is_input_key_down.side_effect=lambda key: key in battle.keys.values()
        battle.tick(self.city)
        self.assertEqual(battle.target,17186822)
        self.assertFalse(battle.request)
        self.tick('Enter')
        self.ui.log.assert_called_with('RillTalk 11 17719296 9 350006')
        self.menu.switch('Inventory',self.pc)
        battle.target=None
        battle.held.clear()
        battle.tick(self.city)
        self.assertIsNone(battle.target)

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

    def test_town_magic_browsable_but_menu_and_chat_cannot_cast(self):
        m=self.menu
        self.city.travel.zone=230
        self.city.combat=None
        m.snapshot={'id':7,'spells':[['6','cure','8','1','3']]}
        m.switch('Magic',self.pc)
        self.tick('Enter')
        self.assertEqual(m.view[2],['Cure'])
        self.tick('Enter')
        self.assertEqual(m.view[7],'Enter a field first.')
        m.switch('Chat',self.pc)
        self.tick('say','/ma Cure <me>')
        self.assertEqual(m.navigation.history[-1],'Enter a field first.')
        self.assertEqual((self.city.talk.seq,m.pending,m.phase),(10,0,None))

    def test_field_recipe_paging_and_engagement(self):
        m=self.menu
        self.city.travel.zone=35
        m.snapshot={'id':7,'recipes':[[str(i),'recipe_'+str(i),'4098','688','688','0'] for i in range(1,14)]}
        m.player.inventory={1:Item(1,4098,1,12,0,0,0),2:Item(2,688,2,12,0,0,0)}
        m.switch('Synthesis',self.pc)
        self.tick('PageDown')
        self.assertEqual(m.view[4][1],'Recipe 11')
        self.tick('Enter')
        self.assertEqual(m.view[2][0],'Recipe 11')
        self.assertIn('688 x2',m.view[4])
        self.city.combat.active=123
        self.tick('Enter')
        self.assertEqual(m.view[7],'Disengage before starting synthesis.')
        self.assertFalse(m.pending)
        self.city.combat.active=None
        self.tick('cmd2')
        self.ui.log.assert_called_with('RillTalk 11 17719296 11 13')
        self.assertEqual(m.phase,'sh')

    def test_cover_requires_an_ally_in_both_menu_and_chat(self):
        from client_commands import resolve
        m=self.menu
        m.player.job=7
        m.snapshot={'id':7,'abilities':[['7','35','cover','180','79','2']]}
        m.switch('Abilities',self.pc)
        self.tick('Enter')
        self.tick('Enter')
        self.assertEqual(m.view[7],'Select a party member first.')
        self.assertFalse(m.pending)
        with self.assertRaises(ValueError):
            resolve('/ja Cover <p1>',m.player,m.snapshot,self.city,m.peer)
        m.peer.party=('Ally',1,30,0,0)
        for line in ('/ja Cover <p1>','/ja "Cover"'):
            self.assertEqual(resolve(line,m.player,m.snapshot,self.city,m.peer),(9,799999,None))
        self.tick('Enter')
        self.ui.log.assert_called_with('RillTalk 11 17719296 9 799999')

    def test_selected_party_only_spell_requires_party_member(self):
        m=self.menu
        m.snapshot={'id':7,'spells':[['6','ally_spell','8','9','2']]}
        m.switch('Magic',self.pc)
        self.tick('Enter')
        self.tick('Enter')
        self.assertEqual(m.view[7],'Select a party member first.')
        self.assertFalse(m.pending)
        m.peer.party=('Ally',1,30,0,0)
        self.tick('Enter')
        self.ui.log.assert_called_with('RillTalk 11 17719296 10 99999')
        self.assertEqual(m.effect_target,9999)

    def test_weapon_skill_preview_opens_on_displayed_page(self):
        m=self.menu
        m.snapshot={'id':7,'weapons':[['1','10','skill_'+str(i),'01','1',str(i)] for i in range(1,14)]}
        m.player.weapon_skills=set(range(1,14))
        m.switch('Abilities',self.pc)
        self.tick('Down')
        self.tick('PageDown')
        self.assertEqual(m.view[4][1],'Skill 11')
        self.tick('Enter')
        self.assertEqual(m.view[2][0],'Skill 11')
        self.tick('PageUp')
        self.tick('Q')
        self.assertEqual(m.storage_page,0)

    def test_invite_requires_field_but_selection_still_works_in_town(self):
        m=self.menu
        self.city.travel.zone=230
        self.city.combat=None
        m.switch('Party',self.pc)
        m.peer.group={1:['1','Local','0']}
        self.tick('Enter')
        self.assertEqual(m.view[7],'Enter a field first.')
        self.assertFalse(m.pending)
        self.tick('Right')
        self.ui.log.assert_called_with('RillTalk 11 17719296 19 1')

    def open_bin(self,capacity=10):
        m=self.menu
        m.player.inventory={1:Item(1,4098,6,12,0,0,0)}
        m.switch('Inventory',self.pc)
        self.tick()
        self.tick('Delete')
        self.assertEqual(m.tab,'Storage')
        self.assertEqual(m.storage.loc,17)
        m.storage.contents=(capacity,[])
        self.assertIsNone(m.storage.intent)
        return m

    def test_recycle_warning_cancel_changed_stack_and_confirm(self):
        m=self.open_bin()
        self.tick('Enter')
        self.assertIn('vanish',m.view[7])
        self.tick('RightMouseButton')
        self.assertIsNone(m.storage.intent)
        self.tick('Enter')
        m.player.inventory[1]=Item(1,4098,2,12,0,0,0)
        self.tick('Apply')
        self.assertFalse(m.pending)
        self.assertIsNone(m.storage.intent)
        self.tick('bag10')
        self.assertIn('2 x',m.view[7])
        self.tick('Apply')
        self.ui.log.assert_called_with('RillTalk 11 17719296 20 40980201')

    def test_unavailable_and_full_bin_cannot_discard(self):
        m=self.open_bin(0)
        self.tick('Enter')
        self.assertIsNone(m.storage.intent)
        m.storage.contents=(1,[(1,688,1)])
        self.tick('Apply')
        self.assertIn('full',m.view[7])
        self.assertIsNone(m.storage.intent)
        self.assertFalse(m.pending)
        self.tick('Q')
        self.assertEqual(m.tab,'Inventory')

    def test_scrollbar_targets_the_clicked_bag_and_stops_at_short_page(self):
        m=self.open_bin()
        m.storage.contents=(30,[(i,688,1) for i in range(1,24)])
        self.tick('bagUp0')
        self.assertEqual((m.storage.side,m.storage.cursor[0]),(0,20))
        self.assertEqual(m.view[9][:4],[23,20,1,0])
        self.tick('bagDown0')
        self.assertEqual(m.storage.cursor[0],0)
        self.tick('bagDown1')
        self.assertEqual(m.storage.side,1)
        self.assertFalse(m.pending)

    def test_manual_move_cancels_on_opposite_side_paging(self):
        m=self.open_bin(20)
        m.storage.contents=(20,[(i,688,1) for i in range(1,14)])
        self.tick('Switch')
        self.tick('Manual')
        self.assertEqual(m.storage.moving,(0,(1,688,1)))
        self.tick('bagDown0')
        self.assertEqual(m.view[6],'Move')
        self.assertEqual(m.storage.cursor[0],10)
        self.tick('bagDown1')
        self.assertIsNone(m.storage.moving)
        self.assertNotEqual(m.view[6],'Move')
        self.tick('Manual')
        self.assertEqual(m.storage.moving,(1,(1,4098,6)))
        self.tick('bagUp0')
        self.assertIsNone(m.storage.moving)
        self.assertEqual(m.storage.side,0)
        self.assertFalse(m.pending)

    def test_first_confirm_shows_store_or_retrieve_help(self):
        from client_storage import Storage
        m=self.open_bin()
        m.storage=Storage(4,'Mog Satchel')
        m.storage.contents=(10,[(1,688,1)])
        for action in ('Retrieve','Store'):
            self.tick('Enter')
            self.assertEqual(m.view[6],'Confirm')
            self.assertTrue(m.view[7].startswith(action+' '),m.view[7])
            self.assertIn('? Enter to confirm the entire stack',m.view[7])
            self.assertFalse(m.pending)
            self.tick('Q')
            self.tick('Switch')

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
