"""Client presentation only. AirSkyBoat owns engagement, hits and rewards."""
import math
import json
from pathlib import Path
import time
from collections import Counter
import unreal as u
from character_menu import FIELD_TABS


class Combat:
    def __init__(self, folder):
        self.path = folder / "rill-battle.tsv"
        self.keys = {}
        for name in ("Tab", "Z", "Home"):
            key = u.Key()
            key.import_text(name)
            self.keys[name] = key
        self.held = set()
        self.target = self.active = self.last = self.mode = None
        self.swing_end = self.notice_end = self.request = 0
        self.menu_action=None
        self.attacks = {}
        self.clips = {}
        catalog=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Tools/HumeFrames.json'
        self.rates={row['code']:row['speed'] for row in json.loads(catalog.read_text())}
        self.phases=[]
        self.phase_end=0
        self.burst=None
        self.showing_effect=False

    def play_field(self,family,now,target=0):
        self.effect_target=target
        self.effect_ally=None
        self.anchor=self.burst=None
        self.phases=[f'BattleField_{family}{i}' for i in (0,1,2)]
        self.phase_end=now

    def play_burst(self,city,weapon,target):
        # Bind to the acknowledged target. A Tab change during the wind-up
        # must never redirect the effect onto a different enemy.
        self.phases.clear()
        self.phase_end=0
        self.effect_target=target
        self.effect_ally=None
        self.anchor=self.release_point(city)
        self.burst='WeaponSkill' if weapon else 'JobAbility'
        self.burst_end=city.clock+(.85 if weapon else .95)
        if weapon:
            self.strike=f'Battle{city.wardrobe.group}_at1'
            if self.strike not in self.clips:
                self.clips[self.strike]=u.load_asset('/Game/HumePolished/Combat/'+self.strike)
            clip=self.clips[self.strike]
            if clip:
                # All nine imported at1 clips have unit playback speed. The
                # packaged game can query the length without editor fields.
                self.burst_end=city.clock+clip.get_play_length()
                self.swing_end=self.burst_end
                if self.mode==self.strike: self.mode=None

    def craft_point(self,pawn,release):
        # ROM/27/82's Hume rig places the palm joints 8.89 cm down each
        # wrist. Keep the crystal in place as the hands part on release.
        if not release or self.anchor is None:
            left=pawn.mesh.get_socket_location('bone0067')
            right=pawn.mesh.get_socket_location('bone0081')
            if 0.1<(left-right).length()<170:
                self.anchor=(left+right)*.5
        return self.anchor

    def update_effect(self,city,pawn,mode,now):
        if mode and mode.startswith('BattleField_'):
            if mode.startswith('BattleField_s'):
                point=self.craft_point(pawn,mode.endswith('2'))
            else:
                # Hold the last valid position through a killing hit or an
                # expiring network sample. Avoid a flash back at the caster.
                point=self.release_point(city)
                if point is not None: self.anchor=point
                point=self.anchor
            name,remaining=mode,max(0.,self.phase_end-now)
            visible=point is not None or not self.effect_target or not mode.endswith('2')
        elif self.burst and now<self.burst_end:
            if not self.effect_target:
                self.anchor=pawn.get_actor_location()
            else:
                point=self.release_point(city)
                if point is not None: self.anchor=point
            point=self.anchor
            visible=point is not None
            name,remaining=self.burst,self.burst_end-now
        else:
            self.burst=None
            visible=False
        if visible:
            u.RillLogin.field_effect(name,remaining,point if point is not None else u.Vector(0,0,0),point is not None)
        elif self.showing_effect:
            u.RillLogin.field_effect('',0.,u.Vector(0,0,0),False)
        self.showing_effect=visible

    def release_point(self,city):
        # Server sends NPC coordinates in metres; the city converts enemies
        # to centimetres at their feet. Group positions track the capsule centre.
        if self.effect_target==9999:
            peer=city.menu.peer
            if self.effect_ally is None and peer.party:
                self.effect_ally=peer.party[0]
            if self.effect_ally:
                for row in peer.group.values():
                    if row[1]==self.effect_ally and row[2:4]==['1','1']:
                        x,y,z=map(float,row[8:11])
                        return u.Vector(100*x,100*y,-100*z)
        elif self.effect_target:
            key=((4096+city.travel.zone)<<12)+self.effect_target
            entry=city.enemies.get(key)
            if entry:
                # The live mesh already includes the terrain correction and
                # movement blend. Its centre follows the actual enemy size.
                for index,assigned in city.assigned.items():
                    if key!=assigned: continue
                    body=city.slots.get('Body'+str(index))
                    if body:
                        center,extent=body.get_actor_bounds(False)
                        if extent.z>0: return center
                    break
                x,y,z=entry[1]
                return u.Vector(x,y,z+85)
        return None

    def message(self, city, line):
        city.menu.navigation.history.append(line)
        city.menu.navigation.history=city.menu.navigation.history[-5:]
        self.notice = line
        self.notice_end = city.clock + 6
        u.log("RillBattle " + line)

    def tick(self, city):
        pawn = u.GameplayStatics.get_player_pawn(city.world, 0)
        pc = u.GameplayStatics.get_player_controller(city.world, 0)
        if not pawn or not pc:
            return
        down = {k for k,v in self.keys.items() if pc.is_input_key_down(v)}
        pressed, self.held = down-self.held, down
        try:
            if time.time()-self.path.stat().st_mtime > 3:
                raise ValueError()
            fields = self.path.read_text().split()
            if len(fields)<10 or fields[-1] != 'END':
                return
            cid,hp,maximum,level,xp,tid,swings,attacker,incoming = map(int,fields[:9])
            bag = Counter()
            for pair in fields[9:-1]:
                item,amount = pair.split(':')
                bag[item] += int(amount)
        except (OSError,ValueError):
            u.RillLogin.message_line(2,"Waiting for map server")
            return
        talk = city.talk
        if city.menu.tab:
            # Allow the target prompt in a field list to be acted on without
            # leaving the list. Attack and return-home keys stay suppressed.
            pressed.intersection_update(('Tab',) if city.menu.tab in FIELD_TABS else ())
        now = city.clock
        if self.request:
            try:
                reply = talk.file.read_text().strip().split('\t')
                if reply[0]==str(self.request) and reply[-1]=='END':
                    self.message(city,reply[2])
                    self.request=0
            except OSError:
                pass
            if self.request and now>self.deadline:
                self.message(city,"No combat reply")
                self.request=0
        group=city.wardrobe.group
        if getattr(self,'motion_group',None)!=group:
            self.motion_group=group
            self.swing_end=0
        if self.last:
            old_hp,old_level,old_xp,old_swings,old_hits,old_bag = self.last
            changes=[]
            if hp<old_hp: changes.append(f'-{old_hp-hp} HP')
            if level>old_level: changes.append(f'Level {level}!')
            elif xp>old_xp: changes.append(f'+{xp-old_xp} XP')
            for item,count in (bag-old_bag).items():
                changes.append(f'+{count} '+('gil' if item=='65535' else talk.item(item)))
            if changes: self.message(city,'    '.join(changes))
            if swings!=old_swings:
                self.strike=f'Battle{group}_at{(swings-1)%2}'
                if self.strike not in self.clips:
                    self.clips[self.strike]=u.load_asset('/Game/HumePolished/Combat/'+self.strike)
                self.swing_end=now+self.clips[self.strike].get_play_length()
                u.log('RillBattle swing '+str(swings))
            if incoming!=old_hits:
                self.attacks[attacker]=now
                if not tid: self.target=attacker
                u.log('RillBattle incoming '+str(attacker))
        self.last=hp,level,xp,swings,incoming,bag
        here=pawn.get_actor_location()
        origin=here.x,here.y,here.z
        nearby=sorted((math.dist(origin,m[1]),key) for key,m in city.enemies.items()
                      if m[4] and key in city.assigned.values() and math.dist(origin,m[1])<2500)
        ids=[key for _,key in nearby]
        self.active=((4096+city.travel.zone)<<12)+tid if tid else None
        if tid:
            self.target=self.active
        elif self.target not in ids:
            self.target=None
        if not tid and ids and 'Tab' in pressed:
            self.target=ids[(ids.index(self.target)+1)%len(ids)] if self.target else ids[0]
        if self.menu_action:
            if self.menu_action==('Disengage' if tid else 'Attack',self.target) and self.target:
                pressed.add('Z')
            self.menu_action=None
        if hp>0 and 'Z' in pressed and not self.request and not talk.wait:
            if not self.target and ids: self.target=ids[0]
            if self.target:
                talk.seq+=1
                self.request=talk.seq
                self.deadline=now+3
                u.log(f'RillTalk {talk.seq} {self.target} {5 if tid else 4} 0')
        mob=city.enemies.get(self.target)
        label=''
        if mob:
            name,pos,_,_,pct,_=mob
            distance=math.dist(pos,origin)/100
            label=f"{name.replace('_',' ')}  {pct}%  {distance:.1f} m   "
            label+=('[Z] Disengage' if tid else '[Tab] Next   [Z] Attack')
            if tid and hp>0:
                pawn.set_actor_rotation(u.Rotator(yaw=math.degrees(math.atan2(pos[1]-here.y,pos[0]-here.x))),False)
                if distance>3: label+='   Move closer'
        mode=None
        if hp<=0 or pawn.get_velocity().length()>=5:
            self.phases.clear()
            self.phase_end=0
        if hp<=0:
            self.burst=None
            mode='A_Death_ded0'
            label="KO   [Home] Return to Southern San d'Oria"
            if self.mode!=mode: pawn.character_movement.disable_movement()
            if 'Home' in pressed and not (city.travel.wait or city.travel.requested or talk.wait):
                city.travel.request(230)
        elif (self.phases or now<self.phase_end) and pawn.get_velocity().length()<5:
            if now>=self.phase_end:
                name=self.phases.pop(0)
                if name not in self.clips:
                    self.clips[name]=u.load_asset('/Game/HumePolished/Combat/'+name)
                clip=self.clips[name]
                self.phase_end=now+clip.get_play_length()/max(.01,self.rates[name[-3:]+'0'])
                self.phase=name
                u.log('RillField '+name)
            mode=self.phase
        elif now<self.swing_end: mode=self.strike
        elif tid and pawn.get_velocity().length()<5: mode=f'Battle{group}_btl'
        self.update_effect(city,pawn,mode,now)
        if self.mode!=mode:
            if mode:
                if mode not in self.clips:
                    self.clips[mode]=u.load_asset('/Game/HumePolished/'+('Combat/' if mode.startswith('Battle') else 'Actions/')+mode)
                pawn.mesh.play_animation(self.clips[mode],mode.endswith('_btl'))
            else:
                pawn.mesh.set_animation_mode(u.AnimationMode.ANIMATION_BLUEPRINT)
            self.mode=mode
        line=label
        if city.menu.peer.party:
            who,cur,maximum,mp,tp=city.menu.peer.party
            line+=f'\n{who}   HP {cur}/{maximum}   MP {mp}   TP {tp}'
        if now<self.notice_end: line+='\n'+self.notice
        u.RillLogin.message_line(2,line)
