"""Decode the supplied DAT menu textures into Slate resources."""
import io,struct,sys,zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'.pipeline'))
from PIL import Image
out=root/'Plugins/RillLogin/Resources'
out.mkdir(exist_ok=True)
with zipfile.ZipFile(sys.argv[1]) as archive:
    for source,names in [('0/14','newtex corner'),('119/51','anc yubi buttonto gauge itemslot')]:
        data=archive.read('ROM/'+source+'.DAT')
        pos=0
        while pos<len(data):
            flags=struct.unpack_from('<I',data,pos+4)[0]
            size=((flags>>7)&524287)*16
            if not size: raise ValueError(pos)
            d=data[pos:pos+size]
            pos+=size
            if flags&127!=32: continue
            name=d[25:33].decode().strip()
            if name not in names.split(): continue
            w,h=struct.unpack_from('<ii',d,37)
            fmt=d[73:77][::-1]
            if fmt not in (b'DXT1',b'DXT3',b'DXT5'):raise ValueError(name,fmt)
            header=struct.pack('<31I',124,0x81007,h,w,len(d)-85,0,1,*([0]*11),32,4,int.from_bytes(fmt,'little'),0,0,0,0,0,4096,0,0,0,0)
            Image.open(io.BytesIO(b'DDS '+header+d[85:])).save(out/(name+'.png'))
