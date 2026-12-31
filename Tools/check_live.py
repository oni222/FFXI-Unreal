"""Audit the live client route test, including runs resumed in a second log."""
from pathlib import Path
import argparse,json,re,struct,zlib

root=Path(__file__).resolve().parents[1]
catalog=json.loads((root/'Content/Python/zones.json').read_text())
zones=set(map(int,catalog))

def valid_capture(path,width,height):
    """Check UE's PNG container and logged size without decoding the texture."""
    if not width or not height: return False
    try:
        with path.open('rb') as f:
            size_limit=path.stat().st_size
            header=f.read(33)
            if len(header)!=33 or header[:16]!=b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR': return False
            if struct.unpack('>II',header[16:24])!=(width,height): return False
            if zlib.crc32(header[12:29])!=int.from_bytes(header[29:33],'big'): return False
            data=False
            while chunk:=f.read(8):
                if len(chunk)!=8: break
                size,kind=struct.unpack('>I4s',chunk)
                if size>size_limit: return False
                payload=f.read(size)
                crc=f.read(4)
                if len(crc)!=4 or zlib.crc32(payload,zlib.crc32(kind))!=int.from_bytes(crc,'big'): return False
                if kind==b'IDAT' and size: data=True
                if kind==b'IEND': return data and size==0
    except OSError:
        return False
    return False

def audit(logs,expected=None,*,walk=False,enemies=()):
    records={}
    captures={}
    for log in logs:
        record=None
        ultra=False
        for line in log.read_text(encoding='utf8',errors='replace').splitlines():
            if 'Rill Ultra' in line:
                ultra=str([4]*11) in line
                record=None
            # A later failed attempt must invalidate an earlier pass, even
            # when no arrival was logged for the second transfer.
            request=re.search(r'LogPython: RillTalk \d+ 17719296 3 (\d+)',line)
            if request:
                zone=int(request[1])
                if zone>300: zone-=300
                records.pop(zone,None)
                record=None
            if 'RouteTest complete' in line or 'Transfer failed' in line:
                record=None
            m=re.search(r'LogPython: RillArrival (\d+) ',line)
            if m:
                zone=int(m[1])
                if zone not in zones:
                    record=None
                    continue
                record=dict(zone=zone,name=catalog[str(zone)]['name'],ultra=ultra,log=log.name)
                records[zone]=record
            if record is None: continue
            step=re.search(r'RouteTest walked (\d+) (\d+(?:\.\d+)?) cm key=([WASD])',line)
            if step and int(step[1])==record['zone']:
                record.update(walk_cm=float(step[2]),walk_key=step[3])
            enemy=re.search(r'RouteTest visible enemy (\d+) (\d+) (.+)$',line)
            if enemy and int(enemy[1])==record['zone']:
                record.update(enemy_id=int(enemy[2]),enemy=enemy[3])
            if 'RouteTest live ' in line:
                m=re.search(r'RouteTest live (\d+) .*?x: (-?\d+(?:\.\d+)?), y: (-?\d+(?:\.\d+)?), '
                            r'z: (-?\d+(?:\.\d+)?)\b.*?nearby=(\d+) mode=<MovementMode\.(\w+)',line)
                if not m or int(m[1])!=record['zone']:
                    record=None
                    continue
                record.update(position=list(map(float,m.groups()[1:4])),nearby=int(m[5]),movement=m[6])
            shot=re.search(r'Tracing Screenshot "(ScreenShot\d+)" taken with size: (\d+) x (\d+)',line)
            if shot and 'movement' in record:
                filename=shot[1]+'.png'
                path=root/'Saved/Screenshots/WindowsEditor'/filename
                if not path.exists(): path=root/'Saved/Screenshots/LinuxEditor'/filename
                if valid_capture(path,int(shot[2]),int(shot[3])):
                    # Unreal can reuse counters if a screenshot directory is
                    # cleared between runs. Only the latest file still exists.
                    previous=captures.get(path)
                    if previous is not None and previous is not record:
                        previous.setdefault('invalid_captures',[]).append(filename)
                        previous['captures'].remove(filename)
                    captures[path]=record
                    record.setdefault('captures',[]).append(path.name)
                    if 'enemy_id' in record: record['enemy_capture']=path.name
                else:
                    # A subsequent map screenshot cannot replace gameplay.
                    record.setdefault('invalid_captures',[]).append(path.name)
    expected=zones if expected is None else set(expected)
    issues=sorted(i for i,row in records.items() if i in expected and
                  (not row.get('captures') or row.get('invalid_captures') or
                   row.get('movement')!='MOVE_WALKING' or not row['ultra'] or
                   (walk and row.get('walk_cm',0)<25) or
                   (i in enemies and not row.get('enemy_capture'))))
    missing=sorted(expected-set(records))
    return dict(total=len(expected),passed=len(expected)-len(missing)-len(issues),
                missing=missing,review=issues,entries=[records[i] for i in sorted(expected & records.keys())])

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('logs',nargs='+',type=Path)
    parser.add_argument('--expect',nargs='+',type=int)
    parser.add_argument('--require-walk',action='store_true')
    parser.add_argument('--require-enemies',nargs='+',type=int,default=[])
    parser.add_argument('--output','--report',type=Path,
                        help='JSON path. Subsets default to Saved/LiveZones-subset.json.')
    args=parser.parse_args(argv)
    result=audit(args.logs,args.expect,walk=args.require_walk,enemies=args.require_enemies)
    subset=args.expect is not None and set(args.expect)!=zones
    path=args.output or root/'Saved'/('LiveZones-subset.json' if subset else 'LiveZones.json')
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(f'Report saved to {path}')
    print(f"{result['passed']}/{result['total']} passed, {len(result['missing'])} missing, review {result['review']}")
    if result['passed']!=result['total']: raise SystemExit(1)

if __name__=='__main__': main()
