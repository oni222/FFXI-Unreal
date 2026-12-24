import json,struct,subprocess,sys,zipfile,concurrent.futures
from pathlib import Path
root=Path(__file__).resolve().parents[1]
out=root/'Saved/NPC230'
z=zipfile.ZipFile(sys.argv[1])
paths={x.upper():x for x in z.namelist()}
manifest=json.loads((root/'Tools/NPC230.json').read_text())
manifest.update(json.loads((root/'Tools/TravelNPCs.json').read_text()))
manifest.update(json.loads((root/'Tools/Population.json').read_text()))
def export(pair):
    ident,row=pair
    d=out/('N'+ident)
    d.mkdir(parents=True,exist_ok=True)
    target=d/(d.name+'.fbx')
    if target.exists():return
    lines=['NOESIS_FF11_DAT_SET','setPathRel "./"']
    for slot,path in row['files'].items():
        data=z.read(paths[path])
        if slot in ('fixed','skeleton'):
            i=0; parts=[]; clips=[]
            while i<len(data):
                val=struct.unpack_from('<I',data,i+4)[0]
                size=((val>>7)&524287)*16
                if not size: raise ValueError(path)
                code=data[i:i+4]
                if val&127!=43: parts.append(data[i:i+size])
                elif code in (b'idl0',b'wlk0') or (int(ident)<17187467 and code in (b'run0',b'btl0',b'cor0')):
                    parts.append(data[i:i+size])
                    count,speed=struct.unpack_from('<Hf',data,i+20)
                    clips.append([code.decode(),count,speed])
                i+=size
            data=b''.join(parts)
            (d/'clips.json').write_text(json.dumps(clips))
        (d/(slot+'.dat')).write_bytes(data)
        if slot=='skeleton': lines.extend(['dat "__skeleton" "skeleton.dat"','dat "__animation" "skeleton.dat"'])
        else: lines.append(f'dat "{slot}" "{slot}.dat"')
    src=d/'npc.ff11datset'
    src.write_text('\n'.join(lines)+'\n')
    if 'fixed' in row['files']:src=d/'fixed.dat'
    try:
        subprocess.run([root/'.pipeline/noesis/Noesis64.exe','?cmode',src,target,'-texout','.png'],cwd=d,timeout=35,creationflags=subprocess.CREATE_NO_WINDOW)
        print(ident,row['name'],target.stat().st_size,len(list(d.glob('*.png'))),clips,flush=True)
    except Exception as e:print('ERROR',ident,e,flush=True)
seen={}
for ident,row in manifest.items(): seen.setdefault(row['look'],(ident,row))
items=list(seen.values())
if len(sys.argv)>2:items=[p for p in items if p[0] in sys.argv[2:]]
with concurrent.futures.ThreadPoolExecutor(1) as pool:list(pool.map(export,items))
