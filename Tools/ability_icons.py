"""Build a private 8x8 action atlas from local English DATs and the supplied reference."""
from pathlib import Path
import argparse, hashlib, json, os, re, struct, sys, zipfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'.pipeline'))
from PIL import Image

ROWS=('Berserk','Defender','Provoke','Overdrive','Activate','Repair',
      'Deus Ex Automata','Maintenance','Warcry','Role Reversal')
STRIP='9b77c2d81f0f6f80880fe0dfe6f0447fdda5c807930c8085aa7e02bad80aadf2'


def reference_tiles(path):
    # Positions apply only to this exact 2560x1440 reference. Avoid treating
    # a different screenshot's background or text as icons.
    with Image.open(path) as image:
        strip=image.crop((43,977,64,1190)).convert('RGB')
    if hashlib.sha256(strip.tobytes()).hexdigest()!=STRIP:
        raise ValueError('Expected the supplied 2560x1440 job abilities screenshot')
    for i,name in enumerate(ROWS):
        top=round(i*64/3)
        yield name,strip.crop((0,top,21,top+21)).resize((32,32),Image.Resampling.BILINEAR).convert('RGBA')


def names(data):
    rotations=[bytes((v>>n|v<<(8-n))&255 for v in range(256)) for n in range(8)]
    for i in range(1,len(data)//1024):
        row=data[1024*i:1024*i+42]
        for table in rotations:
            record=row.translate(table)
            if int.from_bytes(record[:2],'little')!=i: continue
            name=record[10:42].split(b'\0',1)[0]
            if name.isascii(): yield name.decode('ascii')
            break


def status_tile(data,index):
    # Each status record has a 640-byte description and a BGRA image block.
    row=data[6144*index:6144*(index+1)]
    if len(row)!=6144 or row[644]!=145 or row[645:653]!=b'sts_icon': return
    if struct.unpack_from('<iiHH',row,665)!=(32,32,1,32): return
    tile=Image.frombytes('RGBA',(32,32),row[701:4797],'raw','BGRA',0,-1)
    alpha=tile.getchannel('A')
    if not alpha.getbbox(): return
    if alpha.getextrema()[1]<=144:
        tile.putalpha(alpha.point(lambda v:min(v*2,255)))
    return tile


def build(archive,effects,reference=None):
    keys={k.replace('_',' ').casefold():int(v)
          for k,v in re.findall(r'^\s*(\w+)\s*=\s*(\d+)',effects.read_text(),re.MULTILINE)}
    with zipfile.ZipFile(archive) as z:
        actions=z.read('ROM/119/55.DAT')
        statuses=z.read('ROM/119/57.DAT')
    atlas=Image.new('RGBA',(256,256))
    coords={}
    cells={}
    def insert(name,tile):
        if tile is None or name in coords: return
        pixels=tile.tobytes()
        if pixels not in cells:
            i=len(cells)
            if i>=64: return
            point=(i%8*32,i//8*32)
            atlas.paste(tile,point)
            cells[pixels]=point
        coords[name]=cells[pixels]
    if reference:
        for name,tile in reference_tiles(reference): insert(name,tile)
    # The action and status tables have distinct IDs. Only use an exact
    # English name match for the status-image fallback.
    for name in names(actions):
        index=keys.get(name.casefold())
        if index is not None: insert(name,status_tile(statuses,index))
    if 'Mighty Strikes' not in coords: raise ValueError('English status table did not match')
    out=root/'Saved'
    out.mkdir(exist_ok=True)
    atlas.save(out/'ActionIcons.png')
    (out/'ActionIcons.json').write_text(json.dumps(coords,indent=2)+'\n',encoding='utf8')
    print(len(coords),'named actions,',len(cells),'distinct tiles,',len(ROWS) if reference else 0,'from reference')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('--reference',type=Path,help='Supplied abilities screenshot, optional')
    parser.add_argument('--effects',type=Path,default=Path(os.getenv('LOCALAPPDATA','.'))/'RillASB/server/scripts/enum/effect.lua')
    args=parser.parse_args()
    build(args.archive,args.effects,args.reference)
