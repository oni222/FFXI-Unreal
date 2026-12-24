import unreal as u
from pathlib import Path
import json
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
rows=json.loads((root/'Tools/NPC230.json').read_text())
for extra in ('TravelNPCs','Population'):
    rows.update(json.loads((root/f'Tools/{extra}.json').read_text()))
unique={}
for key,row in rows.items():unique.setdefault(row['look'],'N'+key)
tools=u.MaterialEditingLibrary
slots=0
walks=0
for key in unique.values():
    path='/Game/Residents/'+key+'/'+key
    mesh=u.load_asset(path)
    assert isinstance(mesh,u.SkeletalMesh),key
    for slot in mesh.get_editor_property('materials'):
        m=slot.material_interface
        assert m.get_name().startswith('M_Skin_') and isinstance(tools.get_material_property_input_node(m,u.MaterialProperty.MP_BASE_COLOR).get_editor_property('texture'),u.Texture2D),(path,m)
        slots+=1
    for suffix in ['_idl0','_wlk0','_run0','_btl0','_cor0']:
        if suffix!='_idl0':
            if not u.EditorAssetLibrary.does_asset_exist(path+suffix):continue
            if suffix=='_wlk0': walks+=1
        seq=u.load_asset(path+suffix)
        assert seq.get_play_length()>0 and seq.get_editor_property('skeleton')==mesh.get_editor_property('skeleton'),path
print('RESIDENT_AUDIT',len(rows),len(unique),slots,walks)
