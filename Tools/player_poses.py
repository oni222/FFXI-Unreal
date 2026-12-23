import unreal as u
def test(*a):print("TEST",*a)
L=u.AnimationLibrary
mesh=u.load_asset("/Game/HumePolished/HumeSmooth")
def fetch(name):
    a=u.load_asset("/Game/HumePolished/Actions/A_"+name)
    bones=L.get_animation_track_names(a)
    return [list(L.get_bone_poses_for_frame(a,bones,i,False,mesh)) for i in range(L.get_num_frames(a)+1)]

import math
def chain(p,*ids):
    t=p[0]
    for i in ids:t=u.MathLibrary.compose_transforms(p[i],t)
    return t
def mul(a,b):
    x,y,z,w=a
    i,j,k,l=b
    return (w*i+x*l+y*k-z*j,w*j+y*l+z*i-x*k,w*k+z*l+x*j-y*i,w*l-x*i-y*j-z*k)
def quat(q):return q.x,q.y,q.z,q.w
def swing(p,ids,degrees):
    # Rotate in mesh space, then convert back to the bone's local axes.
    x,y,z,w=quat(chain(p,*ids[:-1]).rotation)
    a=math.radians(degrees)/2
    delta=mul(mul((-x,-y,-z,w),(0,math.sin(a),0,math.cos(a))),(x,y,z,w))
    t=p[ids[-1]]
    t.rotation=u.Quat(*mul(delta,quat(t.rotation)))
def save(name,poses,rate):
    folder="/Game/Player"
    path=folder+"/"+name
    if u.EditorAssetLibrary.does_asset_exist(path):a=u.load_asset(path)
    else:
        fac=u.AnimSequenceFactory()
        fac.set_editor_property("target_skeleton",mesh.get_editor_property("skeleton"))
        a=u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.AnimSequence,fac)
    ctl=a.controller
    ctl.open_bracket("Build gameplay poses",False)
    ctl.remove_all_bone_tracks(False)
    ctl.set_frame_rate(u.FrameRate(30,1),False)
    ctl.set_number_of_frames(u.FrameNumber(len(poses)-1),False)
    for j,bone in enumerate(bones):
        keys=[frame[j] for frame in poses]
        ctl.add_bone_track(bone,False)
        assert ctl.set_bone_track_keys(bone,[t.translation for t in keys],[t.rotation for t in keys],[t.scale3d for t in keys],False)
    ctl.close_bracket(False)
    a.set_editor_property("rate_scale",rate)
    assert u.EditorAssetLibrary.save_loaded_asset(a,False)
    test(name,len(poses))
bones=L.get_animation_track_names(u.load_asset("/Game/HumePolished/Actions/A_Walk_wlk0"))
assert all(str(b)==f"bone{i:04}" for i,b in enumerate(bones))
for action,amp,bend,rate in [("Walk_wlk0",23,11,.52),("Run_run0",43,56,.55)]:
    poses=fetch(action)
    delta=[chain(p,1,2,25,32,33,34,35,36).translation.x-chain(p,1,2,25,26,27,28,29,30).translation.x for p in poses]
    peak=max(map(abs,delta))
    for p,d in zip(poses,delta):
        for ids,side in [([1,2,48,49,50,60,63,64],1),([1,2,48,49,50,74,77,78],-1)]:
            swing(p,ids,side*amp*d/peak-bend*.52)
            swing(p,ids+[ids[-1]+1],bend)
    save("A_"+action.split("_")[0],poses,rate)
poses=fetch("Jump_jmp0")
upper=fetch("Jump_jmp1")
for i,p in enumerate(poses):
    p[48:]=upper[i][48:]
    v=p[2].translation
    p[2].translation=u.Vector(v.x,max(-.075,min(.02,v.y)),v.z)
save("A_Jump",poses,.51)
