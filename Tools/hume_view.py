import unreal as u
V,R=u.Vector,u.Rotator
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
folder="/Game/Exports/Hume01_ba41f696120c/"
mesh=u.load_asset("/Game/HumePolished/HumeSmooth")
clip=u.load_asset(folder+"Hume01_Anim")
assert clip.get_editor_property("skeleton")==mesh.get_editor_property("skeleton")
path="/Game/HumePreview"
if u.EditorAssetLibrary.does_asset_exist(path):
    levels.load_level(path)
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith("Preview_"): actors.destroy_actor(a)
else:
    assert levels.new_level(path)
def spawn(cls,p,rot=R()):
    a=actors.spawn_actor_from_class(cls,V(*p),rot)
    a.set_actor_label("Preview_"+cls.__name__)
    return a
actor=spawn(u.SkeletalMeshActor,(0,0,0))
c=actor.get_component_by_class(u.SkeletalMeshComponent)
c.set_skeletal_mesh_asset(mesh)
origin,extent=actor.get_actor_bounds(False)
print("HUME",origin,extent,clip.get_play_length())
c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
data=c.get_editor_property("animation_data")
data.set_editor_property("anim_to_play",clip)
data.set_editor_property("saved_looping",True)
data.set_editor_property("saved_playing",True)
c.set_editor_property("animation_data",data)
scale=100
actor.set_actor_rotation(R(pitch=180),False)
actor.set_actor_scale3d(V(scale,scale,scale))
actor.set_actor_location(V(0,0,0),False,True)
for yaw,pitch,power in [(30,-34,4),(150,-30,3),(-90,-55,2)]:
    l=spawn(u.DirectionalLight,(0,0,300),R(pitch=pitch,yaw=yaw))
    l.get_component_by_class(u.DirectionalLightComponent).set_intensity(power)
for pos,size,mat in [((0,0,-10),(20,20,.2),"Stone"),((600,0,300),(.1,20,10),"Slate")]:
    a=spawn(u.StaticMeshActor,pos)
    a.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
    a.static_mesh_component.set_material(0,u.load_asset("/Game/Drift/"+mat))
    a.set_actor_scale3d(V(*size))
spawn(u.PlayerStart,(-163,0,89),R(pitch=-2))
assert levels.save_current_level()


