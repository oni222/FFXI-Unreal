"""Prepare private DAT/FBX intermediates for a zone's most common fixed models.

Run with the archive path, --zone 35 and --limit 2. Set RILL_RESIDENT_ZONE=35
for import_npcs.py (UE), npc_sources.py (Python), then bind_npcs.py (UE).
Use --common instead of --zone to rank across zones and import the result
with RILL_RESIDENT_ZONE=0. Zone0 is a local cache, never a destination.
Only bodies with an idle clip and a complete mesh are eligible. Ghrah
elemental appearances share one animated body, separate from their effects.
"""
from collections import defaultdict
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import zipfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'Server'))
from play import sql


def body_look(look):
    """Return a standalone body look, never treating face/race as a mesh ID."""
    if look.startswith('0000') and len(look)>=8 and look[4:8]!='0000':
        return look[:8]+'00'*16
    # The local ghrah mixin selects model 1161–1168 on spawn. These
    # and 1169 contain effect blocks only. The shared guar skeleton,
    # geometry, textures and default-form clips are in model 1160.
    if len(look)==40 and look.startswith('0600') and look[8:]=='00'*16:
        model=int.from_bytes(bytes.fromhex(look[4:8]),'little')
        if 1161<=model<=1169:
            return '00008804'+'00'*16


def resolve(archive,model):
    file_id=model+(1300 if model<1500 else 50295 if model<3000 else 96907)
    for n in range(1,11):
        prefix='' if n==1 else f'ROM{n}/'
        suffix='' if n==1 else str(n)
        name=prefix+'VTABLE'+suffix+'.DAT'
        if name not in archive.NameToInfo: continue
        versions=archive.read(name)
        if file_id>=len(versions) or versions[file_id]!=n: continue
        table=archive.read(prefix+'FTABLE'+suffix+'.DAT')
        index=struct.unpack_from('<H',table,2*file_id)[0]
        path=f'ROM{suffix}/{index//128}/{index%128}.DAT'
        if path in archive.NameToInfo: return path


def select_clips(raw):
    parts=[]
    clips=[]
    types=set()
    offset=0
    while offset<len(raw):
        if len(raw)-offset<8: raise ValueError('Truncated DAT header')
        word=struct.unpack_from('<I',raw,offset+4)[0]
        size=((word>>7)&524287)*16
        if size<16 or offset+size>len(raw): raise ValueError('Invalid DAT block size')
        block=raw[offset:offset+size]
        offset+=size
        types.add(word&127)
        if word&127==43:
            if block[:4] not in (b'idl0',b'wlk0',b'run0',b'btl0',b'at00',b'at10',b'cor0'): continue
            if size<26: raise ValueError('Truncated DAT animation')
            frames,speed=struct.unpack_from('<Hf',block,20)
            if frames<2 or not 0<speed<float('inf'): continue
            clips.append([block[:4].decode('ascii'),frames,speed])
        parts.append(block)
    if {41,42}<=types and any(c[0]=='idl0' for c in clips):
        return b''.join(parts),clips


def usable_mesh(target):
    """Noesis may return success with only an animation or default textures."""
    if not target.is_file(): return False
    mesh=target.read_bytes()
    return (all(key in mesh for key in (b'Vertices',b'PolygonVertexIndex',b'AnimationStack')) and
            any(not tex.name.startswith('__') and tex.stat().st_size for tex in target.parent.glob('*.png')))


def prepare(archive,zone,limit):
    low=(4096+zone)<<12
    high=low+4095
    if zone==0:
        low=(4096+1)<<12
        high=((4096+300)<<12)-1
    rows=sql(f"""SELECT s.mobid,HEX(s.mobname),HEX(p.modelid) FROM mob_spawn_points s
        STRAIGHT_JOIN mob_groups g ON g.zoneid=(s.mobid >> 12)-4096 AND g.groupid=s.groupid
        STRAIGHT_JOIN mob_pools p ON p.poolid=g.poolid
        WHERE s.mobid BETWEEN {low} AND {high} ORDER BY s.mobid""")
    groups=defaultdict(list)
    for line in rows.splitlines():
        ident,name,look=line.split('\t')
        body=body_look(look)
        if body:
            groups[body].append((ident,bytes.fromhex(name).decode(errors='replace')))
    base=root/'Saved/NPC230'/f'Zone{zone}'
    base.mkdir(parents=True,exist_ok=True)
    manifest=base.with_suffix('.json')
    output=json.loads(manifest.read_text()) if manifest.exists() else {}
    known=set()
    for filename in ('NPC230','TravelNPCs','Population'):
        known.update(row['look'][:8] for row in json.loads((root/'Tools'/(filename+'.json')).read_text()).values()
                     if 'fixed' in row['files'])
    for other in base.parent.glob('Zone[0-9]*.json'):
        if other==manifest: continue
        for ident,row in json.loads(other.read_text()).items():
            key='N'+ident
            assets=root/'Content/Residents'/key
            if 'fixed' in row['files'] and all((assets/(key+s+'.uasset')).is_file() for s in ('','_idl0')):
                known.add(row['look'][:8])
    count=0
    for look,spawns in sorted(groups.items(),key=lambda p:-len(p[1])):
        if look[:8] in known: continue
        model=int.from_bytes(bytes.fromhex(look)[2:4],'little')
        path=resolve(archive,model)
        if not path: continue
        result=select_clips(archive.read(path))
        if not result: continue
        data,clips=result
        ident,name=spawns[0]
        folder=base/('N'+ident)
        folder.mkdir(exist_ok=True)
        source=folder/'fixed.dat'
        target=folder/(folder.name+'.fbx')
        if not usable_mesh(target) or not source.exists() or source.read_bytes()!=data:
            source.write_bytes(data)
            subprocess.run([root/'.pipeline/noesis/Noesis64.exe','?cmode',source,target,'-texout','.png'],
                           cwd=folder,timeout=45,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        if not usable_mesh(target):
            print(f'Skipping {model} ({name}), no usable textured skeletal mesh in {path}',flush=True)
            continue
        (folder/'clips.json').write_text(json.dumps(clips))
        output[ident]=dict(name=name,look=look,animation=0,files={'fixed':path})
        print(folder.name,model,name,path,len(spawns),'spawns',len(clips),'clips',flush=True)
        count+=1
        if count>=limit: break
    if not output: raise RuntimeError('No new fixed models with idle clips')
    staging=manifest.with_suffix('.json.tmp')
    staging.write_text(json.dumps(output,indent=2))
    staging.replace(manifest)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    scope=parser.add_mutually_exclusive_group()
    scope.add_argument('--zone',default=35,type=int)
    scope.add_argument('--common',action='store_true')
    parser.add_argument('--limit',default=2,type=int)
    args=parser.parse_args()
    if not 1<=args.zone<=299 or args.limit<1: parser.error('Invalid zone or limit')
    with zipfile.ZipFile(args.archive) as archive:
        prepare(archive,0 if args.common else args.zone,args.limit)
