"""Build the local area map page index from the user's DAT archive."""
import hashlib,io,json,re,shutil,struct,sys,zipfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'.pipeline'))
from PIL import Image

# The same texture is used under multiple zone/page names. Match the image
# payload alone, excluding the tagged header and the per-page sprite record.
DUMMY='58d05bf261746c8cd2f9d6ed56d6f6ca8a7da323e4a7a02f71b59202c675d925'
NO_MAP={'01ac3f760380fbf46994fae74592669ecf52feee334a8d6a7d22a32856a83749',
        '0304c104a7852beb5802c8eb54ff7d6573aa2c377f0fba3b5d1eaa01d5e931fc'}

def map_origin(data):
    """Return the DAT map's world origin in pixels, or None for unpositioned artwork."""
    # The final menu sprite identifies the texture and stores four signed (x, y)
    # corners relative to world zero. The sprite can extend outside the texture.
    if len(data)<144 or data[-128:-112]!=data[17:33]: return None
    if not re.fullmatch(rb'm_\d{3}_\d{2}',data[-120:-112]): return None
    tlx,tly,trx,try_,blx,bly,brx,bry,w,h=struct.unpack_from('<10h',data,-92)
    if (w,h)!=(512,512) or (tlx,tly)==(0,0): return None
    if (trx,try_,blx,bly,brx,bry)!=(tlx+w,tly,tlx,tly+h,tlx+w,tly+h): return None
    return -tlx,-tly

def write_origins(origins):
    # Keep the numeric offsets with the client so the compass grid works even
    # before a particular machine has imported its local PNG pages.
    path=root/'Content/Python/map_origins.json'
    rows=[f'  "{code}": [{x}, {y}]' for code,(x,y) in sorted(origins.items())]
    path.write_text('{\n'+',\n'.join(rows)+'\n}\n',encoding='utf-8',newline='\n')
    print(len(rows),'positioned map pages')

def decode(d):
    w,h=struct.unpack_from('<ii',d,37)
    if (w,h)!=(512,512): raise ValueError((w,h))
    fmt=d[73:77][::-1]
    if fmt in (b'DXT1',b'DXT3',b'DXT5'):
        header=struct.pack('<31I',124,0x81007,h,w,w*h,0,1,*([0]*11),32,4,int.from_bytes(fmt,'little'),0,0,0,0,0,4096,0,0,0,0)
        tile=Image.open(io.BytesIO(b'DDS '+header+d[85:]))
    else:
        tile=Image.frombytes('P',(w,h),d[1101:1101+w*h])
        tile.putpalette(b''.join(d[i:i+3][::-1] for i in range(77,1101,4)))
        tile=tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    return tile.convert('RGB')

def share_pages(directory,pages,origins):
    # The pirate ferries run the same routes, with unpositioned route charts.
    # The four Dynamis [D] exports have byte-identical City.obj geometry to
    # their originals. Keep the source DAT ID visible in the page index.
    for zone,source in ((227,220),(228,221),(294,185),(295,186),(296,187),(297,188)):
        dest,key=zone*100,source*100
        if dest in pages or key not in pages: continue
        shutil.copyfile(directory/f'{key}.png',directory/f'{dest}.png')
        pages[dest]=pages[key]
        if key in origins: origins[dest]=origins[key]

def build(archive,*,reuse=False):
    directory=root/'Saved/MapPages'
    directory.mkdir(parents=True,exist_ok=True)
    zones=json.loads((root/'Content/Python/zones.json').read_text())
    pages,origins={},{}
    index=directory/'pages.json'
    previous=json.loads(index.read_text()) if reuse and index.exists() else {}
    with zipfile.ZipFile(archive) as data:
        for item in data.infolist():
            if not 130000<=item.file_size<=270000 or not item.filename.endswith('.DAT'): continue
            with data.open(item) as stream:
                head=stream.read(128)
                key=re.fullmatch(rb'm_(\d{3})_(\d{2})',head[57:65])
                if not key: continue
                zone,page=map(int,key.groups())
                if str(zone) not in zones: continue
                code=zone*100+page
                if code in origins: continue
                target=directory/f'{code}.png'
                raw=head[32:]+stream.read()
                origin=map_origin(raw)
                if not origin:
                    digest=hashlib.sha256(raw[85:-144]).hexdigest()
                    if digest==DUMMY: continue
                    if digest in NO_MAP:
                        # The client can display the supplied NO MAP parchment
                        # without mistaking it for a navigable page.
                        if code==13900 and not (reuse and target.is_file()):
                            decode(raw).save(target,compress_level=2)
                        continue
                    if code in pages: continue
                if origin: origins[code]=origin
                if previous.get(str(code))!=item.filename or not target.is_file():
                    decode(raw).save(target,compress_level=2)
                pages[code]=item.filename
    share_pages(directory,pages,origins)
    write_origins(origins)
    index.write_text(json.dumps(pages,indent=2,sort_keys=True))
    covered={code//100 for code in pages}
    print(len(pages),'pages for',len(covered),'zones. No usable map:',sorted(set(map(int,zones))-covered))

if __name__=='__main__': build(sys.argv[1])
