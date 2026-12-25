"""Stage combat clips for the existing Rill skeletons."""
import json,struct,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def stage(key,path):
    d=root/'Saved/Battle'/key
    d.mkdir(exist_ok=True,parents=True)
    target=d/(key+'.fbx')
    if target.exists() and (d/'clips.json').exists(): return
    data=(root/'Exports'/path).read_bytes()
    clips=[]; parts=[]; i=0
    while i<len(data):
        v=struct.unpack_from('<I',data,i+4)[0]
        n=((v>>7)&524287)*16
        assert n
        code=data[i:i+4]
        if v&127!=43: parts.append(data[i:i+n])
        elif code in ((b'at00',b'btl0') if key=='Hume' else (b'at00',)):
            parts.append(data[i:i+n])
            clips.append([code.decode(),*struct.unpack_from('<Hf',data,i+20)])
        i+=n
    print(key,clips,flush=True)
    if not clips:return
    src=d/'battle.dat'
    src.write_bytes(b''.join(parts))
    if key=='Hume':
        src=d/'battle.ff11datset'
        src.write_text('NOESIS_FF11_DAT_SET\nsetPathRel "./"\ndat "__skeleton" "../../../Exports/ROM/27/82.DAT"\ndat "__animation" "battle.dat"\ndat "face" "../../../Exports/ROM/27/89.DAT"\ndat "body" "../../../Exports/ROM/28/31.DAT"\n')
    subprocess.run([root/'.pipeline/noesis/Noesis64.exe','?cmode',src,target],cwd=d,timeout=35,creationflags=subprocess.CREATE_NO_WINDOW)
    assert target.exists()
    (d/'clips.json').write_text(json.dumps(clips))
stage('Hume','ROM/32/13.DAT')
for ident,row in json.loads((root/'Tools/Population.json').read_text()).items():
    if (root/'Content/Residents'/('N'+ident)).exists() and 'fixed' in row['files']:
        stage('N'+ident,row['files']['fixed'])
