"""Check the fixed West Ronfaure Cure and synthesis route with its gameplay PNGs.

Run with the log from Server/check.py --travel --field --kit. This is a
visibility smoke test for the starter character and camera, not a pixel match.
"""
import argparse
import re
import sys
from pathlib import Path

if __package__:
    from .check_live import root,valid_capture
else:
    from check_live import root,valid_capture

sys.path.insert(0,str(root/'.pipeline'))
from PIL import Image


def capture_scores(path):
    """Count bright spell, success and failure pixels near the player."""
    with Image.open(path) as im:
        w,h=im.size
        # Use the same vertical field of view on different aspect ratios.
        area=im.crop((round(w/2-.15*h),round(.41*h),round(w/2+.15*h),round(.625*h))).convert('RGB')
    white=gold=red=0
    pixels=area.get_flattened_data() if hasattr(area,'get_flattened_data') else area.getdata()
    for r,g,b in pixels:
        if min(g,b)>180 and min(g,b)-r>25: white+=1
        if r>214 and g>145 and g-b>45 and r-b>80: gold+=1
        if r>214 and r-g>65 and r-b>80: red+=1
    return {key:round(value*(720/h)**2) for key,value in zip(('mw','sh','sf'),(white,gold,red))}


def audit(text,folder):
    phases={}
    active=None
    seen=set()
    reference=None
    for line in text.splitlines():
        if 'RillTalk ' in line or 'RillArrival ' in line:
            active=None
        if 'RouteTest 100 -> 230 ' in line:
            active='idle'
        clip=re.search(r'RillField BattleField_(\w+)',line)
        if clip:
            active=clip[1]
            if not re.fullmatch(r'(mw|sh|sf)[012]',active): raise ValueError(f'Unexpected phase {active}')
            if active in phases: raise ValueError(f'Repeated phase {active}')
            phases[active]=[]
        shot=re.search(r'Tracing Screenshot "(ScreenShot\d+)" taken with size: (\d+) x (\d+)',line)
        if not shot or not active: continue
        file=folder/(shot[1]+'.png')
        if file in seen or not valid_capture(file,int(shot[2]),int(shot[3])):
            raise ValueError(f'Missing, reused or corrupt capture {file}')
        seen.add(file)
        scores=capture_scores(file)
        if active=='idle':
            reference=scores
        else:
            phases[active].append((scores[active[:2]],file.name))
    if reference is None or 'Local test passed' not in text:
        raise ValueError('Missing idle reference or incomplete field route')
    outcome='sf' if 'sf0' in phases else 'sh'
    expected=[name+str(i) for name in ('mw',outcome) for i in range(3)]
    if list(phases)!=expected: raise ValueError(f'Unexpected phase sequence {list(phases)}')
    report={}
    for name,shots in phases.items():
        if not shots: raise ValueError(f'No capture for {name}')
        peak,filename=max(shots)
        report[name]=(filename,peak-reference[name[:2]])
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path)
    parser.add_argument('--captures',type=Path,default=root/'Saved/Screenshots'/
                        ('WindowsEditor' if sys.platform=='win32' else 'LinuxEditor'))
    args=parser.parse_args()
    report=audit(args.log.read_text(encoding='utf8',errors='replace'),args.captures)
    for phase,(file,score) in report.items():
        print(f'{phase}  {file}  {score:+} pixels above idle at 720p')
    if any(score<8 for _,score in report.values()):
        sys.exit('Review phases with fewer than 8 extra lit pixels.')
