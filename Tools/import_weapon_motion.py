"""Combine disjoint upper and lower DAT tracks on the playable skeleton."""
import unreal as u,json,uuid,re
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Saved/Wardrobe'
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
L=u.AnimationLibrary
mesh=lib.load_asset('/Game/HumePolished/HumeSmooth')
dest='/Game/HumePolished/Combat'
for key,clips in json.loads((root/'motion.json').read_text()).items():
    if all(lib.does_asset_exist(dest+'/'+key+'_'+c) for c in ('at0','at1','btl')): continue
    tmp='/Game/RillCombatScratch/Stage_'+uuid.uuid4().hex
    t=u.AssetImportTask()
    for k,v in dict(automated=True,save=False,filename=str(root/key/(key+'.fbx')),destination_path=tmp).items():t.set_editor_property(k,v)
    tools.import_asset_tasks([t])
    src=lib.load_asset(tmp+'/'+key+'_Anim')
    source_mesh=lib.load_asset(tmp+'/'+key)
    assert src and L.get_num_frames(src)+1==sum(c[1] for c in clips.values()),key
    bones=list(L.get_animation_track_names(src))
    if key=='Battle83':
        for code,path in dict(idl='/Game/HumePolished/Actions/A_Idle_idl0',wlk='/Game/Player/A_Walk',run='/Game/Player/A_Run',jmp='/Game/Player/A_Jump',ded='/Game/HumePolished/Actions/A_Death_ded0').items():
            a=lib.load_asset(path)
            n=L.get_num_frames(a)+1
            if code in ('jmp','ded'):
                source=lib.load_asset('/Game/HumePolished/Actions/A_'+('Jump_jmp1' if code=='jmp' else 'Death_ded1'))
                offset=0
                high=clips['idl1'][3]
                ref=mesh
            else:
                offset,count,_,high=clips[code+'1']
                assert count==n
                source,ref=src,source_mesh
            tracks=[f'bone{i:04}' for i in high]
            frames=[list(L.get_bone_poses_for_frame(source,tracks,offset+j,False,ref)) for j in range(n)]
            ctl=a.controller
            ctl.open_bracket('Weapon carry',False)
            existing=set(map(str,L.get_animation_track_names(a)))
            for i,b in enumerate(tracks):
                ks=[f[i] for f in frames]
                if b not in existing: ctl.add_bone_track(b,False)
                assert ctl.set_bone_track_keys(b,[k.translation for k in ks],[k.rotation for k in ks],[k.scale3d for k in ks],False)
            ctl.close_bracket(False)
            assert lib.save_loaded_asset(a,False)
            u.log_warning('CARRY '+path)
        lib.delete_directory(tmp)
        continue
    for code in ('at0','at1','btl'):
        name=key+'_'+code
        if lib.does_asset_exist(dest+'/'+name):continue
        lo,n,speed,low=clips[code+'0']
        hi,m,rate,high=clips[code+'1']
        assert abs(speed-rate)<.001 and not set(low).intersection(high)
        fac=u.AnimSequenceFactory()
        fac.set_editor_property('target_skeleton',mesh.get_editor_property('skeleton'))
        a=tools.create_asset(name,dest,u.AnimSequence,fac)
        ctl=a.controller
        ctl.open_bracket('Full body motion',False)
        ctl.set_frame_rate(u.FrameRate(30,1),False)
        ctl.set_number_of_frames(u.FrameNumber(n-1),False)
        for indices,offset,length in ((low,lo,n),(high,hi,m)):
            tracks=[b for b in bones if str(b).lower() in {f'bone{i:04}' for i in indices}]
            assert len(tracks)>10,(bones[:6],indices[:6])
            frames=[list(L.get_bone_poses_for_frame(src,tracks,offset+min(j,length-1),False,source_mesh)) for j in range(n)]
            for i,b in enumerate(tracks):
                ks=[f[i] for f in frames]
                ctl.add_bone_track(b,False)
                assert ctl.set_bone_track_keys(b,[k.translation for k in ks],[k.rotation for k in ks],[k.scale3d for k in ks],False)
        ctl.close_bracket(False)
        a.set_editor_property('rate_scale',speed)
        assert lib.save_loaded_asset(a,False)
        u.log_warning('MOTION '+name+' '+str(len(L.get_animation_track_names(a))))
    lib.delete_directory(tmp)
