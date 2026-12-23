import unreal as u
import json, os
from pathlib import Path
root = Path(__file__).resolve().parents[2]
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
def ingest(path,dest):
    task=u.AssetImportTask()
    for k,v in dict(filename=str(path),destination_path=dest,automated=True,save=True,replace_existing=False).items():
        task.set_editor_property(k,v)
    tools.import_asset_tasks([task])
    print("IMPORT",path,task.get_editor_property("imported_object_paths"))
    rows=[]
    for path in lib.list_assets(dest,recursive=True):
        obj=lib.load_asset(path)
        kind=obj.get_class().get_name()
        row={"asset":path,"class":kind}
        if isinstance(obj,u.Texture2D):
            row["size"]=[obj.blueprint_get_size_x(),obj.blueprint_get_size_y()]
        if isinstance(obj,u.AnimSequence):
            row["seconds"]=obj.get_play_length()
            row["skeleton"]=obj.get_editor_property("skeleton").get_path_name()
        if isinstance(obj,(u.StaticMesh,u.SkeletalMesh)):
            if isinstance(obj,u.SkeletalMesh):
                row["rig"]=obj.get_editor_property("skeleton").get_path_name()
            row["materials"]=[m.material_interface.get_path_name() if m.material_interface else None for m in obj.get_editor_property("materials" if isinstance(obj,u.SkeletalMesh) else "static_materials")]
        if isinstance(obj,u.MaterialInstance):
            row["textures"]=[p.parameter_value.get_path_name() for p in obj.get_editor_property("texture_parameter_values") if p.parameter_value]
        elif isinstance(obj,u.Material):
            row["textures"]=[t.get_path_name() for t in u.MaterialEditingLibrary.get_used_textures(obj)]
        print("CHECK",row)
        rows.append(row)
    return rows

def audit(job,rows):
    meshes=[r for r in rows if "materials" in r]
    rigs={r["rig"] for r in meshes if "rig" in r}
    clips=[r for r in rows if "seconds" in r]
    issues=[]
    if not meshes: issues.append("No mesh")
    if job["skins"] and not rigs: issues.append("No skeletal mesh")
    if len(clips)<job["clips"]: issues.append("Animation missing")
    if any(c["seconds"]<=0 or c["skeleton"] not in rigs for c in clips):
        issues.append("Invalid clip duration or skeleton")
    mats={m for mesh in meshes for m in mesh["materials"]}
    textures={t for row in rows if row["asset"] in mats for t in row.get("textures",[])}
    expected=sorted(job["textures"].values())
    actual=sorted(r["size"] for r in rows if r["asset"] in textures and "size" in r)
    if expected!=actual:
        issues.append(f"Material-bound texture sizes {actual}, expected {expected}")
    if expected and (not mats or any(not m or m.startswith("/Engine/") for m in mats)):
        issues.append("Missing or default material")
    return issues

def import_motion(job,work):
    target=job["skeleton"]
    if job["parent"]:
        report=json.loads((work/(job["parent"]+".json")).read_text())
        if report["issues"]:
            raise ValueError("Parent import needs review")
        rigs={r["rig"] for r in report["assets"] if r.get("rig")}
        if len(rigs)!=1:
            raise ValueError("Expected exactly one skeleton on the parent mesh. Use a separate skeleton.json folder.")
        target=rigs.pop()
    rig=lib.load_asset(target)
    if not isinstance(rig,u.Skeleton):
        raise ValueError(f"No Skeleton asset at {target}")
    job["skeleton"]=rig.get_path_name()
    options=u.FbxImportUI()
    for k,v in dict(automated_import_should_detect_type=False,import_mesh=False,
                    import_materials=False,import_textures=False,import_animations=True,
                    skeleton=rig,mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION).items():
        options.set_editor_property(k,v)
    task=u.AssetImportTask()
    for k,v in dict(filename=job["animation"],destination_path=job["dest"],
                    automated=True,save=False,replace_existing=False,
                    options=options,factory=u.FbxFactory()).items():
        task.set_editor_property(k,v)
    tools.import_asset_tasks([task])
    objects=task.get_objects()
    if not objects:
        raise ValueError("No animation imported. Check the FBX root bone and animation keys in Unreal.log.")
    rows=[]
    for clip in objects:
        if not isinstance(clip,u.AnimSequence) or clip.get_editor_property("skeleton")!=rig:
            raise ValueError("Unexpected asset or skeleton mismatch")
        if clip.get_play_length()<=0 or not clip.get_path_name().startswith(job["dest"]+"/"):
            raise ValueError("Invalid animation duration or destination")
        rows.append(dict(asset=clip.get_path_name(),seconds=clip.get_play_length(),
                         skeleton=rig.get_path_name(),**{"class":"AnimSequence"}))
    for clip in objects:
        if not lib.save_loaded_asset(clip,False):
            raise IOError("Could not save "+clip.get_path_name())
    return rows

import traceback
work=Path(os.environ["RILL_IMPORT_WORK"])
for job in json.loads((work/"jobs.json").read_text()):
    try:
        if "animation" in job:
            job.update(assets=import_motion(job,work),issues=[])
        else:
            rows=ingest(job["model"],job["dest"])
            job.update(assets=rows,issues=audit(job,rows))
    except Exception:
        job["issues"]=[traceback.format_exc()]
    (work/(job["key"]+".json")).write_text(json.dumps(job,indent=2))
