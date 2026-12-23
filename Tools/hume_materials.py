import unreal as u
base="/Game/Exports/Hume01_ba41f696120c/"
mesh=u.load_asset(base+"Hume01")
clip=u.load_asset(base+"Hume01_Anim")
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
def test(*a):print("TEST",*a)

dest="/Game/HumePolished/"
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mel=u.MaterialEditingLibrary
m=lib.load_asset(dest+"HumeSmooth") or lib.duplicate_asset(base+"Hume01",dest+"HumeSmooth")
settings=sub.get_lod_build_settings(m,0)
for prop in ("recompute_normals","compute_weighted_normals"):
    settings.set_editor_property(prop,False)
sub.set_lod_build_settings(m,0,settings)
profiles={"hm_hed11":("FaceHair",.66,.24),"hm_ba1_1":("Tunic",.82,.15),"hm_ga1_1":("Gloves",.60,.22),"hm_fa1_1":("Boots",.53,.28),"hm_la1_1":("Trousers",.77,.18)}
slots=m.get_editor_property("materials")
for i,source in enumerate(mesh.get_editor_property("materials")):
    key=source.material_interface.get_name().split("hm_")[-1]
    key="hm_"+key
    label,rough,spec=profiles[key]
    name="M_"+label
    material=lib.load_asset(dest+name) if lib.does_asset_exist(dest+name) else tools.create_asset(name,dest.rstrip("/"),u.Material,u.MaterialFactoryNew())
    mel.set_material_usage(material,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mel.delete_all_material_expressions(material)
    tex=mel.create_material_expression(material,u.MaterialExpressionTextureSample,-480,-150)
    tex.set_editor_property("texture",u.load_asset(base+key))
    mp=u.MaterialProperty
    assert mel.connect_material_property(tex,"RGB",mp.MP_BASE_COLOR)
    if label in ("FaceHair","Tunic"):
        material.set_editor_property("blend_mode",u.BlendMode.BLEND_MASKED)
        material.set_editor_property("two_sided",True)
        material.set_editor_property("opacity_mask_clip_value",.38)
        assert mel.connect_material_property(tex,"A",mp.MP_OPACITY_MASK)
    for j,(value,prop) in enumerate([(rough,mp.MP_ROUGHNESS),(spec,mp.MP_SPECULAR)]):
        scalar=mel.create_material_expression(material,u.MaterialExpressionConstant,-240,150+j*110)
        scalar.set_editor_property("r",value)
        assert mel.connect_material_property(scalar,"",prop)
    assert lib.save_loaded_asset(material,False)
    slot=slots[i]
    slot.set_editor_property("material_interface",material)
    slots[i]=slot
m.set_editor_property("materials",slots)
assert lib.save_loaded_asset(m,False)
test(sub.get_lod_build_settings(m,0))


