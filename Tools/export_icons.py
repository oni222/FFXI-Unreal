"""Convert the English 32x32 paletted DAT item records into 32-column UI atlases."""
from pathlib import Path
import sys,zipfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'.pipeline'))
from PIL import Image
out=root/'Plugins/RillLogin/Resources'
table=bytes((i>>5)|(i<<3&255) for i in range(256))
with zipfile.ZipFile(sys.argv[1]) as z:
    for j in range(106,110):
        data=z.read(f'ROM/118/{j}.dat').translate(table)
        start=int.from_bytes(data[:2],'little')
        atlas=Image.new('RGBA',(1024,len(data)//3072))
        count=0
        for ix in range(len(data)//3072):
            rec=data[ix*3072:(ix+1)*3072]
            if int.from_bytes(rec[:2],'little')!=ix+start or rec[0x284]!=145:continue
            pal=rec[701:1725]
            rgba=[bytes((r,g,b,min(255,2*a))) for b,g,r,a in zip(*[iter(pal)]*4)]
            pixels=b''.join(rgba[v] for v in rec[1725:2749])
            tile=Image.frombytes('RGBA',(32,32),pixels,'raw','RGBA',0,-1)
            atlas.paste(tile,(ix%32*32,ix//32*32))
            count+=1
            if ix+start in (16534,12631):tile.save(root/f'Saved/UIRaw/{ix+start}.png')
        print(start,count)
        atlas.save(out/f'Icons{start}.png')
