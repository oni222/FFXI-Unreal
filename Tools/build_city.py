import unreal as u
import os,json
from pathlib import Path
region=os.getenv('RILL_REGION','Sandy')
work=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Saved'/region
parts=json.loads((work/'parts.json').read_text()) if region!='Sandy' else ['']*44
V,R=u.Vector,u.Rotator
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
lib=u.EditorAssetLibrary
prefix='Zone'+dict(Sandy='230',Northern='231',West='100')[region]+'_'
level='/Game/'+region+'/'+dict(Sandy='SouthernSanDoria',Northern='NorthernSanDoria',West='WestRonfaure')[region]
west_ground=region=='West' and os.getenv('RILL_WEST_GROUND_ONLY')=='1'
materials_only=west_ground or os.getenv('RILL_TREES_ONLY')=='1'
if materials_only:
    assert levels.load_level(level)
elif lib.does_asset_exist(level):
    assert levels.load_level(level)
    for a in actors.get_all_level_actors():
        if a.get_actor_label().startswith(('Zone230_',prefix)): actors.destroy_actor(a)
else: assert levels.new_level(level)
def spawn(cls,name,pos=(0,0,0),rot=R()):
    a=actors.spawn_actor_from_class(cls,V(*pos),rot)
    a.set_actor_label(prefix+name)
    return a
if not materials_only:
    pawn=spawn(lib.load_blueprint_class('/Game/Player/BP_Hume'),'Hume',dict(Sandy=(0,4200,305),Northern=(1,-3247,345),West=(-12588,27410,6575))[region],R(yaw=-90 if region=='Sandy' else 90))
    pawn.set_editor_property('auto_possess_player',u.AutoReceiveInput.PLAYER0)
    for i,(yaw,pitch,power) in enumerate([(32,-42,5.5),(-90,-26,3.8),(-80,-50,1.7)]):
        sun=spawn(u.DirectionalLight,str(i),(0,0,600),R(yaw=yaw,pitch=pitch))
        light=sun.get_component_by_class(u.DirectionalLightComponent)
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_editor_property('forward_shading_priority',int(power))
        light.set_intensity(power)
        if not i: light.set_editor_property('atmosphere_sun_light',True)
    spawn(u.SkyAtmosphere,'Sky')
    sky=spawn(u.SkyLight,'Ambient',(0,0,800))
    ambient=sky.get_component_by_class(u.SkyLightComponent)
    ambient.set_mobility(u.ComponentMobility.MOVABLE)
    ambient.set_editor_property('real_time_capture',True)
    ambient.set_intensity(1.3)
mel=u.MaterialEditingLibrary
surfaces={}
for part in range(len(parts)):
    if west_ground:
        if parts[part].split()[-1]!='ron_wf': continue
        if surfaces: break
    elif materials_only and region!='Sandy' and parts[part].split()[-1] not in ('sh_w01c','ron_w01c'): continue
    city=None if materials_only else spawn(u.StaticMeshActor,'City'+str(part))
    mesh=u.load_asset('/Game/'+region+'/District/StaticMeshes/Part_'+str(part))
    if city: city.static_mesh_component.set_static_mesh(mesh)
    if city: city.set_actor_scale3d(V(1,-1,1))
    slot=mesh.static_materials[0]
    i=0
    key=slot.material_interface.get_name()[2:]
    if materials_only and region=='Sandy' and key not in ('ron_w01c','san_w01c'): continue
    if key in surfaces:
        if city: city.static_mesh_component.set_material(0,surfaces[key])
        continue
    asset='/Game/'+region+'/Surface_'+key
    mat=lib.load_asset(asset) if lib.does_asset_exist(asset) else u.AssetToolsHelpers.get_asset_tools().create_asset('Surface_'+key,'/Game/'+region,u.Material,u.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property('two_sided',True)
    tex=mel.create_material_expression(mat,u.MaterialExpressionTextureSample,-450,0)
    tex.set_editor_property('texture',u.load_asset('/Game/'+region+'/District/Textures/T_'+key))
    mp=u.MaterialProperty
    # Field textures contain baked lighting. Avoid clipping the grass under the three scene lights.
    if region=='West':
        mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    else:
        mel.connect_material_property(tex,'RGB',mp.MP_BASE_COLOR)
    mul=mel.create_material_expression(mat,u.MaterialExpressionMultiply,-220,200)
    mul.set_editor_property('const_b',.32 if region=='West' else .32)
    mel.connect_material_expressions(tex,'RGB',mul,'A')
    mel.connect_material_property(mul,'',mp.MP_EMISSIVE_COLOR)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    surface=parts[part].split()[-1] if parts[part] else key
    # ron_wf contains solid ground, including rocks with zero alpha.
    # Treating those texels as cutouts exposes the sky below West Ronfaure.
    if surface in ('sek_r01c','ron_w01c','ron_w03c','ron_k01c','tak_w01c','ron_mark','san_hata','hata1','sh_w01c','guard_fl','uwa06a','san_mrk0','san_mrk1') or key in ('hata','mark_01','ron_w01c','san_w01c'):
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
        assert mel.connect_material_property(tex,'A',mp.MP_OPACITY_MASK)
        if surface in ('ron_w01c','ron_w03c','ron_k01c','tak_w01c','sh_w01c') or key in ('ron_w01c','san_w01c'):
            # Noesis stored branch UVs in image coordinates. Undo the OBJ V inversion.
            uv=mel.create_material_expression(mat,u.MaterialExpressionTextureCoordinate,-1050,0)
            uv.set_editor_property('v_tiling',-1.)
            shift=mel.create_material_expression(mat,u.MaterialExpressionConstant2Vector,-1050,140)
            shift.set_editor_property('g',1.)
            add=mel.create_material_expression(mat,u.MaterialExpressionAdd,-760,0)
            assert mel.connect_material_expressions(uv,'',add,'A')
            assert mel.connect_material_expressions(shift,'',add,'B')
            assert mel.connect_material_expressions(add,'',tex,'UVs')
    assert lib.save_loaded_asset(mat,False),asset
    if west_ground: u.log('West ground material '+asset+' '+str(mat.get_editor_property('blend_mode')))
    surfaces[key]=mat
    if city: city.static_mesh_component.set_material(i,mat)
if west_ground: assert 'ZoneTex0' in surfaces
if not materials_only:
    for i in range(32):
        for prefix,typ in [('Body',u.SkeletalMeshActor),('Name',u.TextRenderActor)]:
            a=spawn(typ,prefix+str(i),(0,0,-5000))
            a.set_editor_property('tags',[prefix+str(i)])
            a.set_actor_enable_collision(False)
            c=a.get_component_by_class(u.SkeletalMeshComponent if prefix=="Body" else u.TextRenderComponent)
            c.set_mobility(u.ComponentMobility.MOVABLE)
            if prefix=='Body':
                c.set_skeletal_mesh_asset(u.load_asset('/Game/HumePolished/HumeSmooth'))
                c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
                data=c.get_editor_property('animation_data')
                data.set_editor_property('anim_to_play',u.load_asset('/Game/HumePolished/Actions/A_Idle_idl0'))
                data.set_editor_property('saved_looping',True)
                data.set_editor_property('saved_playing',True)
                c.set_editor_property('animation_data',data)
                a.set_actor_scale3d(V(100,100,100))
            else:
                c.set_world_size(22)

    assert levels.save_current_level()
