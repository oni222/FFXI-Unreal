"""Validate the field effect bindings without a running Unreal viewport."""
import math
from pathlib import Path
import unittest
from unittest.mock import MagicMock

if __package__:
    from . import test_menus
else:
    import test_menus


class Vec(tuple):
    def __new__(cls,x,y,z): return super().__new__(cls,(x,y,z))
    @property
    def z(self): return self[2]
    def __add__(self,v): return Vec(*(a+b for a,b in zip(self,v)))
    def __sub__(self,v): return Vec(*(a-b for a,b in zip(self,v)))
    def __mul__(self,k): return Vec(*(a*k for a in self))
    def length(self): return math.hypot(*self)


class EffectTests(unittest.TestCase):
    def setUp(self):
        session=test_menus.MenuTests()
        self.addCleanup(session.doCleanups)
        session.setUp()
        from city_combat import Combat
        self.tick=session.tick
        self.city=c=session.city
        c.menu=self.menu=session.menu
        self.ui=u=session.ui
        u.Paths.convert_relative_path_to_full.return_value=str(Path(__file__).resolve().parents[1])
        u.Key.side_effect=lambda:MagicMock()
        u.Vector.side_effect=Vec
        self.emit=u.RillLogin.field_effect
        self.pawn=MagicMock()
        self.pawn.get_actor_location.return_value=Vec(0,0,89)
        c.wardrobe.group=13
        self.combat=c.combat=Combat(session.path)
        self.enemy=((4096+c.travel.zone)<<12)+23
        c.combat.target=self.enemy
        c.enemies={self.enemy:('Target',(100,200,15),0,1,100,0)}
        self.menu.snapshot={'id':7,'weapons':[['1','10','combo','01','1','1']]}
        self.menu.player.weapon_skills={1}
        self.pc=session.pc

    def test_skill_waits_for_acceptance_and_uses_confirmed_target(self):
        c=self.combat
        clip=self.ui.load_asset.return_value
        clip.get_play_length.return_value=1.2
        self.menu.switch('Chat',self.pc)
        self.tick('say','/ws Combo <t>')
        self.assertEqual(self.menu.effect_target,23)
        self.assertIsNone(c.burst)
        c.target=self.enemy+1
        self.city.talk.file.write_text('11\t17719296\tWeapon skill started\tEND')
        self.tick()
        self.ui.load_asset.assert_called_once_with('/Game/HumePolished/Combat/Battle13_at1')
        self.assertAlmostEqual(c.swing_end,2.2)
        self.city.enemies.clear()
        c.update_effect(self.city,self.pawn,c.strike,1.5)
        name,time,point,targeted=self.emit.call_args.args
        self.assertEqual((name,point,targeted),('WeaponSkill',(100,200,100),True))
        self.assertAlmostEqual(time,.7)
        c.update_effect(self.city,self.pawn,None,2.3)
        self.emit.assert_called_with('',0.,(0,0,0),False)

    def test_rejected_skill_cannot_start_animation(self):
        self.menu.switch('Chat',self.pc)
        self.tick('say','/ws Combo <t>')
        self.city.talk.file.write_text('11\t17719296\tNot enough TP\tEND')
        self.tick()
        self.assertIsNone(self.combat.burst)
        self.ui.load_asset.assert_not_called()

    def test_party_job_ability_uses_group_coordinates(self):
        m=self.menu
        m.snapshot={'id':7,'abilities':[['1','1','cover','120','79','2']]}
        m.peer.party=('Ally',1,30,0,0)
        m.peer.group={1:'1 Ally 1 1 1 30 0 0 2 -3 -1 0 0'.split()}
        m.switch('Abilities',self.pc)
        self.tick('Enter')
        self.tick('Enter')
        self.assertEqual(m.effect_target,9999)
        self.city.talk.file.write_text('11\t17719296\tAbility started\tEND')
        self.tick()
        self.combat.update_effect(self.city,self.pawn,None,1.1)
        name,_,point,targeted=self.emit.call_args.args
        self.assertEqual((name,point,targeted),('JobAbility',(200,-300,100),True))

    def test_crafting_follows_palms_then_releases_in_place(self):
        c=self.combat
        c.play_field('sh',0)
        hands={'bone0067':Vec(8,10,100),'bone0081':Vec(52,30,90)}
        self.pawn.mesh.get_socket_location.side_effect=hands.get
        c.phase_end=1
        c.update_effect(self.city,self.pawn,'BattleField_sh0',.5)
        self.emit.assert_called_with('BattleField_sh0',.5,(30,20,95),True)
        hands['bone0067']=Vec(10,12,120)
        c.update_effect(self.city,self.pawn,'BattleField_sh1',.5)
        self.emit.assert_called_with('BattleField_sh1',.5,(31,21,105),True)
        hands.clear()
        c.update_effect(self.city,self.pawn,'BattleField_sh2',.5)
        self.emit.assert_called_with('BattleField_sh2',.5,(31,21,105),True)

    def test_lost_enemy_never_redirects_release_to_caster(self):
        c=self.combat
        c.play_field('mb',0,23)
        c.phase_end=3
        c.update_effect(self.city,self.pawn,'BattleField_mb1',1)
        self.city.enemies.clear()
        c.update_effect(self.city,self.pawn,'BattleField_mb2',2)
        self.emit.assert_called_with('BattleField_mb2',1.,(100,200,100),True)
        c.play_field('mb',2,23)
        c.update_effect(self.city,self.pawn,'BattleField_mb2',2)
        self.emit.assert_called_with('',0.,(0,0,0),False)

    def test_impact_uses_visible_body_center_even_after_local_floor_adjustment(self):
        c=self.combat
        c.effect_target=23
        self.city.assigned={2:self.enemy,3:self.enemy+1}
        body=MagicMock()
        self.city.slots={'Body2':body}
        body.get_actor_bounds.return_value=(Vec(112,219,41),Vec(12,12,17))
        self.assertEqual(c.release_point(self.city),(112,219,41))
        self.city.assigned[2]=self.enemy+2
        self.assertEqual(c.release_point(self.city),(100,200,100))

    def test_switching_party_focus_does_not_redirect_a_cast(self):
        c=self.combat
        p=self.menu.peer
        p.party=('Ally',1,30,0,0)
        p.group={1:'1 Ally 1 1 1 30 0 0 2 -3 -1 0 0'.split(),
                 2:'2 Other 1 1 1 30 0 0 6 -2 -4 0 0'.split()}
        c.play_field('mw',0,9999)
        c.phase_end=3
        c.update_effect(self.city,self.pawn,'BattleField_mw0',1)
        p.party=('Other',1,30,0,0)
        p.group[1][8]='3'
        c.update_effect(self.city,self.pawn,'BattleField_mw2',2)
        self.emit.assert_called_with('BattleField_mw2',1.,(300,-300,100),True)


if __name__=='__main__':
    unittest.main()
