"""Trade menu checks with a player in Say range and an NPC within reach."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Content/Python'))
with patch.dict(sys.modules,{'unreal':MagicMock()}):
    import client_peer


class TradeMenuTests(unittest.TestCase):
    def setUp(self):
        self.ui=MagicMock()
        ui_patch=patch.object(client_peer,'u',self.ui)
        ui_patch.start()
        self.addCleanup(ui_patch.stop)
        self.peer=client_peer.Peer('.')
        self.peer.name='Partner'
        self.peer.revision=3
        self.peer.offers=[0]*6
        self.menu=MagicMock(index=0,pending=0,until=0,view=None)
        self.pc=object()
        self.player=SimpleNamespace(name='Tester',inventory={},worn=lambda item: None)
        self.talk=MagicMock(seq=10,target=None,near={17719386:'First',17719387:'Second'})
        self.city=SimpleNamespace(talk=self.talk,clock=1)

    def choose(self,key):
        self.assertTrue(self.peer.trade(self.menu,self.city,self.pc,self.player,key))

    def test_distant_player_does_not_block_npc_click(self):
        self.choose('cmd2')
        self.menu.switch.assert_called_once_with(None,self.pc)
        self.assertEqual(self.talk.target,17719386)
        self.talk.send.assert_called_once_with()
        self.ui.log.assert_not_called()
        self.assertEqual(self.menu.pending,0)

    def test_keyboard_preserves_selected_npc_after_offer_change(self):
        self.talk.target=17719387
        self.choose('End')
        self.assertEqual(self.menu.view[7],'Open the nearby NPC interaction.')
        self.peer.revision+=1
        self.choose('Enter')
        self.assertEqual(self.talk.target,17719387)
        self.talk.send.assert_called_once_with()
        self.ui.log.assert_not_called()

    def test_player_confirmation_still_requires_distance_and_current_offer(self):
        self.choose('')
        self.choose('cmd0')
        self.assertEqual(self.menu.view[7],'Move within 6 m to trade.')
        self.peer.can_trade=True
        self.peer.revision+=1
        self.choose('cmd0')
        self.ui.log.assert_not_called()
        self.choose('cmd0')
        self.ui.log.assert_called_once_with('RillTalk 11 17719296 14 4')
        self.talk.send.assert_not_called()

    def test_disappearing_npc_cannot_offer_last_stack(self):
        self.peer.can_trade=True
        self.player.inventory[1]=SimpleNamespace(slot=1,id=688,count=12)
        self.choose('End')
        self.assertEqual(self.menu.view[2][-1],'Talk to NPC')
        self.talk.near.clear()
        self.choose('Enter')
        self.ui.log.assert_not_called()
        self.talk.send.assert_not_called()
        self.assertFalse(self.menu.pending)
        self.assertEqual(self.menu.index,2)
        self.choose('Enter')
        self.ui.log.assert_called_once_with('RillTalk 11 17719296 13 68801')

    def test_changed_stack_and_npc_reject_stale_clicks(self):
        self.peer.can_trade=True
        self.player.inventory[1]=SimpleNamespace(slot=1,id=688,count=12)
        self.choose('')
        self.player.inventory[1].count=11
        self.choose('cmd2')
        self.ui.log.assert_not_called()
        del self.talk.near[17719386]
        self.choose('cmd3')
        self.talk.send.assert_not_called()
        self.choose('cmd3')
        self.assertEqual(self.talk.target,17719387)
        self.talk.send.assert_called_once_with()

    def test_new_partner_cannot_inherit_confirmation_with_same_revision(self):
        self.peer.can_trade=True
        self.choose('')
        self.peer.name='Other'
        self.choose('cmd0')
        self.ui.log.assert_not_called()
        self.choose('cmd0')
        self.ui.log.assert_called_once_with('RillTalk 11 17719296 14 3')


if __name__=='__main__': unittest.main()
