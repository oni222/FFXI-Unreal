import unreal as u
from pathlib import Path
import observer
u.get_editor_subsystem(u.LevelEditorSubsystem).load_level("/Engine/Maps/Entry")
Path(__file__).resolve().parents[1].joinpath("Saved/test.tsv").touch()
o=observer.Observer(str(Path(__file__).resolve().parents[1]/"Saved/test.tsv"))
o.tick(1)
assert 41 in o.markers
assert o.markers[41][0].get_actor_location()==u.Vector(200,300,185)
o.path+=".missing"
o.tick(1)
assert not o.markers
import rill_models
from unittest.mock import patch
with patch.object(Path,"read_text",return_value='{"41":{"asset":"/Engine/BasicShapes/Cube","scale":2}}'.replace("/Engine/BasicShapes/Cube","/Game/Example")), patch.object(rill_models.u,"load_asset",return_value=u.load_asset("/Engine/BasicShapes/Cube")):
    body,lift,yaw=rill_models.spawn(o.actors,41,u.Vector(),41)
    assert body.get_actor_scale3d()==u.Vector(2,2,2)
    assert lift==0
    o.actors.destroy_actor(body)
assert hasattr(u.SkeletalMeshComponent,"set_skeletal_mesh_asset")
print("RILL OBSERVER PASSED")

