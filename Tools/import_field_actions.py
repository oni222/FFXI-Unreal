"""Join paired lower/upper DAT tracks from the Hume action import."""
import unreal as u
import struct
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
raw=(root/'Saved/Wardrobe/skeleton.dat').read_bytes()
tracks={}
i=0
while i+26<len(raw):
    tag=struct.unpack_from('<I',raw,i+4)[0]
    size=((tag>>7)&524287)*16
    assert size>0
    if tag&127==43:
        tracks[raw[i:i+4].decode()]=[struct.unpack_from('<H',raw,i+26+84*j)[0] for j in range(raw[i+18])]
    i+=size
lib=u.EditorAssetLibrary
mesh=lib.load_asset('/Game/HumePolished/HumeSmooth')
skeleton=mesh.get_editor_property('skeleton')
L=u.AnimationLibrary
out='/Game/HumePolished/Combat'
for family in ('mw','mb','sh','sf','sk'):
    for phase in range(3):
        code=family+str(phase)
        if code+'0' not in tracks: continue
        name='BattleField_'+code
        if lib.does_asset_exist(out+'/'+name): continue
        parts=[lib.load_asset('/Game/HumePolished/Actions/A_Motion_'+code+suffix) for suffix in '01']
        assert all(parts)
        n=L.get_num_frames(parts[0])
        assert n==L.get_num_frames(parts[1])
        assert not set(tracks[code+'0']).intersection(tracks[code+'1'])
        factory=u.AnimSequenceFactory()
        factory.set_editor_property('target_skeleton',skeleton)
        a=u.AssetToolsHelpers.get_asset_tools().create_asset(name,out,u.AnimSequence,factory)
        ctl=a.controller
        ctl.open_bracket('Join field action',False)
        ctl.set_frame_rate(u.FrameRate(30,1),False)
        ctl.set_number_of_frames(u.FrameNumber(n),False)
        for source,suffix in zip(parts,'01'):
            ids={f'bone{b:04}' for b in tracks[code+suffix]}
            bones=[b for b in L.get_animation_track_names(source) if str(b).lower() in ids]
            assert len(bones)>10
            poses=[list(L.get_bone_poses_for_frame(source,bones,k,False,mesh)) for k in range(n+1)]
            for j,bone in enumerate(bones):
                keys=[frame[j] for frame in poses]
                ctl.add_bone_track(bone,False)
                assert ctl.set_bone_track_keys(bone,[k.translation for k in keys],[k.rotation for k in keys],[k.scale3d for k in keys],False)
        ctl.close_bracket(False)
        a.set_editor_property('rate_scale',parts[0].get_editor_property('rate_scale'))
        assert lib.save_loaded_asset(a,False)
        u.log_warning('FieldAction '+name+' '+str(len(L.get_animation_track_names(a))))
