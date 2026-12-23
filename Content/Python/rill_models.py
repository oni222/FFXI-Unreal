import json
from pathlib import Path
import unreal as u


def model(key):
    file = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_config_dir()))/"Models.json"
    if not file.exists():
        return None
    try:
        models = json.loads(file.read_text(encoding="utf-8-sig"))
        entry = models.get(str(key), models.get("default"))
        if not entry:
            return None
        path = entry["asset"]
        scale = float(entry.get("scale",1))
        lift = float(entry.get("lift_cm",0))
        yaw = float(entry.get("yaw_degrees",0))
        if not (path.startswith("/Game/") and 0 < scale <= 1000 and abs(lift)<100000 and abs(yaw)<=360):
            raise ValueError("invalid asset settings")
        mesh = u.load_asset(path)
        if isinstance(mesh,(u.StaticMesh,u.SkeletalMesh)):
            return mesh,scale,lift,yaw
        raise ValueError("expected a static or skeletal mesh")
    except (ValueError,TypeError,AttributeError,KeyError,OSError) as e:
        u.log_warning(f"Model {key}: {e}")
        return None


def spawn(actors,key,pos,anchor):
    spec = model(key)
    mesh,scale,lift,yaw = spec or (u.load_asset("/Engine/BasicShapes/Cone"),1,85,0)
    skinned = isinstance(mesh,u.SkeletalMesh)
    body = actors.spawn_actor_from_class(u.SkeletalMeshActor if skinned else u.StaticMeshActor,pos,u.Rotator(),transient=True)
    if skinned:
        component = body.get_component_by_class(u.SkeletalMeshComponent)
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_skeletal_mesh_asset(mesh)
    else:
        component = body.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_static_mesh(mesh)
    if not spec:
        component.set_material(0,u.load_asset("/Game/Drift/Ice" if key==anchor else "/Game/Drift/Gold"))
    body.set_actor_scale3d(u.Vector(scale,scale,scale) if spec else u.Vector(.85,.85,1.7))
    return body,lift,yaw
