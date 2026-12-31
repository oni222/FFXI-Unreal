import unreal as u,json,re,shutil,hashlib,os
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
def task(path,dest):
    t=u.AssetImportTask()
    for k,v in dict(automated=True,save=True,replace_existing=False,filename=str(path),destination_path=dest).items(): t.set_editor_property(k,v)
    return t
source_root=root/'Saved/NPC230'
if os.getenv('RILL_RESIDENT_ZONE'):
    source_root=source_root/f"Zone{int(os.environ['RILL_RESIDENT_ZONE'])}"
cache=source_root/'textures'
cache.mkdir(exist_ok=True)
for d in sorted(source_root.glob('N*')):
    f=d/(d.name+'.fbx')
    if not f.exists() or not (d/'clips.json').is_file():continue
    dest='/Game/Residents/'+d.name
    if (d/'textures.json').exists() and lib.does_asset_exist(dest+'/'+d.name):continue
    jobs=[];textures={};queued=set()
    if not lib.does_asset_exist(dest+'/'+d.name):jobs.append(task(f,dest))
    for png in d.glob('*.png'):
        if png.name.startswith('__'):continue
        stem='Skin_'+hashlib.sha256(png.read_bytes()).hexdigest()[:16]
        path='/Game/Residents/Skins/'+stem
        textures[png.stem.strip()]=path
        if path not in queued and not lib.does_asset_exist(path):
            queued.add(path)
            source=cache/(stem+'.png')
            shutil.copyfile(png,source)
            jobs.append(task(source,'/Game/Residents/Skins'))
    if jobs:tools.import_asset_tasks(jobs)
    (d/'textures.json').write_text(json.dumps(textures))
    if lib.does_asset_exist(dest+'/'+d.name+'_Anim'):
        a=lib.load_asset(dest+'/'+d.name+'_Anim')
        print('NPC_RESULT',d.name,u.AnimationLibrary.get_num_frames(a),a.get_play_length(),(d/'clips.json').read_text())
    else:print('NPC_MISSING',d.name)
