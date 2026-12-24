"""Read the live zone 230 diagnostic feed. No assets are saved."""
from pathlib import Path
import time, math

def read_mobs(path,zone):
    if not path.exists() or time.time()-path.stat().st_mtime>12: return {}
    lines=path.read_text(encoding="utf8",errors="replace").splitlines()
    if len(lines)<2 or lines[0]!=f"RILLMOB1\t{zone}" or lines[-1]!=f"END\t{len(lines)-2}":
        raise ValueError("Incomplete enemy update")
    result={}
    for row in lines[1:-1]:
        key,x,y,z,r,model,hp,animation,name=row.split("\t")
        pos=(100*float(x),100*float(z),-100*float(y))
        if int(key)>>12!=4096+zone or not all(map(math.isfinite,pos)) or not any(pos): continue
        result[int(key)]=(name,pos,int(r)*360/256,int(model),int(hp),int(animation))
    return result

def read(path,zone=230):
    if time.time()-path.stat().st_mtime > 12:
        return {}
    lines=path.read_text(encoding="utf8",errors="replace").splitlines()
    if len(lines)<2 or lines[0]!=f"RILLNPC1\t{zone}" or lines[-1]!=f"END\t{len(lines)-2}":
        raise ValueError("Incomplete NPC update")
    visible={}
    for row in lines[1:-1]:
        key,x,y,z,r,status,name=row.split("\t")
        if status!="0" or not name.strip() or name.startswith(("???","_")):
            continue
        pos=(100*float(x),100*float(z),-100*float(y))
        if all(map(math.isfinite,pos)) and any(pos):
            visible[int(key)]=(name,pos,int(r)*360/256)
    return visible

class Preview:
    def __init__(self,path):
        self.path=Path(path)
        self.labels={}
        self.world=None
        self.delay=0

    def tick(self,dt):
        self.delay-=dt
        if self.delay>0: return
        self.delay=1
        import unreal as u
        editor=u.get_editor_subsystem(u.UnrealEditorSubsystem)
        world=editor.get_editor_world()
        if not world or world.get_name()!="Entry": return
        if self.world!=world:
            self.labels.clear()
            self.world=world
        try: rows=read(self.path)
        except FileNotFoundError: rows={}
        except (ValueError,OSError): return
        actors=u.get_editor_subsystem(u.EditorActorSubsystem)
        for key in self.labels.keys()-rows.keys():
            actors.destroy_actor(self.labels.pop(key))
        if rows and not self.labels:
            editor.set_level_viewport_camera_info(u.Vector(-17000,0,24000),u.Rotator(pitch=-55))
        for key,(name,xyz,yaw) in rows.items():
            point=u.Vector(*xyz)
            rot=u.Rotator(pitch=35,yaw=180)
            if key not in self.labels:
                label=actors.spawn_actor_from_class(u.TextRenderActor,point,rot,transient=True)
                component=label.get_component_by_class(u.TextRenderComponent)
                component.set_mobility(u.ComponentMobility.MOVABLE)
                component.set_world_size(75)
                self.labels[key]=label
            label=self.labels[key]
            label.set_actor_location_and_rotation(point,rot,False,True)
            label.get_component_by_class(u.TextRenderComponent).set_text(f"{name}  {yaw:.0f} deg")
        u.get_editor_subsystem(u.LevelEditorSubsystem).editor_invalidate_viewports()
