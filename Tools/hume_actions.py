import unreal as u
base="/Game/Exports/Hume01_ba41f696120c/"
mesh=u.load_asset(base+"Hume01")
clip=u.load_asset(base+"Hume01_Anim")
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
def test(*a):print("TEST",*a)

import json,csv
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
records=json.loads((root/"Tools/HumeFrames.json").read_text())
lib=u.EditorAssetLibrary
L=u.AnimationLibrary
total=L.get_num_frames(clip)
assert total+1==sum(r["count"] for r in records)==2634
out="/Game/HumePolished/Actions/"
names={"wlk0":"Walk","idl0":"Idle","run0":"Run","mvl0":"MoveLeft","mvr0":"MoveRight","mvb0":"MoveBack","jmp0":"Jump","jmp1":"Jump","ded0":"Death","ded1":"Death","std0":"Stand","std1":"Stand"}
F=u.FrameNumber
def pose(a,k,b):
    x=L.get_bone_pose_for_frame(a,b,k,False)
    return x.translation,x.rotation
def check(a,start,n):
    assert a.get_editor_property("skeleton")==mesh.get_editor_property("skeleton")
    assert L.get_num_frames(a)==n
    for i in {0,n//2,n}:
        for b in ("bone0002","bone0009","bone0015","bone0024","bone0043"):
            t,q=pose(a,i,b)
            s,r=pose(clip,start+i,b)
            assert (t-s).length()<0.0005 and abs(q.x*r.x+q.y*r.y+q.z*r.z+q.w*r.w)>.9999,(a.get_name(),i,b,t,s,q,r)
for i,row in enumerate(records):
    code=row["code"]
    start,n=row["start"],row["count"]-1
    end=start+n
    name="A_"+names.get(code,"Motion")+"_"+code
    path=out+name
    if not lib.does_asset_exist(path):
        factory=u.AnimSequenceFactory()
        factory.set_editor_property("target_skeleton",clip.get_editor_property("skeleton"))
        a=u.AssetToolsHelpers.get_asset_tools().create_asset(name,out.rstrip("/"),u.AnimSequence,factory)
        ctl=a.controller
        ctl.open_bracket("Sample motion",False)
        ctl.set_frame_rate(u.FrameRate(30,1),False)
        ctl.set_number_of_frames(F(n),False)
        bones=list(L.get_animation_track_names(clip))
        poses=[list(L.get_bone_poses_for_frame(clip,bones,k,False,mesh)) for k in range(start,end+1)]
        for j,bone in enumerate(bones):
            keys=[frame[j] for frame in poses]
            ctl.add_bone_track(bone,False)
            assert ctl.set_bone_track_keys(bone,[t.translation for t in keys],[t.rotation for t in keys],[t.scale3d for t in keys],False)
        ctl.close_bracket(False)
        a.set_editor_property("rate_scale",row["speed"])
        check(a,start,n)
        assert lib.save_loaded_asset(a,False)
    else:
        a=lib.load_asset(path)
        check(a,start,n)
    assert abs(a.get_editor_property("rate_scale")-row["speed"])<.0001
    assert len(L.get_animation_track_names(a))==94
    row.update(asset=path,seconds=round(n/30/row["speed"],4))
    if i%10==0: test(i,name)
with (root/"HumeActions.csv").open("w",newline="") as f:
    writer=csv.DictWriter(f,fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)
test("validated",len(records))

