import unreal as u
base="/Game/Exports/Hume01_ba41f696120c/"
mesh=u.load_asset(base+"Hume01")
clip=u.load_asset(base+"Hume01_Anim")
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
def test(*a):print("TEST",*a)

import csv
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
L=u.AnimationLibrary
bones=list(L.get_animation_track_names(clip))
m=u.load_asset("/Game/HumePolished/HumeSmooth")
assert not sub.get_lod_build_settings(m,0).get_editor_property("recompute_normals")
assert u.load_asset("/Game/HumePolished/M_FaceHair").get_editor_property("blend_mode")==u.BlendMode.BLEND_MASKED
count=0
for row in csv.DictReader((root/"HumeActions.csv").open()):
    a=u.load_asset(row["asset"])
    assert a.get_editor_property("skeleton")==m.get_editor_property("skeleton")
    n=int(row["count"])
    assert L.get_num_frames(a)==n-1
    assert abs(a.get_play_length()/a.get_editor_property("rate_scale")-float(row["seconds"]))<.0001
    for k in range(n):
        src=L.get_bone_poses_for_frame(clip,bones,int(row["start"])+k,False,mesh)
        dst=L.get_bone_poses_for_frame(a,bones,k,False,mesh)
        assert len(src)==len(dst)==94
        for x,y in zip(src,dst):
            q=x.rotation
            r=y.rotation
            assert (x.translation-y.translation).length()<.0005 and (x.scale3d-y.scale3d).length()<.0005 and abs(q.x*r.x+q.y*r.y+q.z*r.z+q.w*r.w)>.9999,(a.get_name(),k,x,y)
            count+=1
test("Verified transforms",count)
