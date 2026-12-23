import unreal as u
for i in range(44):
    mesh=u.load_asset('/Game/Sandy/District/StaticMeshes/Part_'+str(i))
    n=mesh.get_editor_property('nanite_settings')
    if n.enabled:
        n.set_editor_property('enabled',False)
        mesh.set_editor_property('nanite_settings',n)
        assert u.EditorAssetLibrary.save_loaded_asset(mesh,False)
    print('CITY_DETAIL',i)
