import unreal as u,json,re,traceback,os
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mel=u.MaterialEditingLibrary
L=u.AnimationLibrary
def material(path,mask):
    name='M_'+path.split('/')[-1]
    out='/Game/Residents/Shading'
    if lib.does_asset_exist(out+'/'+name):return lib.load_asset(out+'/'+name)
    m=tools.create_asset(name,out,u.Material,u.MaterialFactoryNew())
    mel.set_material_usage(m,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    m.set_editor_property('two_sided',True)
    t=mel.create_material_expression(m,u.MaterialExpressionTextureSample,-480,0)
    t.set_editor_property('texture',lib.load_asset(path))
    mp=u.MaterialProperty
    assert mel.connect_material_property(t,'RGB',mp.MP_BASE_COLOR)
    if mask:
        m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
        assert mel.connect_material_property(t,'A',mp.MP_OPACITY_MASK)
    mul=mel.create_material_expression(m,u.MaterialExpressionMultiply,-240,170)
    mul.set_editor_property('const_b',.22)
    mel.connect_material_expressions(t,'RGB',mul,'A')
    mel.connect_material_property(mul,'',mp.MP_EMISSIVE_COLOR)
    for i,(v,prop) in enumerate([(.77,mp.MP_ROUGHNESS),(.23,mp.MP_SPECULAR)]):
        val=mel.create_material_expression(m,u.MaterialExpressionConstant,-240,310+i*90)
        val.set_editor_property('r',v)
        mel.connect_material_property(val,'',prop)
    assert lib.save_loaded_asset(m,False)
    return m

def bind(key,clips,mats):
    dest='/Game/Residents/'+key
    mesh=lib.load_asset(dest+'/'+key)
    src=lib.load_asset(dest+'/'+key+'_Anim')
    assert isinstance(mesh,u.SkeletalMesh) and src,key
    slots=mesh.get_editor_property('materials')
    for i,s in enumerate(slots):
        n=re.sub('[^a-z0-9]','',str(s.material_slot_name).lower())
        if s.material_interface.get_name().startswith('M_Skin_'): continue
        path,mask=mats[max((k for k in mats if n.startswith(k)),key=len)]
        s.set_editor_property('material_interface',material(path,mask))
        slots[i]=s
    mesh.set_editor_property('materials',slots)
    assert lib.save_loaded_asset(mesh,False)
    total=L.get_num_frames(src)+1
    assert total==sum(c[1] for c in clips),(total,clips)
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
    print('BOUND',key,len(slots),clips)
source_root=root/'Saved/NPC230'
if os.getenv('RILL_RESIDENT_ZONE'):
    source_root=source_root/f"Zone{int(os.environ['RILL_RESIDENT_ZONE'])}"
for k,(clips,mats) in json.loads((source_root/'build.json').read_text()).items():
    if lib.does_asset_exist('/Game/Residents/'+k+'/'+k+'_idl0'): continue
    try: bind(k,clips,mats)
    except Exception as e:print('BIND_FAIL',k,str(e),traceback.format_exc()[-200:])
print('BIND_DONE')
