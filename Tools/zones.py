"""Resolve landscape files from this installation's expansion allocation tables."""
from pathlib import Path
import argparse, concurrent.futures, json, struct, subprocess, zipfile, tempfile, shutil

root=Path(__file__).resolve().parents[1]
catalog=root/'Content/Python/zones.json'
cache=root/'Saved/ZoneCache'

# Training destinations without a usable zoneline. Keep the coordinate
# order used by the server (X, downward Y, Z). A mesh's first flat face can
# be a roof, scenery or an isolated model outside the playable room.
training_entries={
    131:[-620.0,11.0,660.0],      # First cell in commands/jail.lua
    # Airship Zone.lua scripts put passengers in the boarding cabin.
    # Selecting the first NPC instead puts the character on the rail.
    **{zone:[0.0,1.0,-17.0] for zone in range(223,227)},
    275:[707.0,99.75,-646.0],     # Outer Ra'Kaznar hall, below the ceiling
    283:[-43.0,1.35,32.0],        # Silver Knife, in front of the counter
    287:[137.0,12.5,-137.0],      # Ambuscade instance 30000
    292:[-8.0,5.5,0.0],           # Central grassy arena in Reisenjima Henge
    299:[-7.0,-7.0,-2.0],         # Gwora throne platform
}

def source_files(archive):
    paths={}
    for i in range(1,11):
        suffix='' if i==1 else str(i)
        prefix='' if i==1 else f'ROM{i}/'
        if prefix+'VTABLE'+suffix+'.DAT' not in archive.NameToInfo: continue
        versions=archive.read(prefix+'VTABLE'+suffix+'.DAT')
        indexes=archive.read(prefix+'FTABLE'+suffix+'.DAT')
        for zone in range(1,300):
            k=100+zone if zone<256 else 83891+zone-256
            if k>=len(versions) or versions[k]!=i: continue
            n=struct.unpack_from('<H',indexes,k*2)[0]
            path=f'ROM{suffix}/{n//128}/{n%128}.DAT'
            if path in archive.NameToInfo: paths[zone]=path
    return paths

def garden_parts(raw):
    # Keep the placement table and all model textures in each pass. The
    # exporter stalls on the full Garden model set. Skip the effects tree.
    records=[]
    offset=0
    depth=0
    while offset+16<=len(raw):
        word=struct.unpack_from('<I',raw,offset+4)[0]
        size=((word>>7)&0x7ffff)*16
        kind=word&127
        if not size or offset+size>len(raw): raise ValueError('Invalid Garden record')
        records.append((kind,raw[offset:offset+size]))
        offset+=size
        depth+=(kind==1)-(kind==0)
        if kind==0 and depth==1: break
    models=[i for i,(kind,_) in enumerate(records) if kind==46]
    if not models or depth!=1 or raw[-16:-12]!=b'end\0': raise ValueError('Unknown Garden model tree')
    for start in range(0,len(models),20):
        group=set(models[start:start+20])
        yield b''.join(data for i,(kind,data) in enumerate(records) if kind!=46 or i in group)+raw[-16:]

def merge_models(parts,obj):
    base=faces=0
    with obj.open('wb') as dest:
        for part in parts:
            counts=[0,0,0]
            before=faces
            with part.open('rb') as src:
                for line in src:
                    if line.startswith(b'f '):
                        ids=[]
                        for token in line.split()[1:]:
                            v,t,n=map(int,token.split(b'/'))
                            if not (v==t==n and 1<=v<=counts[0]): raise ValueError('Invalid vertex')
                            ids.append(b'%d/%d/%d'%((v+base,)*3))
                        if len(ids)!=3: raise ValueError('Expected triangle')
                        line=b'f '+b' '.join(ids)+b'\n'
                        faces+=1
                    elif line.startswith(b'v '): counts[0]+=1
                    elif line.startswith(b'vt '): counts[1]+=1
                    elif line.startswith(b'vn '): counts[2]+=1
                    dest.write(line)
            if len(set(counts))!=1 or faces==before: raise ValueError('Incomplete model pass')
            base+=counts[0]
    return faces

def garden(work,exe,obj):
    with tempfile.TemporaryDirectory() as tmp:
        def parts():
            for raw in garden_parts((work/'zone.dat').read_bytes()):
                p=Path(tmp)
                (p/'zone.dat').write_bytes(raw)
                target=p/'City.obj'
                target.unlink(missing_ok=True)
                subprocess.run([exe,'?cmode',p/'zone.dat',target,'-texout','.png'],cwd=p,
                               creationflags=subprocess.CREATE_NO_WINDOW,check=True,timeout=150)
                for texture in p.glob('*.png'): shutil.copyfile(texture,work/texture.name)
                yield target
        return merge_models(parts(),obj)

def export(job):
    zone,path,archive,exe=job
    work=cache/str(zone)
    work.mkdir(exist_ok=True,parents=True)
    ready=work/'ready.json'
    with zipfile.ZipFile(archive) as z:
        crc=z.getinfo(path).CRC
        try:
            metadata=json.loads(ready.read_text())
            if metadata['crc']==crc and metadata['faces']>0 and (work/'City.obj').stat().st_size>0:
                return zone,'cached'
        except (OSError,ValueError,KeyError,TypeError):
            pass
        ready.unlink(missing_ok=True)
        (work/'zone.dat').write_bytes(z.read(path))
    obj=work/'City.obj'
    obj.unlink(missing_ok=True)
    try:
        if zone==35:
            faces=garden(work,exe,obj)
            ready.write_text(json.dumps(dict(crc=crc,faces=faces)))
            return zone,faces
        subprocess.run([exe,'?cmode',work/'zone.dat',obj,'-texout','.png'],cwd=work,
                       creationflags=subprocess.CREATE_NO_WINDOW,check=True,timeout=480)
        if not obj.exists() or not obj.stat().st_size: return zone,'empty'
        with obj.open('rb') as f:
            faces=sum(line.startswith(b'f ') for line in f)
        if not faces: return zone,'no triangles'
        ready.write_text(json.dumps(dict(crc=crc,faces=faces)))
        return zone,faces
    except (OSError,subprocess.SubprocessError) as e: return zone,str(e)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('--zone',type=int,action='append')
    parser.add_argument('--noesis',type=Path,default=root/'.pipeline/noesis/Noesis64.exe')
    parser.add_argument('--catalog',action='store_true')
    args=parser.parse_args()
    with zipfile.ZipFile(args.archive) as archive:
        paths=source_files(archive)
    if args.catalog:
        import sys
        sys.path.insert(0,str(root/'Server'))
        from play import sql
        names={int(i):name for i,name in (line.split('\t') for line in sql('SELECT zoneid,name FROM zone_settings ORDER BY zoneid').splitlines())}
        locations={}
        def add_locations(query):
            for line in sql(query).splitlines():
                zone,x,y,z=line.split()
                point=list(map(float,(x,y,z)))
                # Instance entrances can be placeholder coordinates. Prefer the
                # next real gate or a resident/fixture inside that instance.
                if point==[1,1,1]: continue
                if zone not in locations and (point[0] or point[2]): locations[zone]=point
        add_locations('SELECT tozone,tox,toy,toz FROM zonelines ORDER BY tozone,fromzone,zoneline')
        for zone,point in training_entries.items():
            locations.setdefault(str(zone),point)
        add_locations('SELECT (npcid >> 12)-4096,pos_x,pos_y,pos_z FROM npc_list WHERE pos_x<>0 AND pos_z<>0 ORDER BY npcid')
        # These variants have no zoneline of their own. Their exported
        # geometry matches the original area byte for byte in this archive.
        for variant,base in {133:275,189:275,229:156,279:182,294:185,295:186,296:187,297:188,298:182}.items():
            if str(base) in locations:
                locations.setdefault(str(variant),locations[str(base)])
        zones={str(i):dict(name=names[i],source=paths[i]) for i in sorted(paths)}
        for k,row in zones.items():
            if k in locations: row['entry']=locations[k]
        catalog.write_bytes((json.dumps(zones,indent=2)+'\n').encode())
    jobs=[(i,paths[i],args.archive,args.noesis.resolve()) for i in (args.zone or sorted(paths))]
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        futures=[pool.submit(export,j) for j in jobs]
        failed=[]
        for future in concurrent.futures.as_completed(futures):
            zone,result=future.result()
            print(zone,result,flush=True)
            if not isinstance(result,int) and result!='cached': failed.append(zone)
        if failed: raise SystemExit(f'Failed zones: {failed}')
