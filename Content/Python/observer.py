import rill_models
import unreal as u
import snapshot

class Observer:
    def __init__(self, path):
        self.path = path
        self.actors = u.get_editor_subsystem(u.EditorActorSubsystem)
        self.editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
        self.view = u.get_editor_subsystem(u.LevelEditorSubsystem)
        self.markers = {}
        self.anchor = None
        self.elapsed = 0
        self.world = None
        self.status = None

    def tick(self, dt):
        self.elapsed += dt
        if self.elapsed < .25:
            return
        self.elapsed = 0
        try:
            zone,players = snapshot.read(self.path)
        except FileNotFoundError:
            zone,players = None,{}
        except (ValueError,OSError):
            return
        world = self.editor.get_editor_world()
        if not world or world.get_name()!="Entry":
            return
        if self.world != world:
            self.world = world
            self.sun = self.actors.spawn_actor_from_class(u.DirectionalLight,u.Vector(),u.Rotator(pitch=-45,yaw=35),transient=True)
            self.markers.clear()
            self.anchor = None
        status = (zone,len(players))
        if status != self.status:
            u.log("Rill zone / player count: "+str(status))
            self.status = status
        for key in self.markers.keys()-players.keys():
            for actor in self.markers.pop(key)[:2]:
                self.actors.destroy_actor(actor)
        if not players:
            self.anchor = None
            return
        if self.anchor not in players:
            self.anchor = min(players)
        origin = u.Vector(*players[self.anchor][:3])
        for key,(x,y,z,r,hp,mp,tp,hpp,mpp) in players.items():
            pos = u.Vector(x,y,z)
            if key not in self.markers:
                body,lift,yaw = rill_models.spawn(self.actors,key,pos,self.anchor)
                label = self.actors.spawn_actor_from_class(u.TextRenderActor,pos,u.Rotator(),transient=True)
                self.markers[key] = body,label,lift,yaw
                label.get_component_by_class(u.TextRenderComponent).set_mobility(u.ComponentMobility.MOVABLE)
                if key==self.anchor:
                    self.editor.set_level_viewport_camera_info(origin+u.Vector(-900,0,550),u.Rotator(pitch=-25))
            body,label,lift,yaw = self.markers[key]
            body.set_actor_location_and_rotation(pos+u.Vector(0,0,lift),u.Rotator(yaw=yaw+r*360/256),False,True)
            label.set_actor_location_and_rotation(pos+u.Vector(0,0,215),u.Rotator(yaw=180),False,True)
            label.get_component_by_class(u.TextRenderComponent).set_text(f"#{key}   HP {hp}   MP {mp}   TP {tp}")
        self.view.editor_invalidate_viewports()

