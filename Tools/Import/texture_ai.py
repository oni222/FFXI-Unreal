"""Local Real-ESRGAN 4x color enhancement with independent alpha and data maps."""
import hashlib, io, os, re, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageChops, ImageFilter

ROOT=Path(__file__).resolve().parents[2]
BIN=ROOT/".pipeline/vulkan/realesrgan-ncnn-vulkan.exe"
MODEL="realesrgan-x4plus"
STRENGTH=int(os.getenv("RILL_DETAIL","45"))
if not 0<=STRENGTH<=100:
    raise ValueError("RILL_DETAIL must be 0 to 100")
VERSION=f"rill-v3-{MODEL}-{STRENGTH}"
DATA=re.compile(r"(?:^|[._ -])(n|nor|nrm|normal(?:map)?|norm|orm|arm|rma|mra|metal(?:lic|ness)?|rough(?:ness)?|gloss|spec(?:ular)?|ao|occlusion|height|disp(?:lacement)?|bump|mask[s]?|opacity|alpha|s|r|m|h)(?:$|[._ -])",re.I)

def data_images(doc):
    refs=set()
    def walk(v):
        if isinstance(v,dict):
            for k,item in v.items():
                if k.endswith("Texture") and k not in ("baseColorTexture","emissiveTexture","diffuseTexture") and isinstance(item,dict) and "index" in item:
                    refs.add(doc["textures"][item["index"]].get("source"))
                walk(item)
        elif isinstance(v,list):
            for item in v: walk(item)
    walk(doc.get("materials",[]))
    return refs

def infer(rgb):
    if not BIN.is_file():
        raise FileNotFoundError("Run Import.ps1 to install Real-ESRGAN")
    with tempfile.TemporaryDirectory() as tmp:
        # Pad tiny inputs for the network's reflection borders.
        w,h=rgb.size
        if min(w,h)<32:
            padded=Image.new("RGB",(max(32,w),max(32,h)))
            padded.paste(rgb)
            if w<32: padded.paste(rgb.crop((w-1,0,w,h)).resize((32-w,h)),(w,0))
            if h<32: padded.paste(padded.crop((0,h-1,padded.width,h)).resize((padded.width,32-h)),(0,h))
            rgb=padded
        rgb.save(Path(tmp)/"src.png")
        proc=subprocess.run([str(BIN),"-i","src.png","-o","out.png","-m",str(BIN.parent/"models"),
            "-n",MODEL,"-s","4","-t","192","-j","1:1:1"],cwd=tmp,capture_output=True,timeout=1800,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        out=Path(tmp)/"out.png"
        if proc.returncode or not out.exists():
            raise RuntimeError("Real-ESRGAN failed: "+proc.stderr.decode(errors="replace")[-700:])
        with Image.open(out) as result:
            if result.size!=(rgb.width*4,rgb.height*4): raise ValueError("Invalid AI dimensions")
            if not result.getbbox() and rgb.getbbox(): raise ValueError("Blank GPU result")
            return result.crop((0,0,w*4,h*4)).convert("L")

def enhance(rgb,size):
    base=rgb.resize(size,Image.Resampling.LANCZOS)
    # Apply only the high-frequency part of the model's luminance residual.
    delta=ImageChops.subtract(infer(rgb),base.convert("L"),offset=128)
    detail=ImageChops.subtract(delta,delta.filter(ImageFilter.GaussianBlur(3)),offset=128)
    detail=detail.point([128+round(max(-32,min(32,i-128))*STRENGTH/100) for i in range(256)])
    return ImageChops.add(base,detail.convert("RGB"),offset=-128)

def upscale(data,fmt,name="",technical=False,meta=None):
    with Image.open(io.BytesIO(data)) as im:
        w,h=im.size
        size=(w*4,h*4)
        if max(w,h)>4096: raise ValueError("4x would exceed 16384 pixels")
        if im.mode not in ("RGB","RGBA","L","P","LA"):
            raise ValueError("Expected 8-bit color or grayscale texture")
        alpha="A" in im.mode or "transparency" in im.info
        if alpha and fmt in ("JPEG","BMP"): raise ValueError("Use PNG or TGA for alpha")
        technical=technical or bool(DATA.search(Path(name).stem)) or im.mode in ("L","LA")
        ai=not technical and STRENGTH>0
        tag=MODEL if ai else ("data" if technical else "lanczos")
        if meta is not None:
            meta.setdefault("processing",{})[name]=dict(method=tag,alpha=alpha,detail=STRENGTH if ai else 0)
        cache=ROOT/"Saved/TextureCache"
        cache.mkdir(parents=True,exist_ok=True)
        key=hashlib.sha256((VERSION+tag+fmt).encode()+data).hexdigest()
        dest=cache/key
        if dest.exists(): return dest.read_bytes(),list(size)
        rgb=im.convert("RGB")
        if ai:
            print(f"Real-ESRGAN: {name} {w}x{h} -> {size[0]}x{size[1]}",flush=True)
            result=enhance(rgb,size)
        else:
            result=rgb.resize(size,Image.Resampling.BILINEAR if technical else Image.Resampling.LANCZOS)
        if alpha:
            a=im.convert("RGBA").getchannel("A")
            result.putalpha(a.resize(size,Image.Resampling.BILINEAR))
        out=io.BytesIO()
        result.save(out,fmt,quality=98,subsampling=0)
        tmp=dest.with_suffix(".tmp")
        tmp.write_bytes(out.getvalue())
        tmp.replace(dest)
        return out.getvalue(),list(size)
