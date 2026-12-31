import json,struct,sys,hashlib,re,os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'.pipeline'))
from PIL import Image
desc={}
source_root=root/'Saved/NPC230'
if os.getenv('RILL_RESIDENT_ZONE'):
    source_root=source_root/f"Zone{int(os.environ['RILL_RESIDENT_ZONE'])}"
for d in sorted(source_root.glob('N*')):
    if not (d/'textures.json').exists():continue
    data=next(d.glob('skeleton.dat'),d/'fixed.dat').read_bytes()
    i=0;clips=[]
    while i<len(data):
        val=struct.unpack_from('<I',data,i+4)[0]
        size=((val>>7)&524287)*16
        if not size: break
        if val&127==43:clips.append([data[i:i+4].decode(),*struct.unpack_from('<Hf',data,i+20)])
        i+=size
    def norm(n):return re.sub('[^a-z0-9]','',n.lower())
    tx=json.loads((d/'textures.json').read_text())
    mats={}
    for png in d.glob('*.png'):
        if png.stem.strip() not in tx:continue
        im=Image.open(png).convert('RGBA')
        alpha=im.getchannel('A').histogram()
        mats[norm(png.stem)]=[tx[png.stem.strip()],0<alpha[0]<im.width*im.height*.95]
    desc[d.name]=[clips,mats]
    for f in (root/'Content/Residents'/d.name).glob('*.uasset'):
        if not f.stem.startswith(('N','Skin')) and not any(norm(f.stem).startswith(m) for m in mats):print(d.name,f.stem,list(mats))
(source_root/'build.json').write_text(json.dumps(desc))
print(len(desc))
