import unreal as u
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
lib=u.EditorAssetLibrary
U=u.BlueprintEditorLibrary
path="/Game/Player/ABP_Hume"
if lib.does_asset_exist(path):ab=lib.load_asset(path)
else:
    fac=u.AnimBlueprintFactory()
    fac.set_editor_property("target_skeleton",u.load_asset("/Game/HumePolished/HumeSmooth").get_editor_property("skeleton"))
    ab=u.AssetToolsHelpers.get_asset_tools().create_asset("ABP_Hume","/Game/Player",u.AnimBlueprint,fac)
    lib.save_loaded_asset(ab,False)
def anim(n,*args):return u.get_default_object(u.AnimBlueprintDslToolset).call_method(n,args)
def bp(n,*args):return u.get_default_object(u.BlueprintDslToolset).call_method(n,args)

for var in ("IsStriding","IsSprinting","IsAirborne"):
    if var not in [str(x) for x in U.list_member_variable_names(ab)]:
        assert U.add_member_variable(ab,var,U.pin_type_from_text("Boolean"))
U.compile_blueprint(ab)
def write(fn,text,scope):
    try:
        fn("Write",path,text,scope)
    except Exception as e:
        print("TEST",str(e).replace("\n"," ")[:1200])
        raise
    U.compile_blueprint(ab)
write(bp,(root/"Tools/LocomotionUpdate.dsl").read_text(),"EventGraph")
write(anim,(root/"Tools/Locomotion.dsl").read_text(),"")
print("TEST",anim("Read",path,"",False))
assert lib.save_loaded_asset(ab,False)
