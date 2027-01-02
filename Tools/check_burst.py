"""Check the accepted Mighty Strikes and Combo samples in a --travel --burst run."""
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


def score(path,ability):
    # Compare the pulse to its tail and the weapon trail to the wind-up.
    # Use a fixed region around the player and melee target at the test camera.
    with Image.open(path) as im:
        w,h=im.size
        area=im.crop((int(w*.36),int(h*.36),int(w*.65),int(h*.68))).convert('RGB')
    pixels=area.get_flattened_data() if hasattr(area,'get_flattened_data') else area.getdata()
    if ability:
        count=sum(g>210 and g-r>15 and g-b>35 for r,g,b in pixels)
    else:
        count=sum(r>216 and r-g>18 and r-b>56 for r,g,b in pixels)
    return round(count*(720/h)**2)


def ground_holes(path):
    # The underside of the sky was visible through large terrain triangles
    # on either side of the G-6 test pawn. Exclude HUD and character.
    with Image.open(path) as im:
        image=im.convert('RGB')
        w,h=image.size
        count=0
        for left,right in ((60,464),(819,1230)):
            area=image.crop((round(w*left/1280),round(h*260/720),round(w*right/1280),round(h*534/720)))
            pixels=area.get_flattened_data() if hasattr(area,'get_flattened_data') else area.getdata()
            count+=sum(r<40 and b>r+16 and g<50 for r,g,b in pixels)
        return round(count*1280*720/(w*h))


def audit(log,folder):
    text=log.read_text(encoding='utf8',errors='replace')
    spent=re.search(r'RouteTest Combo TP (\d+) -> (\d+)',text)
    if not spent or int(spent[1])<1000 or int(spent[2])>=int(spent[1]):
        raise ValueError('No confirmed TP expenditure')
    if 'Local test passed' not in text or str([4]*11) not in text:
        raise ValueError('Missing completed Ultra run')
    ground=re.search(r'RouteTest West ground G-6 [^\n]*\n[^\n]*Tracing Screenshot "(ScreenShot\d+)" taken with size: (\d+) x (\d+)',text)
    if not ground or not valid_capture(folder/(ground[1]+'.png'),int(ground[2]),int(ground[3])):
        raise ValueError('Missing West Ronfaure ground capture')
    holes=ground_holes(folder/(ground[1]+'.png'))
    print('West Ronfaure G-6',ground[1],holes,'possible sky pixels at 720p')
    if holes>500: raise ValueError('Review the G-6 rock material')
    events={'JobAbility':'Ability started','WeaponSkill':'Weapon skill started'}
    shots={k:[] for k in events}
    active=pending=None
    seen=set()
    for line in text.splitlines():
        for name,event in events.items():
            if 'RillGear '+event in line: active=name
        phase=re.search(r'RouteTest (WeaponSkill|JobAbility) ([.0-9]+) TP=\d+ motion=(\S+)',line)
        if phase:
            if pending or active!=phase[1]: raise ValueError('Missing reply or effect capture')
            if active=='WeaponSkill' and phase[3]!='Battle21_at1':
                raise ValueError('Unexpected unarmed attack clip '+phase[3])
            pending=active,float(phase[2])
        shot=re.search(r'Tracing Screenshot "(ScreenShot\d+)" taken with size: (\d+) x (\d+)',line)
        if pending and shot:
            kind,time=pending
            path=folder/(shot[1]+'.png')
            if path in seen or not valid_capture(path,int(shot[2]),int(shot[3])):
                raise ValueError('Repeated, missing or corrupt capture '+str(path))
            seen.add(path)
            shots[kind].append((time,score(path,kind=='JobAbility'),path.name))
            pending=None
    for name,rows in shots.items():
        if [time for time,_,_ in rows]!=[.12,.3,.42,.55,.71]:
            raise ValueError('Incomplete effect samples '+name)
        ref=rows[-1 if name=='JobAbility' else 0][1]
        peak,file=max((count,file) for _,count,file in rows)
        print(name,file,peak-ref,'extra lit pixels at 720p')
        if peak-ref<8: raise ValueError('Insufficient effect contrast '+name)
    print('Combo TP',spent[1],'->',spent[2])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path)
    parser.add_argument('--captures',type=Path,default=root/'Saved/Screenshots'/
                        ('WindowsEditor' if sys.platform=='win32' else 'LinuxEditor'))
    args=parser.parse_args()
    audit(args.log,args.captures)
