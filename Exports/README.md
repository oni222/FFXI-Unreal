# Export importer for Unreal Engine 5.9

From PowerShell in the project folder, run `.\Watch-Exports.cmd` directly. The console should say **Watching**. To stop, press Ctrl+C. The watcher skips game installation folders when ROM and SYS are present. Put each exported model in its own new folder directly under Exports.

1. Close the Rill editor while the importer writes assets. Start **Watch-Exports.cmd** in the project root. Leave the console open. Use Ctrl+C between jobs to stop. **Import-Once.cmd** processes the existing folders once.
2. Copy a complete folder into **Exports** per model. For large exports, prepare the folder elsewhere and move it in when finished. The watcher checks for five seconds of stable size and timestamps. A folder starting with a dot is ignored until renamed.
3. Look for **IMPORTED** in the console. Open Rill.uproject and browse Content → Exports → your folder plus a version hash. Double-click the AnimSequence to preview motion. The imported packages are available to the project. They do not replace the offline demo actors automatically.

Example layout

    Exports/
      Scout/
        Scout.fbx
        Scout_D.png
        Scout_N.tga
      Lantern/
        Lantern.glb

Use FBX with external 8-bit PNG or TGA textures, UVs, materials, bones, skin weights and optional embedded takes. Use relative image paths and unique image basenames. A self-contained GLB 2.0 with embedded PNG/JPEG is also supported. OBJ with relative MTL references is for static meshes only. JPEG and RGB BMP sidecars are accepted. Convert DDS to PNG when exporting. Embedded FBX media, custom shaders, multiple models per folder and automatic retargeting are unsupported. Include only referenced textures. Noesis and DAT files are not needed by the importer.

## Separate animations

Place each animation-only FBX under the model's Animations folder. Each FBX should contain one baked take with the same root bone, names, rest pose and hierarchy as the mesh.

    Exports/
      Scout/
        Scout.fbx
        Scout_D.png
        Animations/
          Walk.fbx
          Combat/
            Strike.fbx

The watcher imports the mesh first or reuses its verified report. It selects the single Skeleton referenced by that model's skeletal meshes. Adding or changing a clip leaves the parent version unchanged. New clips go under Content/Exports/<model version>/Animations. Unchanged clips are skipped. Archive old versions manually if desired.

For clips that arrive without their model, create a separate folder such as Exports/ScoutMotions. Put the clips under ScoutMotions/Animations and create ScoutMotions/skeleton.json with the following structure, substituting the real Skeleton asset path from the rig field in the model's Saved/ImportReports JSON.

    {"skeleton": "/Game/Exports/Scout_0123456789ab/Scout_Skeleton"}

This mode writes to Content/Exports/Motions/Animations. A Skeleton asset is required here. Do not use a SkeletalMesh path. The watcher checks clip duration and the imported skeleton link before saving. It does not retarget or infer compatibility across different rigs. Review the animation preview and Unreal.log for missing tracks or pose differences. A REVIEW for one clip does not prevent independent valid clips from being saved.

## Processing and verification

The importer runs [Real-ESRGAN x4plus](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.2.5.0) locally on Vulkan. The default uses 45% of a limited high-frequency brightness correction on a Lanczos base. This reduces color shifts and caps the adjustment at 14 levels per RGB channel before encoding. AI can still change small patterns. PNG and TGA alpha is resized separately with bilinear interpolation. The source image stays intact.

Use `./Import.ps1 -Detail 25` for a subtler result or `./Import.ps1 -Detail 0` to disable AI. Add `-Watch` for ongoing imports. Changing strength creates a new version. The importer caches textures in Saved/TextureCache and logs processing by name in each report. GPU errors stop the affected export. The first run downloads a checksum-pinned Windows model bundle if missing.

Data maps bypass AI. Use suffixes like _N, _normal, _roughness, _metallic, _ORM, _AO, _mask, _height, _opacity and _specular for sidecars. GLB normal, occlusion and metallic-roughness slots are detected automatically. Grayscale inputs are treated as data. Inspect the report for ambiguous names. Maximum source dimension is 4096. The pipeline keeps the originals, stages copies under Saved/Prepared and uses Unreal Interchange to build assets. FBX paths are localized on the copy. GLB image views are replaced while retaining the mesh and animation buffers. Keep staged files for Unreal reimport.

Saved/ImportReports contains a JSON inventory per version and Unreal.log for the latest run. Check REVIEW or ERROR before using a batch. The audit checks for a mesh, expected skeletal content, animation count where detectable, positive durations, skeleton links, material references and the set of bound texture dimensions. It cannot prove visual fidelity, correct shader semantics, root motion or frame-by-frame equivalence. Check transparency, normals and loop timing in the editor. A failed import can leave partial packages. Fix the export and drop the corrected folder to create a new version. Existing packages are never intentionally overwritten. Keep reports to allow duplicate detection.

The first run uses the project's local .pipeline dependency folder. If missing, Import.ps1 installs Pillow there with Unreal's Python. Only use trusted exports. For the observer, copy the imported mesh path into Config/Models.json as explained in README.md. The observer still uses a reference pose until animation playback is configured.

Two original test cubes are in Content/Exports under Signal and Beacon. The fixture generator at Tools/Import/fixture.py uses the separate test-only bpy package. The normal importer needs no Blender installation.
