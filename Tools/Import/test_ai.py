from prepare import ROOT,upscale,data_images
from PIL import Image,ImageChops
import io,json
src=ROOT/"Saved/Drop2/Signal/Signal.png"
original=Image.open(src)
def decode(raw):
    return Image.open(io.BytesIO(raw))
def test():
    data=src.read_bytes()
    meta={}
    result=decode(upscale(data,"PNG","albedo.png",meta=meta)[0])
    assert meta["processing"]["albedo.png"]["method"]=="realesrgan-x4plus"
    alpha=original.getchannel("A").resize((128,64),Image.Resampling.BILINEAR)
    assert result.size==(128,64) and result.getchannel("A").tobytes()==alpha.tobytes()
    ref=original.convert("RGB").resize(result.size,Image.Resampling.LANCZOS)
    peak=max(x[1] for x in ImageChops.difference(result.convert("RGB"),ref).getextrema())
    assert 0<peak<=14
    for name in ["armor_N.png","armor_ORM.png","armor_mask.png"]:
        t=decode(upscale(data,"TGA",name,meta=meta)[0])
        assert meta["processing"][name]["method"]=="data"
        assert t.getchannel("A").tobytes()==alpha.tobytes()
    assert data_images(dict(textures=[dict(source=3)],materials=[dict(normalTexture=dict(index=0))]))=={3}
    print("PASS: alpha, AI detail, technical maps. Peak channel adjustment:",peak)
if __name__=="__main__": test()
