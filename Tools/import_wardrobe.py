import unreal as u,json,re,traceback
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mel=u.MaterialEditingLibrary
L=u.AnimationLibrary
def material(path,mask):
    name='M_'+path.split('/')[-1]
    out='/Game/Wardrobe/Shading'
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

import shutil,hashlib
stage=root/'Saved/Wardrobe'
data=json.loads((stage/'models.json').read_text())
sources=json.loads((stage/'textures.json').read_text())
dest='/Game/Wardrobe'
def task(path,folder):
    t=u.AssetImportTask()
    for k,v in dict(automated=True,save=True,replace_existing=False,filename=str(path),destination_path=folder).items():
        t.set_editor_property(k,v)
    return t

def bind(key):
    folder=dest+'/'+key
    path=folder+'/'+key
    materials={}
    jobs=[]
    if not lib.does_asset_exist(path):jobs.append(task(stage/key/(key+'.fbx'),folder))
    for label,(file,mask) in sources[key].items():
        source=stage/key/file
        tex='T_'+hashlib.sha256(source.read_bytes()).hexdigest()[:16]
        target=dest+'/Textures/'+tex
        if not lib.does_asset_exist(target):
            temp=stage/(tex+'.png')
            shutil.copyfile(source,temp)
            jobs.append(task(temp,dest+'/Textures'))
        materials[label]=(target,mask)
    if jobs: tools.import_asset_tasks(jobs)
    mesh=lib.load_asset(path)
    assert isinstance(mesh,u.SkeletalMesh),key
    slots=mesh.get_editor_property('materials')
    assert slots
    for i,s in enumerate(slots):
        n=re.sub('[^a-z0-9]','',str(s.material_slot_name).lower())
        matches=[m for m in materials if n.startswith(m) or n.startswith(m.removeprefix('tim'))]
        if not matches and len(materials)==1:matches=list(materials)
        assert matches,(key,n,list(materials))
        tex,mask=materials[max(matches,key=len)]
        m=material(tex,mask)
        if key=='Face': m=lib.load_asset('/Game/HumePolished/M_FaceHair')
        s.set_editor_property('material_interface',m)
        slots[i]=s
    mesh.set_editor_property('materials',slots)
    assert lib.save_loaded_asset(mesh,False)
    return True

done={}
for key in sorted(sources,key=lambda k:(k not in {'Face','W30_110','W28_15','W28_7','W28_52','W28_84','W28_116','W28_60','W28_92','W28_124'},k)):
    try:
        bind(key)
        done[key]=data['models'][key]
        u.log_warning('WARDROBE OK '+key)
    except Exception as exc:
        u.log_warning('WARDROBE FAILED '+str((key,exc)))
if len(done)!=len(data['models']):
    raise RuntimeError('Incomplete export or import. Keeping the previous equipment manifest.')
data['models']=done
(root/'Tools/HumeWardrobe.json').write_text(json.dumps(data,indent=1))
u.log_warning('WARDROBE TOTAL '+str(len(done)))
