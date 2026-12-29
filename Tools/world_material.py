"""Base material for landscape sections loaded from the local DAT cache."""
import unreal as u
path='/Game/Player/M_ZoneLandscape'
mat=u.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset('M_ZoneLandscape','/Game/Player',u.Material,u.MaterialFactoryNew())
mel=u.MaterialEditingLibrary
mel.delete_all_material_expressions(mat)
mat.set_editor_property('two_sided',True)
mat.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
node=mel.create_material_expression(mat,u.MaterialExpressionTextureSampleParameter2D,-440,0)
node.set_editor_property('parameter_name','Diffuse')
node.set_editor_property('texture',u.load_asset('/Engine/EngineResources/DefaultTexture'))
assert mel.connect_material_property(node,'RGB',u.MaterialProperty.MP_BASE_COLOR)
opaque=mel.create_material_expression(mat,u.MaterialExpressionScalarParameter,-440,280)
opaque.set_editor_property('parameter_name','Opaque')
alpha=mel.create_material_expression(mat,u.MaterialExpressionMax,-140,220)
assert mel.connect_material_expressions(node,'A',alpha,'A')
assert mel.connect_material_expressions(opaque,'',alpha,'B')
assert mel.connect_material_property(alpha,'',u.MaterialProperty.MP_OPACITY_MASK)
assert u.EditorAssetLibrary.save_loaded_asset(mat,False)
