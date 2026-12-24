import unreal as u
import os,json
from pathlib import Path
region=os.getenv('RILL_REGION','Sandy')
work=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Saved'/region
parts=json.loads((work/'parts.json').read_text()) if region!='Sandy' else ['']*44
for i in range(len(parts)):
    mesh=u.load_asset('/Game/'+region+'/District/StaticMeshes/Part_'+str(i))
    n=mesh.get_editor_property('nanite_settings')
    if n.enabled:
        n.set_editor_property('enabled',False)
        mesh.set_editor_property('nanite_settings',n)
        assert u.EditorAssetLibrary.save_loaded_asset(mesh,False)
    print('CITY_DETAIL',i)
