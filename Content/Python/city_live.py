import unreal as u
import math,json
from npc_preview import read
from pathlib import Path
from city_travel import Travel,maps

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
        self.locations={}
        self.assets={}
        self.models={}
        shared={}
        manifest=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Tools/NPC230.json'
        records=json.loads(manifest.read_text())
        records.update(json.loads(manifest.with_name('TravelNPCs.json').read_text()))
        for ident,row in records.items():
            self.models[int(ident)]=shared.setdefault(row['look'],'N'+ident)
        self.used={}
        self.step={}

    def switch(self,i,key,body,position,dist):
        model=self.models[key]
        if model not in self.assets:
            base='/Game/Residents/'+model+'/'+model
            mesh=u.load_asset(base)
            idle=u.load_asset(base+'_idl0')
            walk=u.load_asset(base+'_wlk0') if (Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/'Residents'/model/(model+'_wlk0.uasset')).exists() else None
            self.assets[model]=(mesh,idle,walk)
            u.log(f"Resident {key} -> {model} idle={bool(idle)} walk={bool(walk)}")
        mesh,idle,walk=self.assets[model]
        if not mesh or not idle: return False
        prev=self.locations.get(key,position)
        self.locations[key]=position
        if math.dist(prev,position)>1: self.step[key]=1.0
        else: self.step[key]=max(0,self.step.get(key,0)-.15)
        motion=walk if walk and self.step[key]>0 else idle
        c=body.get_component_by_class(u.SkeletalMeshComponent)
        if self.assigned.get(i)!=key:
            c.set_skeletal_mesh_asset(mesh)
            self.assigned[i]=key
            self.used.pop(i,None)
        if self.used.get(i)!=motion:
            c.play_animation(motion,True)
            self.used[i]=motion
        return True

    def tick(self,dt):
        if self.slots and self.talk:
            if self.travel.tick(self): return
            self.talk.tick(self.world)
        self.next-=dt
        if self.next>0: return
        self.next=.15
        if not self.slots:
            world=next((w for w in u.ObjectIterator(u.World) if w.get_name()==maps[self.travel.zone].split('/')[-1]),None)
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
        try: rows=read(self.path,self.travel.zone)
        except FileNotFoundError: rows={}
        except (OSError,ValueError): return
        nearby=[]
        self.landmarks=[(key,rows[key][0],rows[key][1]) for key in (17719328,17719386,17723397,17187490) if key in rows]
        for key,(name,(x,y,z),yaw) in rows.items():
            dist=(x-at.x)**2+(y-at.y)**2+(z-at.z)**2
            if dist<3500**2 and key in self.models:
                nearby.append((dist,key,name,x,y,z,yaw))
        nearby.sort()
        if self.talk: self.talk.near={r[1]:r[2] for r in nearby[:32] if r[0]<=600**2}
        ids=[r[1] for r in nearby[:32]]
        if self.previous!=ids:
            u.log("City NPCs nearby "+str(len(ids))+" "+str([r[2] for r in nearby[:3]]))
            self.previous=ids
        # Keep the same component and animation time when distance ordering changes.
        by_id={row[1]:row for row in nearby[:32]}
        occupied={i:k for i,k in self.assigned.items() if k in by_id}
        remaining=iter(k for k in ids if k not in occupied.values())
        for i in range(32):
            body=self.slots['Body'+str(i)]
            label=self.slots['Name'+str(i)]
            key=occupied.get(i) if i in occupied else next(remaining,None)
            if key is None:
                self.assigned.pop(i,None)
                body.set_actor_hidden_in_game(True)
                label.set_actor_hidden_in_game(True)
                continue
            dist,key,name,x,y,z,yaw=by_id[key]
            visible=self.switch(i,key,body,(x,y,z),dist)
            body.set_actor_hidden_in_game(not visible)
            label.set_actor_hidden_in_game(not visible)
            if not visible: continue
            body.set_actor_location_and_rotation(u.Vector(x,y,z),u.Rotator(pitch=180,yaw=180+yaw),False,True)
            label.set_actor_location_and_rotation(u.Vector(x,y,z+235),u.Rotator(yaw=math.degrees(math.atan2(cam.y-y,cam.x-x))),False,True)
            text=label.get_component_by_class(u.TextRenderComponent)
            text.set_world_size(16)
            text.set_text(('> ' if self.talk and key==self.talk.target else '')+name.replace('_',' '))
