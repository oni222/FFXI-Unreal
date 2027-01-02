import unreal as u
import math,json,time
from npc_preview import read,read_mobs
from pathlib import Path
from city_travel import Travel,maps

def battle_active(path,now):
    # Only a joined field character has a current battle heartbeat. Empty
    # snapshots are also sent to remote seats on leaving a field.
    try:
        stat=path.stat()
        return stat.st_size>0 and now-stat.st_mtime<3
    except OSError:
        return False

def population_files(path,zone):
    """The map server shares feeds. Remote guests mirror NPCs in their seat."""
    seat=path.parent
    shared=seat.parent if seat.name in ('second','seat3','seat4','seat5','seat6') else seat
    npcs=seat if shared.name in ('remote','LanTest') else shared
    return npcs/path.name, shared/f'rill-mobs-{zone}.tsv'


def local_mob_models(root):
    """Expose only complete, locally imported fixed-model packages."""
    for manifest in sorted((root/'Saved/NPC230').glob('Zone[0-9]*.json')):
        for ident,row in json.loads(manifest.read_text()).items():
            if not ident.isdecimal() or 'fixed' not in row['files']: continue
            look=bytes.fromhex(row['look'])
            if len(look)!=20 or look[:2]!=b'\0\0': continue
            model='N'+ident
            folder=root/'Content/Residents'/model
            if all((folder/(model+suffix+'.uasset')).is_file() for suffix in ('','_idl0')):
                yield int.from_bytes(look[2:4],'little'),model


class City:
    def __init__(self,path):
        self.path=Path(path)
        self.travel=Travel(self.path.parent)
        self.landmarks=[]
        from city_talk import Talk
        self.talk=Talk(self.path) if self.path.with_name('rill-dialog.json').exists() else None
        self.slots={}
        self.next=0
        self.previous=None
        self.assigned={}
        self.appearance={}
        self.locations={}
        self.assets={}
        self.models={}
        self.fixed={}
        self.mob_outfits={}
        self.enemies={}
        self.blends={}
        self.ground={}
        self.peer_dress={}
        self.clock=0
        self.combat=None
        self.battle_check=0
        self.battle_seen=0
        from character_menu import Menu
        from wardrobe import Wardrobe
        self.wardrobe=Wardrobe()
        self.menu=Menu(self.path.parent)
        shared={}
        manifest=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Tools/NPC230.json'
        records=json.loads(manifest.read_text())
        records.update(json.loads(manifest.with_name('TravelNPCs.json').read_text()))
        records.update(json.loads(manifest.with_name('Population.json').read_text()))
        for ident,row in records.items():
            self.models[int(ident)]=shared.setdefault(row['look'],'N'+ident)
            if 'fixed' in row['files']:
                self.fixed[int.from_bytes(bytes.fromhex(row['look'])[2:4],'little')]=self.models[int(ident)]
        for key,model in local_mob_models(manifest.parents[1]):
            self.fixed.setdefault(key,model)
        matches=self.path.with_name('rill-residents.json')
        if matches.is_file():
            catalog=json.loads(matches.read_text())
            for ident,look in catalog.get('npcs',catalog).items():
                if look in shared: self.models[int(ident)]=shared[look]
            # Appearances alone do not spawn NPCs. Only the live frame
            # supplies visible, named entities with valid world coordinates.
            for key,idents in catalog.get('fixed_npcs',{}).items():
                model=self.fixed.get(int(key))
                if model:
                    for ident in idents: self.models.setdefault(int(ident),model)
            for ident,look in catalog.get('outfits',{}).items():
                model=int.from_bytes(bytes.fromhex(look)[2:4],'little')
                self.mob_outfits[int(ident),model]=shared.get(look)
                # The Ghrah mixin changes the elemental effect ID on spawn.
                # Only these exact composite appearances share body 1160.
                if look.startswith('0600') and look[8:]=='00'*16 and 1161<=model<=1169:
                    variants=(1169,) if model==1169 else range(1161,1169)
                    for variant in variants:
                        self.mob_outfits[int(ident),variant]=shared.get(look) or self.fixed.get(1160)
        self.used={}
        self.step={}

    def ground_height(self,key,x,y,z,pawn):
        # The local map can keep a spawn's original altitude while roaming.
        # Use a short terrain trace, preserving the authoritative horizontal pose.
        prior=self.ground.get(key)
        if prior and prior[:3]==(x,y,z): return prior[3]
        height=z
        hit=u.SystemLibrary.line_trace_single(self.world,u.Vector(x,y,z+300),u.Vector(x,y,z-550),
            u.TraceTypeQuery.TRACE_TYPE_QUERY1,True,[pawn],u.DrawDebugTrace.NONE,True)
        if hit:
            fields=hit.to_tuple()
            if fields[0] and fields[6].z>.4:
                height=fields[5].z
        self.ground[key]=(x,y,z,height)
        return height

    def mob_model(self,key,model):
        return self.mob_outfits.get((key,model),self.fixed.get(model))

    def switch(self,i,key,body,position,dist):
        enemy=self.enemies.get(key)
        model=self.mob_model(key,enemy[3]) if enemy else self.models[key]
        if not model: return False
        if key<0 and model not in self.assets:
            self.assets[model]=(u.load_asset('/Game/HumePolished/HumeSmooth'),
                u.load_asset('/Game/HumePolished/Actions/A_Idle_idl0'),
                {'wlk0':u.load_asset('/Game/Player/A_Walk'),'run0':u.load_asset('/Game/Player/A_Run')})
        if model not in self.assets:
            base='/Game/Residents/'+model+'/'+model
            mesh=u.load_asset(base)
            idle=u.load_asset(base+'_idl0')
            folder=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/'Residents'/model
            clips={s:u.load_asset(base+'_'+s) for s in ('wlk0','run0','btl0','cor0','at00') if (folder/(model+'_'+s+'.uasset')).exists()}
            if 'at00' not in clips and (folder/(model+'_at10.uasset')).is_file():
                clips['at00']=u.load_asset(base+'_at10')
            self.assets[model]=(mesh,idle,clips)
            u.log(f"Resident {key} -> {model} idle={bool(idle)} clips={list(clips)}")
        mesh,idle,clips=self.assets[model]
        if not mesh or not idle: return False
        prev=self.locations.get(key,position)
        self.locations[key]=position
        distance=math.dist(prev,position)
        if distance>1: self.step[key]=(.38,distance)
        remaining,speed=self.step.get(key,(0,0))
        self.step[key]=(max(0,remaining-.1),speed)
        motion=idle
        if enemy and enemy[4]==0: motion=clips.get('cor0',idle)
        elif enemy and self.combat and 'at00' in clips and self.clock-self.combat.attacks.get(key,-100)<clips['at00'].get_play_length():
            motion=clips['at00']
        elif remaining:
            motion=(clips.get('run0') if speed>95 else None) or clips.get('wlk0') or clips.get('run0') or idle
        elif enemy and enemy[5]==1: motion=clips.get('btl0',idle)
        c=body.get_component_by_class(u.SkeletalMeshComponent)
        if self.assigned.get(i)!=key or self.appearance.get(i)!=model:
            c.set_skeletal_mesh_asset(mesh)
            self.appearance[i]=model
            self.assigned[i]=key
            self.used.pop(i,None)
        if key<0:
            peer=self.menu.peer
            slot=-key-1
            root=peer.folder.parent if peer.seat else peer.folder
            folder=root if not slot else root/('second' if slot==1 else f'seat{slot+1}')
            look=peer.folder/f'look{slot}.json' if root.name=='remote' else folder/'rill-look.json'
            try:
                who,gear=json.loads(look.read_text())
                if who==peer.group[slot][1]:
                    keys,_=self.wardrobe.look({int(k):v for k,v in gear.items()})
                    if self.peer_dress.get(key)!=(c,keys) and self.wardrobe.dress(c,keys):
                        self.peer_dress[key]=(c,keys)
            except (OSError,ValueError,TypeError,AttributeError): pass
        if self.used.get(i)!=motion:
            c.play_animation(motion,motion!=clips.get('at00'))
            self.used[i]=motion
        return True

    def tick(self,dt):
        self.clock+=dt
        if self.slots:
            for i,(start,origin,end,height) in self.blends.items():
                t=min(1,(self.clock-start)/.2)
                if t>=1 and self.clock-dt>=start+.2: continue
                x,y,z=(a+(b-a)*t for a,b in zip(origin,end))
                self.slots['Body'+str(i)].set_actor_location(u.Vector(x,y,z),False,True)
                self.slots['Name'+str(i)].set_actor_location(u.Vector(x,y,z+height),False,True)
        else:
            self.blends.clear()
        if self.slots and self.talk:
            if self.clock>=self.battle_check:
                self.battle_check=self.clock+.1
                if self.travel.zone not in (230,231) and battle_active(self.path.parent/'rill-battle.tsv',time.time()):
                    self.battle_seen=self.clock
                    if not self.combat:
                        from city_combat import Combat
                        self.combat=Combat(self.path.parent)
                elif self.combat and self.clock-self.battle_seen>.5:
                    # Tolerate the server truncating a file during a frame.
                    self.combat=None
                    u.RillLogin.field_effect('',0.,u.Vector(0,0,0),False)
                    u.RillLogin.message_line(2,'')
            menu_open=self.menu.tick(self)
            self.wardrobe.update(self.world,self.menu.player,self.menu.peer.folder)
            if menu_open or not self.talk.target:
                u.RillLogin.message_line(0,chr(10).join(self.menu.navigation.history))
            if not menu_open:
                if self.travel.tick(self): return
                self.talk.tick(self.world)
                if not (self.talk.menu or self.talk.lines or self.talk.wait or self.talk.turn):
                    u.RillLogin.message_line(0,chr(10).join(self.menu.navigation.history))
            if self.combat:
                self.combat.tick(self)
        self.next-=dt
        if self.next>0: return
        self.next=.1
        if not self.slots:
            world=next((w for w in u.ObjectIterator(u.World) if w.get_name()==maps.get(self.travel.zone,maps[230]).split('/')[-1]),None)
            if not world: return
            self.world=world
            for a in u.GameplayStatics.get_all_actors_of_class(world,u.Actor):
                for tag in a.get_editor_property("tags"):
                    if str(tag).startswith(("Body","Name")): self.slots[str(tag)]=a
            u.log("City NPC slots "+str(len(self.slots)))
            if not self.slots: return
        p=u.GameplayStatics.get_player_pawn(self.world,0)
        if not p: return
        self.travel.enter(self,p)
        at=p.get_actor_location()
        cam=u.GameplayStatics.get_player_camera_manager(self.world,0).get_camera_location()
        npc_file,mob_file=population_files(self.path,self.travel.zone)
        try: rows=read(npc_file,self.travel.zone)
        except FileNotFoundError: rows={}
        except (OSError,ValueError): return
        try:
            self.enemies=read_mobs(mob_file,self.travel.zone) if self.travel.zone!=230 else {}
        except (OSError,ValueError): return
        rows.update({k:m[:3] for k,m in self.enemies.items() if self.mob_model(k,m[3])})
        peer=self.menu.peer
        for slot,r in peer.group.items():
            if r[3]!='1': continue
            x,y,z=map(float,r[8:11])
            key=-1-slot
            self.models[key]='PeerHume'
            rows[key]=(r[1],(x*100,y*100,-z*100-89),int(r[12])*360/256)
        nearby=[]
        self.landmarks=[(key,rows[key][0],rows[key][1]) for key in (17719328,17719386,17723397,17187490) if key in rows]
        for key,(name,(x,y,z),yaw) in rows.items():
            dist=(x-at.x)**2+(y-at.y)**2+(z-at.z)**2
            if dist<3500**2 and (key in self.models or key in self.enemies):
                nearby.append((dist,key,name,x,y,z,yaw))
        nearby.sort()
        self.radar=nearby
        if self.talk: self.talk.near={r[1]:r[2] for r in nearby[:32] if r[1]>=0 and r[0]<=600**2 and (self.travel.zone==230 or r[1] in (17723397,17187490))}
        # Keep each wardrobe bound to a dedicated actor.
        ids=[r[1] for r in nearby if r[1]>=0][:26]+[r[1] for r in nearby if r[1]<0]
        if self.previous!=ids:
            u.log("City NPCs nearby "+str(len(ids))+" "+str([r[2] for r in nearby[:3]]))
            self.previous=ids
        # Keep the same component and animation time when distance ordering changes.
        by_id={row[1]:row for row in nearby if row[1] in ids}
        occupied={i:k for i,k in self.assigned.items() if k in by_id}
        remaining=iter(k for k in ids if k>=0 and k not in occupied.values())
        for i in range(32):
            body=self.slots['Body'+str(i)]
            label=self.slots['Name'+str(i)]
            key=(25-i if 25-i in by_id else None) if i>=26 else occupied.get(i) if i in occupied else next(remaining,None)
            if key is None:
                self.blends.pop(i,None)
                self.assigned.pop(i,None)
                body.set_actor_hidden_in_game(True)
                label.set_actor_hidden_in_game(True)
                continue
            dist,key,name,x,y,z,yaw=by_id[key]
            same=self.assigned.get(i)==key
            enemy=self.enemies.get(key)
            height=235
            if enemy:
                z=self.ground_height(key,x,y,z,p)
            goal=x,y,z
            visible=self.switch(i,key,body,(x,y,z),dist)
            body.set_actor_hidden_in_game(not visible)
            label.set_actor_hidden_in_game(not visible or not self.menu.settings['Enemy Names' if enemy else 'NPC Names'])
            if not visible: continue
            if enemy:
                # Flying creatures can have the entire mesh above the pivot.
                # Place names above the actual bounds, not the height alone.
                centre,extent=body.get_actor_bounds(False)
                height=max(75,min(620,centre.z+extent.z-body.get_actor_location().z+38))
                # Ghrah's hover is in its idle clip, outside the imported
                # reference bounds. Leave room above the top of the orbit.
                if 1160<=enemy[3]<=1169:
                    height=max(height,280)
            if not same: self.blends.pop(i,None)
            if same and (enemy or key<0):
                pos=body.get_actor_location()
                origin=pos.x,pos.y,pos.z
                if 1<math.dist(origin,goal)<600:
                    if i not in self.blends or self.blends[i][2]!=goal:
                        self.blends[i]=(self.clock,origin,goal,height)
                    x,y,z=origin
                else: self.blends.pop(i,None)
            body.set_actor_location_and_rotation(u.Vector(x,y,z),u.Rotator(pitch=180,yaw=180+yaw),False,True)
            label.set_actor_location_and_rotation(u.Vector(x,y,z+height),u.Rotator(yaw=math.degrees(math.atan2(cam.y-y,cam.x-x))),False,True)
            text=label.get_component_by_class(u.TextRenderComponent)
            text.set_world_size(16)
            text.set_text_render_color(u.Color(r=255,g=247,b=168,a=255) if enemy else u.Color(r=158,g=255,b=169,a=255))
            text.set_text(('> ' if (self.talk and key==self.talk.target) or (self.combat and key==self.combat.target) else '')+name.replace('_',' '))
