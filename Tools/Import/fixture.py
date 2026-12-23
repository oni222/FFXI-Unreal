from pathlib import Path
import sys
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/"Saved/bpytest"),str(root/".pipeline")]
import bpy
from PIL import Image
b=bpy
b.ops.wm.read_factory_settings(use_empty=True)
out=root/"Saved/Drop2/Signal"
out.mkdir(parents=True,exist_ok=True)
im=Image.new("RGBA",(32,16),(0,128,220,255))
for x in range(16):
    for y in range(16): im.putpixel((x,y),(225,90,55,0 if y<3 else 255))
tex=out/"Signal.png"
im.save(tex)
b.ops.mesh.primitive_cube_add()
cube=b.context.object
mat=b.data.materials.new("Enamel")
mat.use_nodes=True
node=mat.node_tree.nodes.new("ShaderNodeTexImage")
node.image=b.data.images.load(str(tex))
bs=mat.node_tree.nodes.get("Principled BSDF")
for a,c in [("Color","Base Color"),("Alpha","Alpha")]:
    mat.node_tree.links.new(node.outputs[a],bs.inputs[c])
cube.data.materials.append(mat)
b.ops.object.armature_add()
rig=b.context.object
cube.parent=rig
cube.modifiers.new("Skin","ARMATURE").object=rig
cube.vertex_groups.new(name="Bone").add(list(range(8)),1.0,"REPLACE")
bone=rig.pose.bones[0]
for frame,x in [(1,0),(13,1),(25,0)]:
    bone.location.x=x
    bone.keyframe_insert(data_path="location",frame=frame)
b.context.scene.frame_end=25
b.ops.export_scene.fbx(filepath=str(out/"Flag.fbx"),path_mode="RELATIVE",add_leaf_bones=False,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False)
out2=out.parent/"Beacon"
out2.mkdir(exist_ok=True)
b.ops.export_scene.gltf(filepath=str(out2/"Beacon.glb"),export_format="GLB")
