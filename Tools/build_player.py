import unreal as u
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
exec((root/"Tools/player_poses.py").read_text(),{})
exec((root/"Tools/build_blends.py").read_text(),{})
def test(*a):print("TEST",*a)
lib=u.EditorAssetLibrary
path="/Game/Player/BP_Hume"
if not lib.does_asset_exist(path):
    fac=u.BlueprintFactory()
    fac.set_editor_property("parent_class",u.Character)
    bp=u.AssetToolsHelpers.get_asset_tools().create_asset("BP_Hume","/Game/Player",u.Blueprint,fac)
    lib.save_loaded_asset(bp)
else: bp=lib.load_asset(path)
dsl=u.get_default_object(u.BlueprintDslToolset)
def call(name,*args):return dsl.call_method(name,args)
U=u.BlueprintEditorLibrary
S=u.get_engine_subsystem(u.SubobjectDataSubsystem)
B=u.SubobjectDataBlueprintFunctionLibrary
def handles():return S.k2_gather_subobject_data_for_blueprint(bp)
def comp(h):return B.get_object_for_blueprint(B.get_data(h),bp)
def add(parent,cls,name):
    for h in handles():
        if isinstance(comp(h),cls):return h
    handle,why=S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent,new_class=cls,blueprint_context=bp))
    if not B.is_handle_valid(handle):raise ValueError(why)
    S.rename_subobject(handle,name)
    return handle
arm=add(handles()[0],u.SpringArmComponent,"Orbit")
cam=add(arm,u.CameraComponent,"Follow")
U.compile_blueprint(bp)
test([(str(comp(h).get_name()) if comp(h) else None) for h in handles()])
lib.save_loaded_asset(bp,False)

test(U.add_member_variable.__doc__)
test(U.pin_type_from_text.__doc__)
if "MotionState" not in [str(x) for x in U.list_member_variable_names(bp)]:
    U.add_member_variable(bp,"MotionState",U.pin_type_from_text("Integer"))
    U.compile_blueprint(bp)
    lib.save_loaded_asset(bp,False)
graph=(root/"Tools/Player.dsl").read_text()
try:
    result=call("Write",path,graph,"")
except Exception as e:
    test(str(e).replace("\n"," ")[:1700])
    raise
U.compile_blueprint(bp)
test("graph compiled")
lib.save_loaded_asset(bp,False)

V,R=u.Vector,u.Rotator
def props(obj,**items):
    for key,value in items.items():obj.set_editor_property(key,value)
def setup(pawn,m,move,boom,camera,capsule):
    props(pawn,use_controller_rotation_yaw=False,auto_possess_player=u.AutoReceiveInput.PLAYER0)
    capsule.set_capsule_size(33,89)
    m.set_skeletal_mesh_asset(u.load_asset("/Game/HumePolished/HumeSmooth"))
    props(m,relative_location=V(0,0,-89),relative_scale3d=V(100,100,100),relative_rotation=R(pitch=180,yaw=180),animation_mode=u.AnimationMode.ANIMATION_BLUEPRINT)
    m.set_anim_instance_class(lib.load_blueprint_class("/Game/Player/ABP_Hume"))
    props(move,max_walk_speed=160.0,orient_rotation_to_movement=True,rotation_rate=R(yaw=600),jump_z_velocity=420.0,gravity_scale=1.2,air_control=.4,braking_deceleration_walking=1600.0)
    props(boom,target_arm_length=405.0,use_pawn_control_rotation=True,do_collision_test=True,target_offset=V(0,0,52),socket_offset=V(0,0,22),enable_camera_lag=True,camera_lag_speed=14.0)
    props(camera,relative_rotation=R(pitch=-9),field_of_view=78.0,use_pawn_control_rotation=False)
cls=bp.generated_class()
cdo=u.get_default_object(cls)
setup(cdo,cdo.mesh,cdo.character_movement,comp(arm),comp(cam),cdo.capsule_component)
lib.save_loaded_asset(bp,False)
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
level="/Game/Player/TrainingGround"
if lib.does_asset_exist(level):
    assert levels.load_level(level)
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith("Field_"):actors.destroy_actor(a)
else: assert levels.new_level(level)
def spawn(cls,pos,label,rot=R()):
    a=actors.spawn_actor_from_class(cls,V(*pos),rot)
    a.set_actor_label("Field_"+label)
    return a
p=spawn(cls,(-880,0,91),"Hume")
boom=p.get_component_by_class(u.SpringArmComponent)
camera=p.get_component_by_class(u.CameraComponent)
test("attachment",camera.get_attach_parent(),boom.get_attach_parent())
setup(p,p.mesh,p.character_movement,boom,camera,p.capsule_component)
def block(pos,size,material,solid=True,shape="Cube",yaw=0):
    a=spawn(u.StaticMeshActor,pos,material,R(yaw=yaw))
    c=a.static_mesh_component
    c.set_static_mesh(u.load_asset("/Engine/BasicShapes/"+shape))
    c.set_material(0,u.load_asset("/Game/Drift/"+material))
    a.set_actor_scale3d(V(*(q/100 for q in size)))
    if not solid:c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    return a
block((0,0,-60),(4400,3400,120),"Stone")
block((0,0,-220),(60000,60000,40),"Sea",False)
for side in (-1,1):
    for center,dimensions in [((0,side*1735,260),(4600,60,540)),((side*2235,0,260),(60,3600,540))]:
        wall=block(center,dimensions,"Slate")
        wall.set_actor_hidden_in_game(True)
        wall.static_mesh_component.set_cast_shadow(False)
        wall.static_mesh_component.set_collision_profile_name("InvisibleWall")
    block((0,side*1700,45),(4480,60,90),"Slate")
    block((side*2200,0,45),(60,3400,90),"Slate")
    block((0,side*1698,91),(4400,62,3),"Gold",False)
    block((side*2198,0,91),(62,3400,3),"Gold",False)
    for y in (-330,330):
        block((side*1560,y,320),(120,120,640),"Slate")
        block((side*1560,y,565),(130,130,24),"Gold",False)
    block((side*1560,0,654),(160,920,60),"Ivory")
    block((side*1560,0,709),(180,990,50),"Slate")
    for i in range(-3,4):
        x=i*510
        block((x,side*1310,136),(128,128,272),"Slate",True,"Cylinder")
        block((x,side*1310,274),(140,140,16),"Ivory",False,"Cylinder")
        block((x,side*1310,327),(54,54,85),"Gold",False,"Sphere")
    for y in (285,305):
        block((0,side*y,.25),(4350,5,.4),"Ivory",False)
    for i in range(-9,10):
        block((i*220,side*299,.6),(22,22,.5),"Gold",False,yaw=45)
    for i in range(3):
        block((i*330-120,side*760,15+i*15),(290,340,30+i*30),"Ivory")
    for i in range(-5,6):
        block((i*420,side*950,.2),(4,1400,.3),"Slate",False)
    block((side*16000,0,3000),(100,33000,12000),"Sky",False)
    block((0,side*16000,3000),(33000,100,12000),"Sky",False)
import math,random
rng=random.Random(123)
for i in range(56):
    t=i*math.tau/56
    d=rng.randint(4900,9200)
    block((d*math.cos(t),d*math.sin(t),-480),(2400,2400,rng.randint(1900,4900)),"Slate",False,"Cone")
block((9800,-2110,2160),(1050,1050,1050),"Gold",False,"Sphere")
for yaw,pitch,power in [(32,-42,5.5),(154,-24,2.8),(-80,-50,1.7)]:
    sun=spawn(u.DirectionalLight,(0,0,600),"Light",R(yaw=yaw,pitch=pitch))
    light=sun.get_component_by_class(u.DirectionalLightComponent)
    light.set_mobility(u.ComponentMobility.MOVABLE)
    light.set_editor_property("forward_shading_priority",int(power))
    light.set_intensity(power)
assert levels.save_current_level()


