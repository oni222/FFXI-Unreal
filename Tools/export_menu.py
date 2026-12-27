"""Decode the supplied DAT menu textures into Slate resources."""
import io,struct,sys,zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'.pipeline'))
from PIL import Image
out=root/'Plugins/RillLogin/Resources'
out.mkdir(exist_ok=True)
with zipfile.ZipFile(sys.argv[1]) as archive:
    for source,names in [('0/14','newtex corner'),('119/51','anc yubi buttonto gauge itemslot compass menu2fon font mn10font marker markred markgree markblue scancirc')]:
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
            image=Image.open(io.BytesIO(b'DDS '+header+d[85:]))
            if name=='font':
                # Proportional English glyphs are packed at different offsets on each row.
                # Decode into uniformly spaced cells for Slate, retaining the DAT outline.
                rows=[
                    (33,[15,24,34,45,55,65,75,83,96,106,115]),
                    (44,[4,14,25,34,45,54,65,74,84,95,105,115]),
                    (56,[5,13,21,27,34,43,51,61,71,81,92,101,112]),
                    (69,[4,15,24,36,45,53,63,74,84,96,106,118]),
                    (81,[4,16,26,36,46,56,67,81,92,103,117]),
                    (92,[5,15,24,35,45,53,62,72,82,93,103,112]),
                    (104,[5,12,20,30,38,46,61,70,81,91,102,111]),
                    (116,[3,11,21,31,43,54,64,74,84,95])]
                sheet=Image.new('RGBA',(256,256))
                for row,(start,centers) in enumerate(rows):
                    for j,x in enumerate(centers):
                        idx=start+j-32
                        half=3 if chr(idx+32) in ':;il!|.' else 5
                        tile=image.crop((x-half,row*13,x+half,row*13+13))
                        tile.putalpha(tile.getchannel('A').point(lambda a:min(255,a*2)))
                        sheet.paste(tile,(idx%12*10+5-half,idx//12*13))
                image=sheet
                # The full black edge helps world labels, but obscures strokes on dark menu panels.
                from PIL import ImageChops
                face=sheet.copy()
                strength=sheet.convert('L').point(lambda v:min(255,40+2*v))
                face.putalpha(ImageChops.multiply(sheet.getchannel('A'),strength))
                face.save(out/'menuface.png')
            image.save(out/(name+'.png'))

    for zone,source in [(100,'17/24'),(230,'18/59'),(231,'18/60')]:
        d=archive.read('ROM/'+source+'.DAT')[32:]
        assert d[25:33]==f'm_{zone}_00'.encode()
        w,h=struct.unpack_from('<ii',d,37)
        if d[73:77]==b'3TXD':
            header=struct.pack('<31I',124,0x81007,h,w,w*h,0,1,*([0]*11),32,4,int.from_bytes(b'DXT3','little'),0,0,0,0,0,4096,0,0,0,0)
            tile=Image.open(io.BytesIO(b'DDS '+header+d[85:]))
        else:
            tile=Image.frombytes('P',(w,h),d[1101:1101+w*h])
            tile.putpalette(b''.join(d[i:i+3][::-1] for i in range(77,1101,4)))
            tile=tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        tile.convert('RGB').save(out/f'Map{zone}.png')
