"""Check landscape cache metadata and the most recent ground probes in a UE log."""
import argparse,json,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
catalog=json.loads((root/'Content/Python/zones.json').read_text())
def report(path,expected=None):
    failed=[]
    cached=0
    for zone in catalog:
        folder=root/'Saved/ZoneCache'/zone
        try:
            data=json.loads((folder/'ready.json').read_text())
            if data['faces']>0 and (folder/'City.obj').stat().st_size>0:
                cached+=1
                continue
        except (OSError,ValueError,KeyError): pass
        failed.append(int(zone))
    checks=[]
    for line in path.read_text(encoding='utf-8',errors='replace').splitlines():
        m=re.search(r'LogPython: (World entry|Preview position) (\d+).*?z: (-?[\d.]+)',line)
        if m:
            kind,zone,z=m.groups()
            if kind=='World entry':
                checks.append(dict(zone=int(zone),ground=float(z)))
            elif checks and checks[-1]['zone']==int(zone) and 'ground' in checks[-1]:
                checks[-1]['height']=round(float(z)-checks[-1]['ground'],2)
        elif 'No floor at entry for ' in line:
            checks.append(dict(zone=int(line.split()[-1])))
        elif 'Tracing Screenshot "' in line and checks:
            checks[-1]['capture']=line.split('"')[1]+'.png'
    issues=[]
    for check in checks:
        capture=root/'Saved/Screenshots/WindowsEditor'/check.get('capture','')
        if not (75<=check.get('height',0)<=130 and capture.is_file() and capture.stat().st_size):
            issues.append(check)
    actual=[check['zone'] for check in checks]
    if expected is not None and actual!=expected:
        issues.append(dict(expected=expected,actual=actual))
    result=dict(catalog=len(catalog),cached=cached,missing=failed,probes=checks,issues=issues)
    (root/'Saved/ZoneCheck.json').write_text(json.dumps(result,indent=2))
    print(f'{cached}/{len(catalog)} exports, missing {failed}. {len(checks)} entry checks, {len(issues)} need review.')
    return result
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path,nargs='?',default=root/'Saved/Logs/Rill.log')
    parser.add_argument('--expect',type=int,nargs='+')
    args=parser.parse_args()
    data=report(args.log,args.expect)
    if not data['probes'] or data['issues']: raise SystemExit(1)
