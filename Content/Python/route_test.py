"""Disposable-character travel smoke test, enabled by Server/check.py only."""
import unreal as u
import time,os,math
from npc_preview import read

class RouteTest:
    def __init__(self,city):
        self.city=city
        self.plan=[(230,17719386),(230,231),(231,'residents'),(231,17723397),(231,230),(230,17719386),
                   (230,17719328),(230,100),(100,'enemies'),(100,17187490),(100,230),(230,17719328),(230,0)]
        self.step=0
        self.talk_attempts=0
        if 'RillBurstTest' in u.SystemLibrary.get_command_line():
            self.plan=[(230,100),(100,'burst'),(100,0)]
            self.used=set()
            self.subject=None
            self.burst_shots=[]
        if 'RillFightTest' in u.SystemLibrary.get_command_line():
            self.plan=[(230,100),(100,'fight'),(100,230),(230,0)]
            if 'RillArmedTest' in u.SystemLibrary.get_command_line(): self.plan.insert(0,(230,'gear'))
        if 'RillGearTest' in u.SystemLibrary.get_command_line():
            self.plan=[(230,'gear'),(230,100),(100,230),(230,'verify'),(230,0)]
        if 'RillBagTest' in u.SystemLibrary.get_command_line():
            self.plan=[(230,'bags'),(230,0)]
            self.bag_steps=['I','items','PageDown','page','Home','Delete','Enter','warning','Q','Enter','Enter',
                            'Left','bin','Enter','Enter','Right','recovered','Q','M','M','Right','Down','Down',
                            'Down','Enter',*(['Down']*9),'house','Enter','wardrobe','M']
        if 'RillFieldTest' in u.SystemLibrary.get_command_line():
            self.plan=[(230,100),(100,'field'),(100,230),(230,0)]
            self.field_steps=['N','shot','NumPadEight','shot','Home','Q','M','Down','Down','Enter','Enter','Enter','Enter','M','shot','shot','shot','shot','shot','shot',
                              'M','Down','Down','Down','Down','Enter','Enter','Enter','M','shot','shot','shot','shot','shot','shot','shot','shot']
        if 'RillHomeTest' in u.SystemLibrary.get_command_line():
            self.plan=[(230,'danger'),(28,'home'),(230,100),(100,230),(230,0)]
        if 'RillPairTest' in u.SystemLibrary.get_command_line():
            self.plan=[(230,'pair')]
        self.tour=None
        if 'RillWorldTest' in u.SystemLibrary.get_command_line():
            self.tour=list(map(int,os.environ.get('RILL_TOUR','101 35 232 230').split()))
            self.population=set(map(int,os.environ.get('RILL_TEST_POPULATION','').split()))
            self.walk=os.getenv('RILL_TEST_WALK')=='1'
            self.enemy_name=os.getenv('RILL_TEST_ENEMY_NAME','').replace(' ','_').casefold()
            self.goal=None
            self.phase=0
        self.start=time.monotonic()
        self.ready=self.start+1
        self.key=None

    def tick(self,dt):
        c=self.city
        now=time.monotonic()
        if not c.slots or now<self.ready: return
        if self.tour is not None:
            if c.travel.wait or c.travel.arrival or c.travel.requested: return
            pc=u.GameplayStatics.get_player_controller(c.world,0)
            pawn=u.GameplayStatics.get_player_pawn(c.world,0)
            if not pc or not pawn: return
            if self.goal is not None:
                if self.goal!=c.travel.zone:
                    u.log_error('Transfer failed '+str(self.goal)+' '+c.travel.notice)
                    u.SystemLibrary.execute_console_command(c.world,'quit')
                    return
                if self.phase==0:
                    self.land_deadline=now+5
                    self.ready=now+1.2
                    self.phase=1
                    return
                if self.phase==1:
                    if pawn.character_movement.movement_mode==u.MovementMode.MOVE_FALLING and now<self.land_deadline: return
                    if self.walk:
                        self.walk_keys=list('WSDA')
                        self.phase=10
                    else: self.phase=12
                if self.phase==10:
                    # Exercise actual keyboard motion and collision. Try another
                    # direction if the entrance is facing a wall.
                    self.walk_start=pawn.get_actor_location()
                    self.walk_key=self.walk_keys.pop(0)
                    u.SystemLibrary.execute_console_command(c.world,'Input.+key '+self.walk_key)
                    self.ready=now+.32
                    self.phase=11
                    return
                if self.phase==11:
                    u.SystemLibrary.execute_console_command(c.world,'Input.-key '+self.walk_key)
                    self.ready=now+.35
                    self.phase=12
                    return
                if self.phase==12:
                    if self.walk:
                        delta=pawn.get_actor_location()-self.walk_start
                        distance=math.hypot(delta.x,delta.y)
                        if distance<25 and self.walk_keys:
                            self.phase=10
                            return
                        # Keep the failed entrance in the audit and capture it
                        # before testing the rest of the world.
                        if distance<25 or pawn.character_movement.movement_mode!=u.MovementMode.MOVE_WALKING:
                            u.log(f'RouteTest walk failed {self.goal} after {distance:.1f} cm key={self.walk_key}')
                        else:
                            u.log(f'RouteTest walked {self.goal} {distance:.1f} cm key={self.walk_key}')
                    u.log(f'RouteTest live {self.goal} {pawn.get_actor_location()} nearby={len(c.radar)} mode={pawn.character_movement.movement_mode}')
                    u.SystemLibrary.execute_console_command(c.world,'Shot showui')
                    self.ready=now+.45
                    self.phase=2
                    return
                if self.phase==2 and self.goal in (35,101,232):
                    c.menu.switch('Map',pc)
                    self.ready=now+.75
                    self.phase=3
                    return
                if self.phase==3:
                    u.SystemLibrary.execute_console_command(c.world,'Shot showui')
                    self.ready=now+.4
                    self.phase=4
                    return
                if self.phase==4: c.menu.switch(None,pc)
                if self.goal in self.population:
                    if self.phase!=5:
                        # Visit the nearest modelled enemy after capturing the real entrance.
                        here=pawn.get_actor_location().to_tuple()
                        targets=[(math.dist(here,v[1]),k) for k,v in c.enemies.items()
                                 if v[4]>0 and c.mob_model(k,v[3]) and
                                 (not self.enemy_name or v[0].casefold()==self.enemy_name)]
                        if not targets:
                            u.log_error(f'No modelled enemies in {self.goal}')
                            u.SystemLibrary.execute_console_command(c.world,'quit')
                            return
                        self.subject=min(targets)[1]
                        x,y,z=c.enemies[self.subject][1]
                        from terrain import place
                        place(c.world,pawn,str(self.goal),((x-440)/100,-z/100,y/100))
                        pc.set_control_rotation(u.Rotator(yaw=0,pitch=-12))
                        self.phase=5
                        self.ready=now+2
                        return
                    slot=next((i for i,k in c.assigned.items() if k==self.subject),None)
                    if slot is None or c.slots['Body'+str(slot)].get_editor_property('hidden'):
                        u.log_error(f'Enemy missing in {self.goal} at {self.subject}')
                        u.SystemLibrary.execute_console_command(c.world,'quit')
                        return
                    u.log(f'RouteTest visible enemy {self.goal} {self.subject} {c.enemies[self.subject][0]}')
                    self.population.remove(self.goal)
                    u.SystemLibrary.execute_console_command(c.world,'Shot showui')
                    self.ready=now+.7
                    return
            if not self.tour:
                u.log('RouteTest complete')
                self.ready=float('inf')
                u.SystemLibrary.execute_console_command(c.world,'quit')
                return
            self.goal=self.tour.pop(0)
            self.phase=0
            c.travel.request(self.goal)
            self.ready=now+.25
            return
        if self.key:
            u.SystemLibrary.execute_console_command(c.world,'Input.-key '+self.key)
            self.key=None
        z,target=self.plan[0]
        if self.step==2 and target==c.travel.zone:
            self.plan.pop(0)
            self.step=0
            self.ready=now+1
            return
        if c.travel.zone!=z or c.travel.arrival or c.travel.wait or c.talk.wait: return
        pawn=u.GameplayStatics.get_player_pawn(c.world,0)
        if not pawn: return
        loc=pawn.get_actor_location()
        if target=='pair':
            m=c.menu
            peer=m.peer
            second=peer.folder.name=='second'
            self.ready=now+.35
            if self.step==0:
                loc.x=150 if second else -150
                pawn.set_actor_location(loc,False,True)
                self.step=1
                return
            if not peer.name or not peer.can_trade or m.pending: return
            if self.step==1:
                peer.say('Hi there')
                self.step=2
                self.ready=now+1
                return
            if self.step==2:
                if not peer.heard:
                    peer.say('Hi there')
                    return
                m.switch('Trade',u.GameplayStatics.get_player_controller(c.world,0))
                self.step=3
                return
            if self.step==3:
                items=[it for it in m.player.inventory.values() if m.player.worn(it) is None]
                m.index=2+next(i for i,it in enumerate(items) if it.id==(688 if second else 4098))
                self.step=4
            elif self.step==4:
                if not peer.offers[0] or not peer.offers[3]: return
                u.SystemLibrary.execute_console_command(c.world,'Shot showui')
                m.index=0
                self.step=5
                self.ready=now+1
                return
            elif self.step==5: self.step=6
            elif self.step==6:
                if peer.state!='Completed': return
                m.switch('Bazaar',u.GameplayStatics.get_player_controller(c.world,0))
                m.shopping=second
                self.step=7
                self.ready=now+.8
                return
            elif self.step==7:
                from client_market import read_market
                if second:
                    if not any(row[0] for row in read_market(peer.folder,m.player)): return
                else:
                    m.index=[k for k,it in m.player.inventory.items() if m.player.worn(it) is None].index(21)
                self.step=8
            elif self.step==8:
                if not second:
                    if m.tab!='Set Price': return
                    from client_market import price
                    price(m,c,u.GameplayStatics.get_player_controller(c.world,0),m.player,['say','3'])
                    self.step=9
                    return
                if not m.confirm: return
                u.SystemLibrary.execute_console_command(c.world,'Shot showui')
                self.step=9
            elif self.step==9:
                if m.player.gil!=(7 if second else 13): return
                m.switch(None,u.GameplayStatics.get_player_controller(c.world,0))
                self.step=10
                return
            elif self.step==10:
                from client_commands import run
                if second:
                    if not any('Shell check' in line for line in m.navigation.history): return
                    run(m,c,m.player,'/l Shell reply')
                else:
                    run(m,c,m.player,'/l Shell check')
                self.step=11
                return
            elif self.step==11:
                if not second and not any('Shell reply' in line for line in m.navigation.history): return
                u.log('PairTest complete')
                self.step=12
                self.ready=now+2
                return
            elif self.step==12:
                u.SystemLibrary.execute_console_command(c.world,'quit')
                return
            self.key='Enter'
            u.SystemLibrary.execute_console_command(c.world,'Input.+key Enter')
            return
        if target=='danger':
            c.travel.request(28)
            self.plan.pop(0)
            self.ready=now+.3
            return
        if target=='home':
            if not c.combat: return
            if self.step==0:
                targets=[(math.dist(loc.to_tuple(),v[1]),k) for k,v in c.enemies.items()
                         if v[0]=='Stegotaur' and v[4]>0]
                if not targets: return
                x,y,z=c.enemies[min(targets)[1]][1]
                from terrain import place
                place(c.world,pawn,'28',((x-110)/100,-z/100,y/100))
                self.ready=now+1
                self.step=1
            elif self.step==1:
                if c.combat.mode!='A_Death_ded0':
                    self.step=0
                    return
                u.SystemLibrary.execute_console_command(c.world,'Shot showui')
                c.travel.request(35)
                self.ready=now+1
                self.step=3
            elif self.step==3:
                if c.travel.notice!='KO':
                    u.log_error('Expected KO rejection for unrelated zone')
                    return
                u.log('RouteTest rejected non-home destination while KO')
                self.key='Home'
                u.SystemLibrary.execute_console_command(c.world,'Input.+key Home')
                self.step=0
                self.plan.pop(0)
                self.ready=now+1
            return
        if target=='field':
            if not c.combat or c.menu.pending: return
            if not self.field_steps:
                if c.combat.phases or (c.combat.mode or '').startswith('BattleField_'): return
                self.plan.pop(0)
                return
            cmd=self.field_steps.pop(0)
            if cmd=='shot': u.SystemLibrary.execute_console_command(c.world,'Shot showui')
            else:
                self.key=cmd
                u.SystemLibrary.execute_console_command(c.world,'Input.+key '+cmd)
            self.ready=now+.55
            return
        if target=='bags':
            m=c.menu
            if not m.player or m.pending: return
            if not self.bag_steps:
                self.plan.pop(0)
                return
            step=self.bag_steps[0]
            checks={'items':lambda: m.tab=='Inventory' and m.view[0]=='35/60' and m.view[8][0]==4098,
                    'page':lambda: m.tab=='Inventory' and m.index==10,
                    'warning':lambda: m.tab=='Storage' and m.storage.intent and 'vanish' in m.view[7],
                    'bin':lambda: m.tab=='Storage' and m.view[8][0]==4098 and len(m.player.inventory)==34,
                    'recovered':lambda: m.tab=='Storage' and len(m.player.inventory)==35 and not m.view[8][0],
                    'house':lambda: m.tab=='View House' and m.index==9,
                    'wardrobe':lambda: m.tab=='Storage' and m.view[8][0]==17858 and m.view[5].startswith('43/43')}
            if step in checks:
                if not m.view or not checks[step]():
                    if now<self.ready+4: return
                    u.log_error(f'Bag check failed at {step}, tab {m.tab} view {m.view!r}')
                    u.SystemLibrary.execute_console_command(c.world,'quit')
                    return
                u.log('RouteTest bag '+step)
                u.SystemLibrary.execute_console_command(c.world,'Shot showui')
            else:
                self.key=step
                u.SystemLibrary.execute_console_command(c.world,'Input.+key '+step)
            self.bag_steps.pop(0)
            self.ready=now+.45
            return
        if target in ('gear','verify'):
            menu=c.menu
            p=menu.player
            if not p or menu.pending: return
            def press(k):
                self.key=k
                u.SystemLibrary.execute_console_command(c.world,'Input.+key '+k)
                self.ready=now+.35
            if target=='verify':
                if p.equipment.get(5,(0,0,0))[2]!=12631 or p.equipment.get(0,(0,0,0))[2]!=16534 or len(p.inventory)!=5:
                    u.log_error('Unexpected gear after zoning '+str(p))
                    u.SystemLibrary.execute_console_command(c.world,'quit')
                else:
                    u.log('RouteTest gear persisted '+str(p.equipment))
                    self.plan.pop(0)
                return
            if not hasattr(self,'gear_steps'):
                u.log('RouteTest initial gear '+str(p))
                self.defense=p.attributes[8]
                self.gear_steps=['guard','guarded','M','Right','Down','Down','Down','Enter',*(['Down']*7),'Enter','Right','Up','shot',
                                 'Enter','Enter','stored','Left','shot','Enter','Enter','retrieved','M',
                                 'V','Down','Down','shot','Enter','shot','M','N','shot','Right','shot','Enter','Down','Enter','Down','Enter','shot','Enter','shot','Q','M','Left','Down','shot','Right','shot','P','shot','Down','shot','Down','Down','shot','I','shot','K','Down','Down','shot','Enter','Enter','Enter','removed','shot',
                                 'Enter','Enter','Enter','equipped','I',*(['Down']*4),'shot','Enter','shot','Enter','sword','M','portrait','shot',
                                 'I',*(['Down']*4),'Enter','Enter','unarmed','M','shot',
                                 'I',*(['Down']*4),'Enter','Enter','sword','M']
            if not self.gear_steps:
                self.plan.pop(0)
                return
            # Acknowledgement can precede the next server inventory snapshot.
            step=self.gear_steps[0]
            if step in ('stored','retrieved'):
                if getattr(self,'awaiting',None)!=step:
                    self.awaiting=step
                    self.timeout=now+3
                in_bag=any(item.id==16534 for item in p.inventory.values())
                if in_bag!=(step=='retrieved') and now<self.timeout: return
                self.awaiting=None
            if step in ('sword','unarmed','removed','equipped'):
                if getattr(self,'awaiting',None)!=step:
                    self.awaiting=step
                    self.timeout=now+3
                slot=0 if step in ('sword','unarmed') else 5
                if (slot in p.equipment)!=(step in ('sword','equipped')) and now<self.timeout: return
                self.awaiting=None
            self.gear_steps.pop(0)
            if step=='guard':
                slot=p.equipment[5][1]
                c.talk.seq+=1
                menu.pending=c.talk.seq
                menu.until=c.clock+4
                u.log(f'RillTalk {menu.pending} 17719296 7 {126310800+slot}')
                self.ready=now+.6
            elif step in ('guarded','stored','retrieved'):
                in_bag=any(item.id==16534 for item in p.inventory.values())
                ok=(menu.notice in ('Item changed or locked','Remove equipment first') and 5 in p.equipment if step=='guarded'
                    else menu.notice==step.title() and in_bag==(step=='retrieved'))
                if not ok:
                    u.log_error(f'Storage test failed {step} {getattr(menu,"notice","")} {menu.tab}')
                    self.ready=float('inf')
                    u.SystemLibrary.execute_console_command(c.world,'quit')
                else: u.log('RouteTest storage '+step)
            elif step=='shot':
                u.SystemLibrary.execute_console_command(c.world,'Shot showui')
                self.ready=now+.35
            elif step=='portrait':
                u.GameplayStatics.get_player_controller(c.world,0).set_control_rotation(u.Rotator(yaw=90,pitch=-10))
                self.ready=now+.7
            elif step=='unarmed':
                if 0 in p.equipment or c.wardrobe.keys[0] or c.wardrobe.group!=21:
                    u.log_error('Main weapon still present')
                    u.SystemLibrary.execute_console_command(c.world,'quit')
                else: u.log('RouteTest unarmed')
            elif step=='sword':
                if c.wardrobe.keys[0]!='W30_110' or p.equipment.get(0,(0,0,0))[2]!=16534:
                    u.log_error('Main weapon missing')
                    self.ready=float('inf')
                    u.SystemLibrary.execute_console_command(c.world,'quit')
            elif step in ('removed','equipped'):
                u.log('RouteTest '+step+' '+str(p.equipment)+' defense '+str(p.attributes[8]))
                if c.wardrobe.keys[5]!=('W28_7' if step=='removed' else 'W28_15') or (5 in p.equipment)!=(step=='equipped') or (p.attributes[8]==self.defense)!=(step=='equipped'):
                    self.ready=float('inf')
                    u.SystemLibrary.execute_console_command(c.world,'quit')
            else: press(step)
            return
        if target=='burst':
            from client_commands import run
            b,m=c.combat,c.menu
            if not b or not b.last or not m.player or m.pending or b.request: return
            if m.player.vitals[0]<=0: raise RuntimeError('KO during effect test')
            pc=u.GameplayStatics.get_player_controller(c.world,0)
            tp=m.player.vitals[4]
            if self.step==0:
                if not m.snapshot or 1 not in (m.player.weapon_skills or set()): return
                # Stand over the same G-6 rock seams on every run. The old
                # cutout material exposed the sky under the ground here.
                pawn.set_actor_location_and_rotation(u.Vector(-26930,28000,5100),u.Rotator(yaw=0),False,True)
                pc.set_control_rotation(u.Rotator(yaw=34,pitch=-14))
                self.step=1
                self.ready=now+8
                return
            if self.step==1:
                u.log('RouteTest West ground G-6 '+str(pawn.get_actor_location()))
                u.SystemLibrary.execute_console_command(c.world,'Shot showui')
                self.step=7
                self.ready=now+.55
                return
            if self.step==7:
                run(m,c,m.player,'/ja "Mighty Strikes" <me>')
                self.step=3
                return
            if self.step in (3,5):
                name='JobAbility' if self.step==3 else 'WeaponSkill'
                if not self.burst_shots:
                    if b.burst!=name:
                        if self.step==5:
                            self.step=4
                            self.ready=now+.6
                            return
                        raise RuntimeError('Ability failed '+m.notice)
                    self.burst_shots=[.12,.30,.42,.55,.71]
                    self.start_time=c.clock
                if c.clock-self.start_time<(b.burst_end-self.start_time)*self.burst_shots[0]: return
                u.log(f'RouteTest {name} {self.burst_shots.pop(0)} TP={tp} motion={b.mode}')
                u.SystemLibrary.execute_console_command(c.world,'Shot showui')
                if not self.burst_shots:
                    self.step+=1
                    self.ready=now+.55
                return
            if self.step==6:
                if tp>=self.initial_tp: return
                u.log(f'RouteTest Combo TP {self.initial_tp} -> {tp}')
                self.plan.pop(0)
                self.step=0
                return
            if b.active:
                if tp>=1000:
                    self.initial_tp=tp
                    run(m,c,m.player,'/ws Combo <t>')
                    self.step=5
                return
            if not self.subject or self.subject not in c.enemies or not c.enemies[self.subject][4]:
                choices=[k for k,v in c.enemies.items() if v[0]=='Wild_Rabbit' and v[4]==100 and k not in self.used]
                if not choices: return
                self.subject=min(choices)
                self.used.add(self.subject)
                x,y,h=c.enemies[self.subject][1]
                pawn.set_actor_location_and_rotation(u.Vector(x-130,y,h+110),u.Rotator(yaw=0),False,True)
                pc.set_control_rotation(u.Rotator(yaw=34,pitch=-14))
                self.ready=now+1.3
                return
            if self.subject in c.assigned.values():
                b.target=self.subject
                b.menu_action=('Attack',self.subject)
                u.log(f'RouteTest engage {self.subject} TP={tp}')
            self.subject=None
            self.ready=now+1.
            return
        if target=='fight':
            if not c.combat or not c.combat.last: return
            hp,level,xp,swings,hits,bag=c.combat.last
            if xp>0 and swings and hits:
                u.log(f'RouteTest victory {xp} XP {swings} swings {hits} incoming {bag}')
                self.plan.pop(0)
                self.step=0
                self.ready=now+3
                return
            if self.step==0:
                self.subject=next((k for k,v in c.enemies.items() if v[0]=='Wild_Rabbit' and v[4]==100),None)
                if not self.subject: return
                self.step=1
                self.ready=now+10
            if self.step<=2:
                x,y,h=c.enemies[self.subject][1]
                pawn.set_actor_location_and_rotation(u.Vector(x-140,y,h+110),u.Rotator(yaw=0),False,True)
                u.GameplayStatics.get_player_controller(c.world,0).set_control_rotation(u.Rotator(yaw=15,pitch=-15))
                if now<self.ready: return
                if self.step==2 and 'RillReferenceTest' in u.SystemLibrary.get_command_line():
                    if not hasattr(self,'field_steps'):
                        self.field_steps=['N','shot','Q','V','Down','Down','Down','Enter','Enter','shot','Enter','shot','M','V','shot','Enter']
                        if 'RillKitTest' in u.SystemLibrary.get_command_line():
                            self.field_steps[:0]=['M',*(['Down']*4),'Enter','Enter','shot','Enter','shot','M']
                    cmd=self.field_steps.pop(0)
                    if cmd=='shot': u.SystemLibrary.execute_console_command(c.world,'Shot showui')
                    else:
                        self.key=cmd
                        u.SystemLibrary.execute_console_command(c.world,'Input.+key '+cmd)
                    if not self.field_steps: self.step+=1
                    self.ready=now+.5
                    return
                self.key='Tab' if self.step==1 else 'Z'
                u.SystemLibrary.execute_console_command(c.world,'Input.+key '+self.key)
                self.step+=1
                self.ready=now+.5
            elif self.step==3 and '_at' in (c.combat.mode or ''):
                self.step=4
                self.ready=now+.45
            elif self.step==4:
                u.SystemLibrary.execute_console_command(c.world,'Shot')
                self.step=5
            return
        if isinstance(target,str):
            if self.step==0:
                rows=c.enemies if z==100 else read(c.path,z)
                if not rows: return
                self.subject=next((key for key,v in rows.items() if v[0] in ('Wild_Rabbit','Fittesegat')),None)
                if not self.subject: return
                x,y,h=rows[self.subject][1]
                rot=u.Rotator(yaw=90)
                pawn.set_actor_location_and_rotation(u.Vector(x+140,y-450,h+180),rot,False,True)
                u.GameplayStatics.get_player_controller(c.world,0).set_control_rotation(u.Rotator(yaw=100,pitch=-15))
                self.step=1
                self.ready=now+2
            else:
                u.log(f'RouteTest {target} {self.subject} visible={c.assigned}')
                if self.subject not in c.assigned.values():
                    self.ready=float('inf')
                    u.SystemLibrary.execute_console_command(c.world,'quit')
                    return
                u.SystemLibrary.execute_console_command(c.world,'Shot')
                self.plan.pop(0)
                self.step=0
                self.ready=now+1
            return
        if not target:
            u.log('RouteTest complete')
            self.ready=float('inf')
            u.SystemLibrary.execute_console_command(c.world,'quit')
            return
        if self.step==0:
            if target<1000:
                x,y,h=c.travel.routes[z,target]
            else:
                pt=next((p for k,n,p in c.landmarks if k==target),None)
                if not pt: return
                x,y,h=pt
                x+=200
                y-=220
            u.GameplayStatics.get_player_controller(c.world,0).set_control_rotation(u.Rotator(yaw=100,pitch=-12))
            pawn.set_actor_location_and_rotation(u.Vector(x,y,h+120),u.Rotator(yaw=90),False,True)
            self.step=1
            self.ready=now+1.1
        elif self.step==1:
            u.log(f'RouteTest {z} -> {target} {loc} near={c.talk.near}')
            if target>1000:
                if target not in c.talk.near:
                    self.ready=float('inf')
                    u.SystemLibrary.execute_console_command(c.world,'quit')
                    return
                c.talk.close()
                c.talk.target=target
            self.key='F' if target<1000 else 'E'
            u.SystemLibrary.execute_console_command(c.world,'Shot')
            u.SystemLibrary.execute_console_command(c.world,'Input.+key '+self.key)
            self.step=2
            self.ready=now+1
        else:
            if target<1000:
                # A loading frame can swallow the first simulated key event.
                # Retry only when neither a transfer nor an arrival is pending.
                self.step=1
                self.ready=now+.5
                return
            if not c.talk.lines:
                # A resize or loading frame can drop the initial E press.
                # Never repeat an accepted transaction or an in-flight request.
                if c.talk.wait or c.talk.menu or c.talk.turn: return
                self.talk_attempts+=1
                if self.talk_attempts>3:
                    u.log_error(f'No conversation with {target}')
                    self.ready=float('inf')
                    u.SystemLibrary.execute_console_command(c.world,'quit')
                    return
                self.step=1
                self.ready=now+.5
                return
            self.talk_attempts=0
            if c.talk.quest:
                if c.talk.turn=='prince':
                    c.talk.index=int('Prince Trion' in ' '.join(c.talk.lines))
                c.talk.send(2)
                self.ready=now+.4
                return
            u.log(f'RouteTest response {c.talk.lines}')
            if not c.talk.lines[0].startswith(('Delivered.', 'Completed:', 'Quest accepted:')):
                self.ready=float('inf')
                u.SystemLibrary.execute_console_command(c.world,'quit')
                return
            self.plan.pop(0)
            self.step=0
            self.ready=now+.8
