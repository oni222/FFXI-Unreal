"""Resolve chat commands only against actions available to this character."""
import re
import textwrap
import unreal as u

def resolve(line,p,data,city,peer):
    match=re.fullmatch(r'/(ma|ja|ws)\s+("[^"]+"|[^"<>]+?)(?:\s+<(me|t|p1)>)?',line,re.I)
    if not match or data.get('id')!=p.id:
        raise ValueError('Use /ma, /ja or /ws with an action name.')
    kind,title,target=match.groups()
    kind=kind.lower()
    target=(target or '').lower()
    name=title.strip('" ').replace(' ','_').lower()
    phase=None
    if kind=='ma':
        op=10
        for group,label,_,ident,mask in data.get('spells',[]):
            if label.lower()==name:
                phase='mb' if group=='2' else 'mw'
                break
        else: raise ValueError('Spell not learned.')
    elif kind=='ja':
        op=9
        levels={p.job:p.level,p.sub:p.sublevel}
        for job,level,label,_,ident,mask in data.get('abilities',[]):
            if label.lower()==name and levels.get(int(job),-1)>=int(level): break
        else: raise ValueError('Job ability unavailable.')
    else:
        op=12
        mask=4
        for _,_,label,_,_,ident in data.get('weapons',[]):
            if label.lower()==name and int(ident) in (p.weapon_skills or set()): break
        else: raise ValueError('Weapon skill unavailable.')
    if not target: target='me' if int(mask)&1 else 't'
    if target=='me' and int(mask)&1: tid=0
    elif target=='p1' and op==10 and int(mask)&2 and peer.party: tid=9999
    elif target=='t' and int(mask)&4 and city.combat and city.combat.target:
        tid=city.combat.target&4095
    else: raise ValueError('Select a valid target first.')
    return op,int(ident)*10000+tid,phase

def run(menu,city,p,line):
    msg=line
    menu.say_until=city.clock+6
    try:
        if line.lower().startswith('/zone '):
            if not re.fullmatch(r'[0-9]{1,3}',line[6:].strip()): raise ValueError('Use /zone followed by a zone number.')
            city.travel.request(int(line[6:]))
            return
        if line.lower().startswith(('/l ','/linkshell ')):
            shells=[int(row[2]) for row in menu.snapshot.get('shells',[]) if len(row)==3 and row[1]=='0']
            if not shells: raise ValueError('No active linkshell.')
            ident=menu.shell or shells[0]
            if ident not in shells: raise ValueError('Linkshell unavailable.')
            text=line.split(' ',1)[1].strip()
            if not text: return
            prefix=f'/l {ident} '
            text=text[:120-len(prefix)]
            menu.peer.say(prefix+text)
            menu.navigation.history=(menu.navigation.history+textwrap.wrap('<'+p.name+'> '+text,62))[-5:]
            return
        if line.lower().startswith(('/say ','/s ')):
            msg=line.split(' ',1)[1]
        elif line.startswith('/'):
            op,value,menu.phase=resolve(line,p,menu.snapshot,city,menu.peer)
            menu.effect_target=value%10000 if op==10 else 0
            city.talk.seq+=1
            menu.pending=city.talk.seq
            menu.until=city.clock+4
            u.log(f'RillTalk {menu.pending} 17719296 {op} {value}')
            return
        menu.peer.say(msg)
        msg=p.name+' : '+msg
    except ValueError as err: msg=str(err)
    except OSError: msg='Message could not be sent.'
    menu.navigation.history=(menu.navigation.history+textwrap.wrap(msg,62))[-5:]
