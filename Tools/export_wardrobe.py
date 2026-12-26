"""Stage Hume male equipment from the user-supplied archive, using local ASB model IDs."""
import sys,json,struct,re,subprocess,zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'Server'),str(root/'.pipeline')]
from local import query,server
from PIL import Image
out=root/'Saved/Wardrobe'
out.mkdir(exist_ok=True)
z=zipfile.ZipFile(sys.argv[1])
paths={s.upper():s for s in z.namelist()}
def read(name):return z.read(paths[name.upper()])
# Hume male model block offsets, resolved against this install's FTABLE.
blocks={0:[(8392,512),(63643,128),(72527,256),(107301,300)],
        1:[(41199,512),(66459,128),(81999,256),(105201,300)],
        2:[(9416,256)]}
for i in range(5):
    blocks[i+4]=[(7112+256*i,256),(63323+64*i,48),(63371+64*i,16),
                 (71247+256*i,256),(98787+32*i,32),(102961+64*i,64)]
ft=read('FTABLE.DAT');vt=read('VTABLE.DAT')
def resolve(slot,model):
    for start,count in blocks[slot]:
        if model<count:
            index=start+model
            if index>=len(vt) or not vt[index]: return None
            j=struct.unpack_from('<H',ft,2*index)[0]
            return f'ROM{vt[index] if vt[index]>1 else ""}/{j//128}/{j%128}.DAT'
        model-=count

def export(key,data,anim=False):
    d=out/key
    d.mkdir(exist_ok=True)
    target=d/(key+'.fbx')
    if target.exists():return d
    (d/'part.dat').write_bytes(data)
    src=d/'gear.ff11datset'
    src.write_text('NOESIS_FF11_DAT_SET\nsetPathRel "./"\ndat "__skeleton" "../skeleton.dat"\n'+
                  ('dat "__animation" "part.dat"\ndat "face" "../face.dat"\n' if anim else 'dat "part" "part.dat"\n'))
    subprocess.run([root/'.pipeline/noesis/Noesis64.exe','?cmode',src,target,'-texout','.png'],
                    cwd=d,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
    if not target.exists():raise ValueError('No FBX '+key)
    return d

(out/'skeleton.dat').write_bytes(read('ROM/27/82.DAT'))
(out/'face.dat').write_bytes(read('ROM/27/87.DAT'))
motion={}
for index in [83,*range(13,22)]:
    data=read('ROM/27/83.DAT' if index==83 else f'ROM/32/{index}.DAT')
    key=f'Battle{index}'
    i=0; parts=[]; start=0; clips={}
    while i<len(data):
        v=struct.unpack_from('<I',data,i+4)[0];size=((v>>7)&524287)*16
        assert size
        if v&127!=43: parts.append(data[i:i+size])
        elif data[i:i+3] in ((b'idl',b'wlk',b'run') if index==83 else (b'at0',b'at1',b'btl')):
            code=data[i:i+4].decode()
            count,speed=struct.unpack_from('<Hf',data,i+20)
            bones=[struct.unpack_from('<H',data,i+26+84*k)[0] for k in range(data[i+18])]
            clips[code]=[start,count,speed,bones]
            start+=count
            parts.append(data[i:i+size])
        i+=size
    export(key,b''.join(parts),True)
    motion[key]=clips
(out/'motion.json').write_text(json.dumps(motion))
if "--motion" in sys.argv: sys.exit()
sql=lambda s:query(s,'xidb','rill')
stock={12432,12631,12754,12883,13005,16534,12696,12832}
for zone in ['Southern_San_dOria','Northern_San_dOria','West_Ronfaure']:
    for file in (server/'scripts/zones'/zone/'npcs').glob('*.lua'):
        stock.update(map(int,re.findall(r'(?m)^\s*(\d{4,5}),\s*\d+,',file.read_text(errors='ignore'))))
stock.update(map(int,sql('SELECT DISTINCT itemid FROM char_inventory WHERE location=0').split()))
stock.update(int(s) for s in sys.argv[2:] if s.isdigit())
catalog=root/'Tools/HumeWardrobe.json'
if catalog.exists(): stock.update(map(int,json.loads(catalog.read_text())['items']))
models={};items={}
def add(slot,mid):
    path=resolve(slot,mid)
    if not path or path not in paths or (slot<=4 and path==resolve(slot,0)):return
    key='W'+path.split('/')[-2]+'_'+Path(path).stem
    key=key if path.startswith('ROM/') else path.split('/')[0]+key
    models[key]=path
    return key
base={s:add(s,0) for s in range(5,9)}
for line in sql("SELECT e.itemId,e.mid,e.slot,COALESCE(w.skill,0),e.level,e.jobs FROM item_equipment e LEFT JOIN item_weapon w USING(itemId) WHERE e.race&1 ORDER BY e.itemId").splitlines():
    item,mid,mask,skill,level,jobs=map(int,line.split())
    if not mid or mid>1195: continue
    if not ('--all' in sys.argv or item in stock or (jobs&1 and level<=15 and item>=12288 and item<18000 and mid<=400)):continue
    for slot in blocks:
        if not mask&(1<<slot):continue
        if slot==1 and mask&1 and not (item in stock or '--all' in sys.argv):continue
        key=add(slot,mid)
        if key:items.setdefault(item,{})[slot]=[key,skill]
models['Face']='ROM/27/87.DAT'
print('Staging',len(models),'models',len(items),'items',flush=True)
textures={};failed=[]
for key,path in sorted(models.items(),key=lambda t:(t[0] not in ['Face','W30_110','W28_15'],t[0])):
    try:
        d=export(key,read(path))
        mats={}
        for png in d.glob('*.png'):
            if png.name.startswith('__'):continue
            with Image.open(png) as im:
                alpha=im.convert('RGBA').getchannel('A').histogram()
                mask=0<alpha[0]<im.width*im.height*.99
            mats[re.sub('[^a-z0-9]','',png.stem.lower())]=[png.name,mask]
        if not mats: raise ValueError('No materials')
        textures[key]=mats
    except Exception as e:
        failed.append([key,path,str(e)])
        print('Skipped',failed[-1],flush=True)
(out/'textures.json').write_text(json.dumps(textures))
(out/'models.json').write_text(json.dumps(dict(base=base,items=items,models=models),indent=1))
print('Staged',len(textures),'failed',len(failed))
