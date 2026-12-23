"""Prepare self-contained export folders for Unreal without modifying source files."""
import base64, hashlib, io, json, re, struct, sys, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/".pipeline"))
from PIL import Image

FORMATS={".png":"PNG",".tga":"TGA",".jpg":"JPEG",".jpeg":"JPEG",".bmp":"BMP"}
MODELS={".fbx",".glb",".obj"}
from texture_ai import upscale, data_images, VERSION

def align(data,pad=b"\0"):
    return data+pad*((-len(data))%4)

def glb(data,meta):
    magic,v,n,jslen,kind=struct.unpack_from("<4sIII4s",data)
    if (magic,v,n,kind)!=(b"glTF",2,len(data),b"JSON"):
        raise ValueError("Expected GLB 2.0")
    doc=json.loads(data[20:20+jslen])
    pos=20+jslen
    count,kind=struct.unpack_from("<I4s",data,pos)
    if kind!=b"BIN\0" or pos+8+count!=n or len(doc["buffers"])!=1 or "uri" in doc["buffers"][0]:
        raise ValueError("Export a self-contained GLB")
    buf=bytearray(data[pos+8:])
    views=doc.setdefault("bufferViews",[])
    technical=data_images(doc)
    for i,img in enumerate(doc.get("images",[])):
        if "bufferView" in img:
            view=views[img["bufferView"]]
            start=view.get("byteOffset",0)
            raw=buf[start:start+view["byteLength"]]
        elif img.get("uri","").startswith("data:image/"):
            raw=base64.b64decode(img.pop("uri").split(",",1)[1],validate=True)
        else:
            raise ValueError("GLB must embed its textures")
        content,size=upscale(raw,"PNG",img.get("name") or f"embedded_{i}",i in technical,meta)
        meta["textures"][f"embedded_{i}"]=size
        img.update(bufferView=len(views),mimeType="image/png")
        views.append(dict(buffer=0,byteOffset=len(buf),byteLength=len(content)))
        buf.extend(align(content))
    meta["clips"]=len(doc.get("animations",[]))
    meta["skins"]=bool(doc.get("skins"))
    doc["buffers"][0]["byteLength"]=len(buf)
    encoded=align(json.dumps(doc,separators=(",",":")).encode(),b" ")
    return (struct.pack("<4sIII4s",magic,v,28+len(encoded)+len(buf),len(encoded),b"JSON")
            +encoded+struct.pack("<I4s",len(buf),kind)+buf)

def files(src):
    return sorted(p for p in src.rglob("*") if p.is_file() and not p.name.startswith(".") and p.name.lower()!="thumbs.db")

def prepare_jobs(src):
    src=src.resolve()
    entries=[]
    clips=[]
    for p in files(src):
        if not p.resolve().is_relative_to(src):
            raise ValueError("File outside source folder")
        if p.relative_to(src).parts[0].lower()=="animations":
            if p.suffix.lower()==".fbx":
                clips.append(p)
            elif p.suffix.lower() not in (".txt",".md",".json"):
                raise ValueError("Animations accepts only animation FBX files")
        else:
            entries.append(p)
    config=src/"skeleton.json"
    if config.is_file():
        skeleton=json.loads(config.read_text(encoding="utf-8-sig"))["skeleton"]
        if not re.fullmatch(r"/Game/(?:\w+/)*\w+(?:\.\w+)?",skeleton):
            raise ValueError("Expected a /Game/... skeleton asset path")
        if any(p.suffix.lower() in MODELS for p in entries):
            raise ValueError("Use skeleton.json only for a separate motion folder with clips in Animations/")
        if not clips:
            raise ValueError("Add FBX clips under Animations/")
        parent=None
        base="/Game/Exports/Motions"
    else:
        parent=prepare(src,entries)
        yield parent
        skeleton=None
        base=parent["dest"]
    for p in clips:
        relative=p.relative_to(src).as_posix()
        digest=hashlib.sha256(json.dumps([base,skeleton,relative]).encode())
        with p.open("rb") as f:
            digest.update(hashlib.file_digest(f,"sha256").digest())
        slug=re.sub("[^a-zA-Z0-9_]","_",p.stem)[:36]
        key="Anim_"+slug+"_"+digest.hexdigest()[:12]
        target=ROOT/"Saved/Prepared"/key/(slug+".fbx")
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,target)
        yield dict(key=key,animation=str(target),source=relative,dest=base+"/Animations/"+key,
                   parent=parent["key"] if parent else None,skeleton=skeleton,textures={})

def prepare(src,entries=None):
    if entries is None:
        entries=files(src)
    models=[p for p in entries if p.suffix.lower() in MODELS]
    if len(models)!=1:
        raise ValueError("Use one model per folder and put separate FBX clips in Animations/")
    model=models[0]
    slug=re.sub("[^a-zA-Z0-9_]","_",src.name)[:36]
    h=hashlib.sha256(VERSION.encode())
    for p in entries:
        if not p.resolve().is_relative_to(src.resolve()):
            raise ValueError("File outside source folder")
        h.update(p.relative_to(src).as_posix().encode()+b"\0")
        with p.open("rb") as f: h.update(hashlib.file_digest(f,"sha256").digest())
    key=slug+"_"+h.hexdigest()[:12]
    stage=ROOT/"Saved/Prepared"/key
    stage.mkdir(exist_ok=True,parents=True)
    meta=dict(key=key,dest="/Game/Exports/"+key,model=str(stage/model.relative_to(src)),textures={},clips=0,skins=False)
    for p in entries:
        ext=p.suffix.lower()
        target=stage/p.relative_to(src)
        target.parent.mkdir(parents=True,exist_ok=True)
        if ext in FORMATS:
            data,size=upscale(p.read_bytes(),FORMATS[ext],p.relative_to(src).as_posix(),meta=meta)
            target.write_bytes(data)
            meta["textures"][p.relative_to(src).as_posix()]=size
        elif ext==".glb":
            target.write_bytes(glb(p.read_bytes(),meta))
        elif ext in (".mtl",".fbx",".obj"):
            shutil.copyfile(p,target)
        elif ext not in (".txt",".md",".json"):
            raise ValueError("Unsupported sidecar: "+p.name)
    if model.suffix.lower()==".fbx":
        raw=model.read_bytes()
        Path(meta["model"]).write_bytes(localize_fbx(raw,Path(meta["model"]),stage,meta))
        meta["skins"]=b"Deformer" in raw and b"Skin" in raw
        meta["clips"]=max(raw.count(b"\x0eAnimationStackL"),len(re.findall(rb"(?m)^\s*AnimationStack\s*:",raw)),int(b"AnimationCurveNode" in raw and b"AnimationStack" in raw))
    return meta

def localize_fbx(raw,model,stage,meta):
    # Keep binary offsets and property lengths fixed. Only rewrite complete FBX strings.
    import os
    lookup={}
    for name in meta["textures"]:
        key=Path(name).name.lower()
        if key in lookup:
            raise ValueError("FBX requires unique texture basenames")
        lookup[key]=os.path.relpath(stage/name,model.parent).replace("\\","/")
    pattern=rb'[^\x00-\x1f"<>|?*]{1,1024}\.(?:png|jpe?g|bmp|tga)'
    def remap(path):
        key=path.replace(b"\\",b"/").split(b"/")[-1].decode("utf8").lower()
        if key not in lookup:
            raise ValueError("Missing sidecar: "+key)
        return lookup[key].encode()
    if raw.startswith(b"Kaydara FBX Binary"):
        def fix(m):
            old=m[2]
            if len(old)!=int.from_bytes(m[1],"little"): return m[0]
            new=remap(old)
            if len(new)>len(old): return m[0]
            return b"S"+m[1]+new.ljust(len(old),b"\0")
        return re.sub(rb'(?-i:S)(.{4})('+pattern+rb')',fix,raw,flags=re.I|re.S)
    return re.sub(rb'"('+pattern+rb')"',lambda m:b'"'+remap(m[1])+b'"',raw,flags=re.I)


