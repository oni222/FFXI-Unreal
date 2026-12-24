import unreal as u
import os
from pathlib import Path
region=os.getenv('RILL_REGION','Sandy')
work=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Saved'/region
d=work
t=u.AssetImportTask()
for k,v in dict(automated=True,save=True,replace_existing=True,filename=str(d/'District.glb'),destination_path='/Game/'+region).items(): t.set_editor_property(k,v)
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
for a in t.get_objects():
    if isinstance(a,u.StaticMesh):
        print('CITY',a.get_path_name(),a.get_bounding_box(),len(a.static_materials))
        body=a.get_editor_property('body_setup')
        body.set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        body.set_editor_property('double_sided_geometry',True)
        u.EditorAssetLibrary.save_loaded_asset(a,False)
