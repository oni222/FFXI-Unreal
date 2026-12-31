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
# These textures already contain painted lighting. Retain directional light
# and contact shadows without turning the shaded surfaces into blue mirrors.
mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
mp=u.MaterialProperty
for output,strength,y in [(mp.MP_BASE_COLOR,.55,-260),(mp.MP_EMISSIVE_COLOR,.32,-100)]:
    tint=mel.create_material_expression(mat,u.MaterialExpressionMultiply,-200,y)
    tint.set_editor_property('const_b',strength)
    assert mel.connect_material_expressions(node,'RGB',tint,'A')
    assert mel.connect_material_property(tint,'',output)
for output,value,y in [(mp.MP_SPECULAR,0.,60),(mp.MP_ROUGHNESS,1.,180)]:
    scalar=mel.create_material_expression(mat,u.MaterialExpressionConstant,-200,y)
    scalar.set_editor_property('r',value)
    assert mel.connect_material_property(scalar,'',output)
opaque=mel.create_material_expression(mat,u.MaterialExpressionScalarParameter,-440,280)
opaque.set_editor_property('parameter_name','Opaque')
alpha=mel.create_material_expression(mat,u.MaterialExpressionMax,-140,220)
assert mel.connect_material_expressions(node,'A',alpha,'A')
assert mel.connect_material_expressions(opaque,'',alpha,'B')
assert mel.connect_material_property(alpha,'',u.MaterialProperty.MP_OPACITY_MASK)
assert u.EditorAssetLibrary.save_loaded_asset(mat,False)
