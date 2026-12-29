"""Resolve landscape files from this installation's expansion allocation tables."""
from pathlib import Path
import argparse, concurrent.futures, json, struct, subprocess, zipfile

root=Path(__file__).resolve().parents[1]
catalog=root/'Content/Python/zones.json'
cache=root/'Saved/ZoneCache'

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

def export(job):
    zone,path,archive,exe=job
    work=cache/str(zone)
    work.mkdir(exist_ok=True,parents=True)
    ready=work/'ready.json'
    with zipfile.ZipFile(archive) as z:
        crc=z.getinfo(path).CRC
        if ready.exists() and json.loads(ready.read_text())['crc']==crc and (work/'City.obj').exists():
            return zone,'cached'
        ready.unlink(missing_ok=True)
        (work/'zone.dat').write_bytes(z.read(path))
    obj=work/'City.obj'
    obj.unlink(missing_ok=True)
    try:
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
        for query in ['SELECT tozone,tox,toy,toz FROM zonelines ORDER BY tozone,fromzone,zoneline','SELECT (npcid >> 12)-4096,pos_x,pos_y,pos_z FROM npc_list WHERE pos_x<>0 AND pos_z<>0 ORDER BY npcid']:
            for line in sql(query).splitlines():
                zone,x,y,z=line.split()
                if zone not in locations and (float(x) or float(z)): locations[zone]=[float(x),float(y),float(z)]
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
