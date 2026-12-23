import unreal as u
from pathlib import Path
import sys, math
sys.path.insert(0,str(Path(__file__).parent))
from records import demo, timeline
V,R=u.Vector,u.Rotator
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
assets=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mel=u.MaterialEditingLibrary
folder="/Game/Drift"
def asset(name, cls, factory):
    path=folder+"/"+name
    if assets.does_asset_exist(path):
        return assets.load_asset(path)
    return tools.create_asset(name,folder,cls,factory())

def material(name,r,g,b):
    m=asset(name,u.Material,u.MaterialFactoryNew)
    mel.delete_all_material_expressions(m)
    c=mel.create_material_expression(m,u.MaterialExpressionConstant3Vector,-240,0)
    c.set_editor_property("constant",u.LinearColor(r,g,b,1))
    mel.connect_material_property(c,"",u.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(c,"",u.MaterialProperty.MP_EMISSIVE_COLOR)

    assets.save_loaded_asset(m)
    return m

path=folder+"/Causeway"
if assets.does_asset_exist(path):
    levels.load_level(path)
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith("Rill_"):
            actors.destroy_actor(a)
else:
    assert levels.new_level(path)
ink=material("Slate",.026,.046,.095)
sea=material("Sea",.014,.105,.154)
stone=material("Stone",.16,.225,.30)
ivory=material("Ivory",.67,.59,.45)
gold=material("Gold",2.8,1.14,.25)
blue=material("Ice",.13,2.2,2.7)
rose=material("Ember",3,.27,.11)
sky=material("Sky",.09,.155,.31)
def spawn(cls,p,label,rot=R()):
    a=actors.spawn_actor_from_class(cls,V(*p),rot)
    a.set_actor_label("Rill_"+label)
    return a
def shape(mesh,p,s,m,label="Detail",mobile=False,rot=R()):
    a=spawn(u.StaticMeshActor,p,label,rot)
    c=a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE if mobile else u.ComponentMobility.STATIC)
    c.set_static_mesh(u.load_asset("/Engine/BasicShapes/"+mesh))
    c.set_material(0,m)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    a.set_actor_scale3d(V(*s))
    return a
def box(p,s,m):
    return shape("Cube",p,s,m)
box((0,0,-175),(500,500,1),sea)
for side in (-1,1):
    box((0,side*12000,3000),(245,1,90),sky)
    box((side*12000,0,3000),(1,245,90),sky)
    for i in range(-7,8):
        h=10+9*math.cos(i*1.7+side)
        shape("Cone",(i*1010,side*(4300+300*math.sin(i)),0),(21,23,2*h+10),ink)
    for i in range(-3,4):
        x,y=550*i,side*370
        shape("Cylinder",(x,y,45),(1.35,1.35,4),ink)
        shape("Cylinder",(x,y,242),(1.45,1.45,.12),ivory)
        shape("Sphere",(x,y,290),(.38,.38,.65),gold)
    box((0,side*285,6),(35,.08,.08),gold)
    for x in (-1400,1400):
        box((x,side*305,380),(1.2,1.2,7.6),ink)
        box((x,side*305,690),(1.3,1.3,.27),gold)
    box((side*1400,0,790),(1.7,8.4,.62),ivory)
    box((side*1400,0,835),(1.8,9,.26),ink)
for i in range(-17,18):
    box((100*i,0,-22),(.975,6,.44),stone if i%5 else ivory)
shape("Sphere",(6800,1300,1550),(12,12,12),gold)
spawn(u.DirectionalLight,(0,0,900),"Sun",R(roll=0,pitch=-48,yaw=120))
spawn(u.PlayerStart,(-925,-1060,610),"Start",R(roll=0,pitch=-19,yaw=48))
seq=asset("Crossing",u.LevelSequence,u.LevelSequenceFactoryNew)
for binding in seq.get_bindings():
    binding.remove()
seq.set_display_rate(u.FrameRate(30,1))
seq.set_playback_start(0)
seq.set_playback_end(720)
datafile=Path(__file__).with_name("replay.bin")
data=datafile.read_bytes() if datafile.exists() else b"".join(demo())
frames=timeline(data)
assert frames
def animate(a,keys):
    track=seq.add_possessable(a).add_track(u.MovieScene3DTransformTrack)
    section=track.add_section()
    section.set_range(0,720)
    channels=section.get_all_channels()
    for n,*values in keys:
        for ch,v in zip(channels,values):
            ch.add_key(u.FrameNumber(n*3),float(v),interpolation=u.MovieSceneKeyInterpolation.LINEAR)
for entity,color in ((41,blue),(42,rose)):
    samples=[row for row in frames if row[1]==entity]
    if not samples:
        continue
    for mesh,scale,mat,dz in [("Cone",(.88,.88,1.48),ink,-32),("Sphere",(.57,.57,.57),color,46),("Cube",(.13,1.35,.095),color,110)]:
        keys=[]
        for n,ident,x,y,z,yaw,hp,mp,tp,hpp,mpp in samples:
            sx,sy,sz=scale
            if mesh=="Cube":
                sy*=max(.001,hpp/100)
            keys.append((n,x,y,z+dz,0,0,0,sx,sy,sz))
        a=shape(mesh,keys[0][1:4],scale,mat,str(entity)+mesh,True)
        animate(a,keys)
player=spawn(u.LevelSequenceActor,(0,0,0),"Replay")
player.set_sequence(seq)
settings=player.get_editor_property("playback_settings")
settings.set_editor_property("auto_play",True)
settings.set_editor_property("loop_count",u.MovieSceneSequenceLoopCount(-1))
player.set_editor_property("playback_settings",settings)
assets.save_loaded_asset(seq,False)
assert levels.save_current_level()
print("RILL GENERATED",len(frames))
