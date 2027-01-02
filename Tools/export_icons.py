"""Convert the English 32x32 paletted DAT item records into 32-column UI atlases."""
import argparse
import io
import struct
from pathlib import Path
import sys
from zipfile import ZipFile
from export_item_help import ROTATE, ROW_SIZE, TABLES

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'.pipeline'))
from PIL import Image

BUILT_IN = (0, 4096, 10240, 16384)


def atlas_for(data, start):
    if not data or len(data) % (32 * ROW_SIZE):
        raise ValueError(f'Incomplete 32-column icon table at {start}')
    atlas = Image.new('RGBA', (1024, len(data)//ROW_SIZE))
    for ix in range(len(data)//ROW_SIZE):
        rec = data[ix*ROW_SIZE:(ix+1)*ROW_SIZE].translate(ROTATE)
        if int.from_bytes(rec[:2], 'little') != ix+start or rec[0x284] != 145:
            raise ValueError(f'Invalid icon record {start+ix}')
        pal = rec[701:1725]
        rgba = [bytes((r,g,b,min(255,2*a))) for b,g,r,a in zip(*[iter(pal)]*4)]
        pixels = b''.join(rgba[v] for v in rec[1725:2749])
        tile = Image.frombytes('RGBA', (32,32), pixels, 'raw', 'RGBA', 0, -1)
        atlas.paste(tile, (ix%32*32, ix//32*32))
    return atlas


def item_badges(data):
    """Read the small Rare/Ex atlas from the menu DAT at its native size."""
    pos = data.index(b'\xa1menu    itemgenr')
    if (struct.unpack_from('<ii',data,pos+21)!=(32,32) or
            data[pos+57:pos+61]!=b'1TXD' or struct.unpack_from('<I',data,pos+61)[0]!=512):
        raise ValueError('Unexpected itemgenr format')
    header=struct.pack('<31I',124,0x81007,32,32,512,0,1,*([0]*11),
                       32,4,int.from_bytes(b'DXT1','little'),0,0,0,0,0,4096,0,0,0,0)
    return Image.open(io.BytesIO(b'DDS '+header+data[pos+69:pos+581]))


def build(archive, extra=False):
    out = root/('Saved' if extra else 'Plugins/RillLogin/Resources')
    out.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive) as z:
        paths = {p.lower(): p for p in z.namelist()}
        if extra and 'rom/119/51.dat' in paths:
            item_badges(z.read(paths['rom/119/51.dat'])).save(out/'ItemBadges.png')
        for filename, start, _ in TABLES:
            supplemental = start not in BUILT_IN
            if supplemental != extra:
                continue
            path = paths.get('rom/'+filename)
            if path is None:
                if not extra:
                    raise ValueError(f'Missing icon table ROM/{filename}')
                print(f'Missing supplemental icon table ROM/{filename}')
                continue
            atlas = atlas_for(z.read(path), start)
            atlas.save(out/f'Icons{start}.png')
            print(start, atlas.height, 'icons')
            for ident in (16534, 12631):
                ix = ident-start
                if 0 <= ix < atlas.height:
                    x, y = ix%32*32, ix//32*32
                    (root/'Saved/UIRaw').mkdir(parents=True, exist_ok=True)
                    atlas.crop((x,y,x+32,y+32)).save(root/f'Saved/UIRaw/{ident}.png')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive')
    parser.add_argument('--extra', action='store_true',
                        help='Generate only the four supplemental sheets in Saved.')
    args = parser.parse_args()
    build(args.archive, args.extra)
