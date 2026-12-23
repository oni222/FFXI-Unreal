import unreal as u
import math
from npc_preview import read
from pathlib import Path

class City:
    def __init__(self,path):
        self.path=Path(path)
        self.slots={}
        self.next=0
        self.previous=None

    def tick(self,dt):
        self.next-=dt
        if self.next>0: return
        self.next=.15
        if not self.slots:
            world=next((w for w in u.ObjectIterator(u.World) if w.get_name()=="SouthernSanDoria"),None)
            if not world: return
            self.world=world
            for a in u.GameplayStatics.get_all_actors_of_class(world,u.Actor):
                for tag in a.get_editor_property("tags"):
                    if str(tag).startswith(("Body","Name")): self.slots[str(tag)]=a
            u.log("City NPC slots "+str(len(self.slots)))
            if not self.slots: return
        p=u.GameplayStatics.get_player_pawn(self.world,0)
        if not p: return
        at=p.get_actor_location()
        cam=u.GameplayStatics.get_player_camera_manager(self.world,0).get_camera_location()
        try: rows=read(self.path)
        except FileNotFoundError: rows={}
        except (OSError,ValueError): return
        nearby=[]
        for key,(name,(x,y,z),yaw) in rows.items():
            dist=(x-at.x)**2+(y-at.y)**2+(z-at.z)**2
            if dist<3500**2 and name[0].isalpha() and not name.startswith(("Door","Home Point","Chocobo","Wooden","Signpost")):
                nearby.append((dist,key,name,x,y,z,yaw))
        nearby.sort()
        ids=[r[1] for r in nearby[:32]]
        if self.previous!=ids:
            u.log("City NPCs nearby "+str(len(ids))+" "+str([r[2] for r in nearby[:3]]))
            self.previous=ids
        for i in range(32):
            body=self.slots['Body'+str(i)]
            label=self.slots['Name'+str(i)]
            body.set_actor_hidden_in_game(i>=len(ids))
            label.set_actor_hidden_in_game(i>=len(ids))
            if i>=len(ids): continue
            dist,key,name,x,y,z,yaw=nearby[i]
            body.set_actor_location_and_rotation(u.Vector(x,y,z),u.Rotator(pitch=180,yaw=180+yaw),False,True)
            label.set_actor_location_and_rotation(u.Vector(x,y,z+190),u.Rotator(yaw=math.degrees(math.atan2(cam.y-y,cam.x-x))),False,True)
            label.get_component_by_class(u.TextRenderComponent).set_text(name.replace('_',' '))

