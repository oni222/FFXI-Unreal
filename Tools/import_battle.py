import unreal as u,json,uuid
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
L=u.AnimationLibrary
for meta in sorted((root/'Saved/Battle').glob('*/clips.json')):
    key=meta.parent.name
    if key.startswith('N177'): continue
    dest='/Game/Residents/'+key if key!='Hume' else '/Game/HumePolished/Actions'
    mesh=lib.load_asset(dest+'/'+key if key!='Hume' else '/Game/Exports/Hume01_ba41f696120c/Hume01')
    clips=json.loads(meta.read_text())
    if all(lib.does_asset_exist(dest+'/'+key+'_'+c[0]) for c in clips):continue
    # Only remove the transient directory created for this import.
    tmp='/Game/RillCombatScratch/Stage_'+uuid.uuid4().hex
    t=u.AssetImportTask()
    for k,v in dict(automated=True,save=False,filename=str(meta.parent/(key+'.fbx')),destination_path=tmp).items():t.set_editor_property(k,v)
    tools.import_asset_tasks([t])
    src=lib.load_asset(tmp+'/'+key+'_Anim')
    assert src and L.get_num_frames(src)+1==sum(c[1] for c in clips),key
    bones=list(L.get_animation_track_names(src))
    start=0
    for code,count,speed in clips:
        name=key+'_'+code
        if not lib.does_asset_exist(dest+'/'+name):
            fac=u.AnimSequenceFactory()
            fac.set_editor_property('target_skeleton',mesh.get_editor_property('skeleton'))
            a=tools.create_asset(name,dest,u.AnimSequence,fac)
            ctl=a.controller
            ctl.open_bracket('NPC motion',False)
            ctl.set_frame_rate(u.FrameRate(30,1),False)
            ctl.set_number_of_frames(u.FrameNumber(count-1),False)
            frames=[list(L.get_bone_poses_for_frame(src,bones,j,False,mesh)) for j in range(start,start+count)]
            for i,b in enumerate(bones):
                ks=[f[i] for f in frames]
                ctl.add_bone_track(b,False)
                assert ctl.set_bone_track_keys(b,[k.translation for k in ks],[k.rotation for k in ks],[k.scale3d for k in ks],False)
            ctl.close_bracket(False)
            a.set_editor_property('rate_scale',speed)
            assert lib.save_loaded_asset(a,False)
        start+=count
    print("BATTLE_OK",key)
    lib.delete_directory(tmp)
