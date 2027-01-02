"""Keyboard and mouse character menus for the in-game Unreal viewport."""
import unreal as u
import json
from pathlib import Path
from character_state import LocalPlayer, ATTRIBUTES, SLOTS, JOBS
from menu_input import page_cursor, clicked_row
from client_commands import field_requirement
from item_help import details, flags, is_gear, short_name

SIZE=10
GRID=[0,1,2,3,4,9,11,12,5,6,13,14,15,10,7,8]
PAGES=['Status|Equipment|Magic|Items|Synthesis|Abilities|Party|Trade|Search|Linkshell|Region Info|Mog House'.split('|'),
       'Missions|Quests|Key Items|View House|Bazaar|Macros|Config|Help Desk|Current Time|Communication|Shut Down|Log Out'.split('|')]
SUB={'Linkshell':['Shells'],'Bazaar':['Items for Sale'],'Party':['Invite','Accept','Leave','Decline'],
     'Help Desk':['Controls','Communication','Battle','Synthesis Help'],
     'Search':['Nearby','Area','Zones'],
     'Macros':['F6','F7','F8','F9'],
     'Synthesis':['Recipes'],'Magic':['White Magic','Black Magic','Songs','Ninjutsu','Summoning','Blue Magic','Geomancy','Trust'],
     'Config':['Compass','NPC Names','Enemy Names'],
     'Quests':["San d'Oria","Bastok","Windurst","Jeuno","Other Areas","Outlands","Aht Urhgan","Crystal War","Abyssea","Adoulin","Coalition"],
     'Key Items':['Key Items'],
     'Abilities':['Job Abilities','Weapon Skills','Job Traits'],
     'Status':'Profile|Job Levels|Master Levels|Combat Skl.|Magic Skl.|Craft Skl.|Currencies|Currencies 2|Unity|Play Time|Merit Points|Job Points'.split('|'),
     'Missions':'Nations|Zilart|Promathia|Aht Urhgan|Altana|Adoulin|Add-ons'.split('|'),
     'View House':['Mog Safe','Mog Safe 2','Storage','Mog Locker','Mog Satchel','Mog Sack','Mog Case','Mog Wardrobe']+[f'Mog Wardrobe {i}' for i in range(2,9)]}
HELP={'Region Info':'Display the area map.','Quests':'View the quest log.','Key Items':'View your key items.','Abilities':'Display abilities and skills listed by type.','Status':'View your character status.','Equipment':'Equip weapons and armor.','Items':'Select an item.',
      'Missions':'View list of current missions.','View House':'View storage options.',
      'Job Levels':'View current job levels.','Profile':'View your profile.','Currencies':'View current gil.',
      'Current Time':'View local time.','Shut Down':'Exit the game.',
      'Magic':'Display spells listed by type.','Trust':'View your Trust spells.',
      'Synthesis':'Select a recipe from the materials you carry.',
      'Config':'Adjust your display settings.','Job Abilities':'Select a job ability.',
      'Weapon Skills':'Select a weapon skill.','Job Traits':'View your job traits.',
      'Combat Skl.':'View your combat skills.','Magic Skl.':'View your magic skills.',
      'Craft Skl.':'View your craft skills.','Currencies 2':'View additional currencies.',
      'Play Time':'View your total play time.','Merit Points':'View merit and limit points.',
      'Unity':'View your Unity Accolades.','Job Points':'View your current job points.',
      'Master Levels':'Master levels are unavailable on this server.',
      'Activate':'Calls forth your automaton.'}

def local_actions():
    saved=Path(__file__).resolve().parents[2]/'Saved'
    def table(name):
        try: return json.loads((saved/(name+'.json')).read_text(encoding='utf8'))
        except (OSError,ValueError): return {}
    descriptions={key.casefold():' '.join(text.split()) for key,text in table('AbilityHelp').items() if text}
    # Negative IDs are local 32px action cells, separate from the item IDs.
    icons={key.casefold():-(1+y//32*8+x//32) for key,(x,y) in table('ActionIcons').items()
           if 0<=x<256 and 0<=y<256 and x%32==0 and y%32==0}
    return descriptions,icons

ACTION_HELP,ACTION_ICONS=local_actions()

def house_help(container):
    if container.startswith('Mog Wardrobe '):
        ordinal=('second','third','fourth','fifth','sixth','seventh','eighth')[int(container[-1])-2]
        container=ordinal+' Mog Wardrobe'
    return 'Remove or store items in your '+container+'.'

def sidebar(p,xp):
    h,mx,m,mm,t,_,exp,limit=p.vitals
    lines=['Status',p.name,f'Lv{p.level}  {JOBS[p.job]}']
    if p.sub: lines.append(f'Lv{p.sublevel}  {JOBS[p.sub]}')
    lines.extend([f'HP   {h}/{mx}',f'MP   {m}/{mm}',f'TP   {t}'])
    lines.extend(f'{k}       {v}' for k,v in zip(ATTRIBUTES[:7],p.attributes))
    lines+=['',f'Level {p.level}',f'EXP  {exp:,}',f'NEXT  {limit:,}'] if xp else ['', 'Current Gil',f'{p.gil:,} G']
    return chr(10).join(lines)

TABS=('Status','Inventory','Equipment')
FIELD_TABS=('Target','Magic','Abilities')


class Menu:
    def __init__(self,folder):
        from client_navigation import Navigation
        from client_peer import Peer
        self.peer=Peer(folder)
        self.phase=None
        self.effect_target=0
        self.use_ally=False
        self.navigation=Navigation()
        self.source=LocalPlayer(folder)
        self.logout=False
        self.shortcuts=['Inventory','Equipment','Magic','Abilities']
        self.destinations=['Inventory','Equipment','Magic','Abilities','Synthesis','Map','Status','Search','View House']
        self.player=self.tab=self.detail=self.confirm=self.view=self.hud=None
        self.page=self.storage_page=0
        self.settings={k:True for k in SUB['Config']}
        self.order=[]
        self.say_until=0
        self.recipe_cache=None
        self.shell=None
        self.shopping=False
        self.moving=None
        import json
        try: self.snapshot=json.loads((self.source.path.parent/'rill-status.json').read_text())
        except (OSError,ValueError): self.snapshot={}
        self.index=self.poll=self.pending=self.until=0
        self.held=set()
        self.keys={}
        for k in ('Home','End','PageUp','PageDown','Delete','RightMouseButton','NumPadTwo','NumPadFour','NumPadSix','NumPadEight','F6','F7','F8','F9','V','N','M','I','K','P','Q','Up','Down','Left','Right','Enter'):
            key=u.Key()
            key.import_text(k)
            self.keys[k]=key

    def switch(self,tab,pc):
        # Unreal counts input locks. Change each one only when crossing its
        # boundary, including between a field panel and a blocking menu.
        moving=self.tab is None or self.tab in FIELD_TABS
        allow_move=tab is None or tab in FIELD_TABS
        if moving!=allow_move:
            pc.set_ignore_move_input(not allow_move)
        if bool(tab)!=bool(self.tab):
            pc.set_ignore_look_input(bool(tab))
        if not tab: u.RillLogin.dismiss()
        self.actions_list=None
        self.tab=tab
        self.moving=None
        if not self.pending: self.until=0
        self.detail=self.confirm=self.view=None
        self.index=self.storage_page=0

    def entries_for_bag(self,p,name):
        self.order=[k for k in self.order if k in p.inventory]
        self.order.extend(k for k in p.inventory if k not in self.order)
        return [(it.slot,short_name(it.id,name)+(f'  {it.count}' if it.count>1 else '')) for it in (p.inventory[k] for k in self.order)]

    def entries(self,p,name):
        if self.tab=='Inventory':
            return self.entries_for_bag(p,name)
        if self.detail is not None:
            return [(0,'Remove current item')] * int(self.detail in p.equipment) + [
                (it.slot,short_name(it.id,name)) for it in p.inventory.values()
                if self.detail in it.destinations() and p.worn(it) is None]
        return [(i,slot+'     '+(short_name(p.equipment[i][2],name) if i in p.equipment else '-'))
                for i,slot in enumerate(SLOTS)]

    def describe(self,p,key,name):
        summary=[f'{p.gil:,} gil',f'Inventory   {len(p.inventory)} / {p.capacity}']
        if key is None: return ['No items available',*summary],''
        if self.tab=='Equipment' and self.detail is None:
            gear=p.equipment.get(key)
            if gear:
                info=details(gear[2],p.inventory.get(gear[1]) if gear[0]==0 else None)
                if info: return info,'Choose equipment'
            stats=self.source.properties(gear[2]) if gear else []
            return [SLOTS[key],name(str(gear[2])) if gear else 'Empty',*stats,*summary],'Choose equipment'
        if not key:
            return [SLOTS[self.detail],short_name(p.equipment[self.detail][2],name)],'Remove'
        it=p.inventory[key]
        info=details(it.id,it)
        if not info:
            info=[short_name(it.id,name),f'Inventory slot {key}     Stack {it.count} / {it.stack}']
            info.extend(self.source.properties(it.id))
            if not it.mask: return info+summary,''
            info.append(f'Level {it.level}     '+', '.join(SLOTS[i] for i in it.destinations()))
            jobs=[JOBS[i] for i in range(1,len(JOBS)) if it.jobs & (1<<(i-1))]
            info.append('All jobs' if len(jobs)==len(JOBS)-1 else '  '.join(jobs))
        if not it.mask: return info,''
        worn=p.worn(it)
        if worn is not None: return info+['Equipped   '+SLOTS[worn]],'Remove'
        if p.level<it.level or not it.jobs & (1<<(p.job-1)): return info+['Job or level requirement not met'],''
        return info,'Equip'

    def actions(self,c,pc,key,p):
        op,options=self.actions_list
        if key in ('M','Close'):
            self.switch(None,pc)
            return True
        if key=='Q':
            self.storage_page=self.cursor//SIZE
            self.actions_list=None
            self.view=None
            return True
        if key.startswith('cmd'):
            self.cursor,key=clicked_row(key,self.cursor,len(options))
        ally_target=op in (9,10) and self.peer.party and options[self.cursor][2]&3==3
        self.cursor=page_cursor(self.cursor,len(options),key,arrows=not ally_target)
        label,ident,mask,info=options[self.cursor]
        enemy=mask&4 and not mask&1
        target=c.combat.target if enemy and c.combat else None
        description=ACTION_HELP.get(label.casefold(),HELP.get(label,'Enter to confirm '+label))
        helptext='Select an enemy with Tab first. '+description if enemy and not target else description
        verb='cast' if op==10 else 'use '+label
        if op in (9,10) and self.peer.party and mask&1 and mask&2:
            if ally_target and key in ('Left','Right'): self.use_ally=not self.use_ally
            if self.use_ally: target=9999
            helptext='Left or Right to select target. Enter to '+verb+' on '+(self.peer.party[0] if self.use_ally else p.name)
        blocked=field_requirement(op,c,p)
        if op in (9,10) and mask&2 and not mask&5:
            if self.peer.party:
                target=9999
                helptext='Enter to '+verb+' on '+self.peer.party[0]+'.'
            else: blocked=blocked or 'Select a party member first.'
        if blocked:
            info=[blocked,*info]
            if key=='Enter':
                self.notice=blocked
                self.until=c.clock+3
            if c.clock<self.until and self.notice==blocked: helptext=blocked
        if key=='Enter' and not blocked and not (enemy and not target):
            self.phase=('mb' if self.index==1 else 'mw') if op==10 else 'sh' if op==11 else None
            target_id=9999 if target==9999 else (target or 0)&4095
            self.effect_target=target_id if op in (9,10,12) else 0
            choice=ident if op==11 else ident*10000+target_id
            c.talk.seq+=1
            self.pending=c.talk.seq
            self.until=c.clock+4
            self.actions_list=None
            u.log(f'RillTalk {self.pending} 17719296 {op} {choice}')
            return True
        start=self.cursor//10*10
        rows=[v[0] for v in options[start:start+10]]
        icons=[ACTION_ICONS.get(name.casefold(),0) for name in rows] if op in (9,10) else []
        view=(sidebar(p,True),self.tab,rows,self.cursor-start,
              [label,*info], '', 'select', helptext,icons,[],[],-1)
        if self.view!=view:
            u.RillLogin.character_panel(*view)
            self.view=view
        return True

    def preview(self,chosen,contents,key,empty):
        pages=max(1,(len(contents)+SIZE-1)//SIZE)
        if key in ('Home','End','Left','Right','PageUp','PageDown'):
            self.storage_page=page_cursor(self.storage_page*SIZE,len(contents),key,arrows=True)//SIZE
        self.storage_page=min(self.storage_page,pages-1)
        start=self.storage_page*SIZE
        return [f'{chosen}     {self.storage_page+1}/{pages}',*(contents[start:start+SIZE] or [empty])]

    def commands(self,p,pc,key,name,c):
        rows=PAGES[self.page] if self.tab=='Commands' else SUB[self.tab]
        previous=self.index
        if key in ('Left','Right','PageUp','PageDown') and self.tab=='Commands':
            self.page=1-self.page
            self.index=0
            rows=PAGES[self.page]
        if key.startswith('cmd'):
            self.index,key=clicked_row(key,self.index,len(rows),paged=False)
        self.index=(self.index+(key=='Down')-(key=='Up'))%len(rows)
        if self.index!=previous: self.storage_page=0
        chosen=rows[self.index]
        if key=='Enter':
            if self.tab=='Search' and chosen=='Zones':
                from city_travel import names,available
                self.zone_list=sorted(k for k in names if available(k))
                self.switch('Zones',pc)
                if c.travel.zone in self.zone_list: self.index=self.zone_list.index(c.travel.zone)
                return True
            if self.tab=='View House':
                from client_storage import Storage
                self.storage=Storage(self.index,chosen)
                self.switch('Storage',pc)
                return True
            if chosen=='Mog House':
                self.switch('View House',pc)
                return True
            if self.tab=='Commands' and chosen in ('Equipment','Items',*SUB):
                self.switch('Inventory' if chosen=='Items' else chosen,pc)
                return True
            if chosen=='Log Out' and self.confirm==chosen:
                self.logout=True
                self.switch(None,pc)
                return True
            if chosen=='Shut Down' and self.confirm==chosen:
                u.SystemLibrary.execute_console_command(pc,'quit')
                return True
            self.confirm=chosen if chosen in ('Shut Down','Log Out') else None
        elif key: self.confirm=None
        helptext=HELP.get(chosen,'Select a menu option.')
        info=[]
        if chosen=='Party': helptext='Invite a nearby player or manage your party.'
        if chosen=='Mog House': helptext='View Mog House containers.'
        if chosen in ('Macros','Search','Help Desk'): helptext={'Macros':'Assign menu shortcuts to F6 through F9.','Search':'Find players and residents nearby.','Help Desk':'View controls and gameplay help.'}[chosen]
        if chosen=='Communication': helptext='Say something to a nearby player.'
        if chosen=='Trade': helptext='Trade with '+self.peer.name if self.peer.name else 'Open the nearby NPC interaction.' if c.talk.near else 'Move closer to a supported NPC.'
        if chosen=='Profile':
            info=[p.title,*[f'{k}   {v}' for k,v in zip(ATTRIBUTES[7:],p.attributes[7:])]]
        snapshot=self.snapshot if self.snapshot.get('id')==p.id else {}
        options=[]
        if self.tab=='Synthesis':
            from collections import Counter
            have=Counter()
            for item in p.inventory.values(): have[item.id]+=item.count
            cached=self.recipe_cache and self.recipe_cache[:2]==(p.id,have)
            if cached:
                options=self.recipe_cache[2]
            for ident,label,crystal,*ingredients in (() if cached else snapshot.get('recipes',[])):
                if not have[int(crystal)]: continue
                needs=Counter(int(i) for i in [crystal,*ingredients] if i!='0')
                if all(have[i]>=qty for i,qty in needs.items()):
                    options.append((label.replace('_',' ').title(),int(ident),0,
                                    [name(str(i))+' x'+str(qty) for i,qty in needs.items()]))
            self.recipe_cache=(p.id,have,options)
            info=self.preview('Recipes',[r[0] for r in options],key,'No matching materials')
        if chosen=='Job Levels':
            levels=snapshot.get('jobs',[])[:]
            if levels:
                levels[p.job-1]=p.level
                info=[f'{JOBS[i]}     {v}' for i,v in enumerate(levels,1) if v]
            else: info=[f'{JOBS[p.job]}     {p.level}']
        if chosen in ('Combat Skl.','Magic Skl.','Craft Skl.') and snapshot:
            skills=snapshot['skills']
            names={1:'Hand-to-Hand',2:'Dagger',3:'Sword',4:'Great Sword',5:'Axe',6:'Great Axe',7:'Scythe',8:'Polearm',9:'Katana',10:'Great Katana',11:'Club',12:'Staff',25:'Archery',26:'Marksmanship',27:'Throwing',28:'Guarding',29:'Evasion',30:'Shield',31:'Parrying'}
            if chosen=='Magic Skl.': names=dict(enumerate('Divine Healing Enhancing Enfeebling Elemental Dark Summoning Ninjutsu Singing String Wind Blue Geomancy Handbell'.split(),32))
            if chosen=='Craft Skl.': names=dict(enumerate('Fishing Woodworking Smithing Goldsmithing Clothcraft Leathercraft Bonecraft Alchemy Cooking Synergy'.split(),48))
            info=[f'{n}     {skills.get(str(i),0)//10}' for i,n in names.items()]
        if chosen=='Currencies':
            labels=["Conquest Points (San d'Oria)",'Conquest Points (Bastok)','Conquest Points (Windurst)',"Beastmen's Seals","Kindred's Seals","Kindred's Crests","High Kindred's Crests","Sacred Kindred's Crests"]
            info=[f'{n}     {v:,}' for n,v in zip(labels,snapshot.get('points',[]))]+[f'Gil     {p.gil:,}']
        if chosen=='Currencies 2' and snapshot:
            labels=['Fishing','Woodworking','Smithing','Goldsmithing','Clothcraft','Leathercraft','Bonecraft','Alchemy','Cooking','Allied Notes','Bayld']
            info=[f'{label}   {value:,}' for label,value in zip(labels,snapshot.get('extra',[]))]
        if chosen=='Merit Points':
            merits,limits=(snapshot.get('merit') or [(0,0)])[0]
            info=[f'Merit Points   {merits}',f'Limit Points   {limits:,}']
        if self.tab in ('Quests','Missions','Key Items','Magic','Abilities'):
            levels={p.job:p.level,p.sub:p.sublevel}
            if self.tab=='Quests':
                contents=snapshot.get('quests',{}).get(str(self.index),[])
            elif self.tab=='Missions':
                areas=[(0,1,2),(3,),(6,),(4,),(5,),(12,),(9,10,11,13)][self.index]
                contents=[line for i in areas for line in snapshot.get('missions',{}).get(str(i),[])]
            elif self.tab=='Key Items': contents=snapshot.get('keys',[])
            elif self.tab=='Magic':
                group=(6,2,1,4,5,3,7,8)[self.index]
                contents=[f"{label.replace('_',' ').title()}   {mp} MP" for kind,label,mp,*_ in snapshot.get('spells',[]) if int(kind)==group]
            elif chosen=='Job Traits':
                contents=list(dict.fromkeys(label.replace('_',' ').title() for job,level,label in snapshot.get('traits',[]) if levels.get(int(job),-1)>=int(level)))
            elif chosen=='Weapon Skills':
                contents=[]
                for skill,level,label,jobs,main,ident in snapshot.get('weapons',[]):
                    if p.weapon_skills is not None:
                        if int(ident) not in p.weapon_skills: continue
                        title=label.replace('_',' ').title()
                        contents.append(title)
                        options.append((title,int(ident),4,[f'TP {p.vitals[4]} / 1000']))
                        continue
                    if snapshot['skills'].get(skill,0)//10<int(level): continue
                    mask=bytes.fromhex(jobs)
                    if mask[p.job-1] or (p.sub and main=='0' and mask[p.sub-1]):
                        title=label.replace('_',' ').title()
                        contents.append(title)
                        if int(skill)==(c.wardrobe.skill or 1):
                            options.append((title,int(ident),4,[f'TP {p.vitals[4]} / 1000']))
            else:
                contents=[f"{label.replace('_',' ').title()}   {int(sec)//60}:{int(sec)%60:02}" for job,lvl,label,sec,*_ in snapshot.get('abilities',[]) if levels.get(int(job),-1)>=int(lvl)]
            if self.tab=='Magic':
                options=[(label.replace('_',' ').title(),int(ident),int(mask),[mp+' MP']) for kind,label,mp,ident,mask in snapshot.get('spells',[]) if int(kind)==group]
            elif chosen=='Job Abilities':
                options=[(label.replace('_',' ').title(),int(ident),int(mask),['Recast '+sec+'s']) for job,lvl,label,sec,ident,mask in snapshot.get('abilities',[]) if levels.get(int(job),-1)>=int(lvl)]
            info=self.preview(chosen,contents,key,'None')
        if chosen=='Play Time' and snapshot:
            t=snapshot['time']
            info=[f'{t//3600} hours {t//60%60} minutes']
        if self.tab=='View House' and snapshot:
            loc=[1,9,2,4,5,6,7,8,*range(10,17)][self.index]
            contents=[f'{name(str(item))}   x{qty}' for bag,item,qty in snapshot['storage'] if bag==loc]
            info=self.preview(chosen,contents,key,'Empty')
        if chosen=='Job Points':
            cp,jp,spent=next((r[1:] for r in snapshot.get('jobpoints',[]) if r[0]==p.job),(0,0,0))
            info=[JOBS[p.job],f'Capacity Points   {cp}',f'Job Points   {jp}',f'Spent   {spent}']
        if chosen=='Unity':
            info=['Unity Accolades   '+str((snapshot.get('unity') or [[0]])[0][0])]
        if chosen=='Master Levels':
            info=['Master levels unavailable','on this server.']
        if chosen=='Linkshell': helptext='View your linkshells.'
        if chosen=='Bazaar': helptext='Set prices or buy from a nearby seller.'
        if self.tab=='Linkshell':
            shells=snapshot.get('shells',[])
            self.storage_page=(self.storage_page+(key=='Right')-(key=='Left'))%max(1,len(shells))
            info=['No linkshells.']
            if shells:
                shell,broken,ident=shells[self.storage_page]
                info=[shell,'Broken' if broken=='1' else 'Enter to send a message','Left / Right changes shell']
                if key=='Enter' and broken=='0':
                    self.shell=int(ident)
                    self.switch('Chat',pc)
                    u.RillLogin.say_input('',shell+'   /   Linkshell')
                    return True
        if self.tab=='View House': helptext=house_help(chosen)
        elif self.tab=='Linkshell': helptext='Left or Right changes linkshell. Enter sends a message.' if shells else 'No linkshells.'
        elif self.tab in ('Quests','Missions','Key Items'): helptext=chosen+'   /   Left and Right turn pages.'
        elif self.tab=='Magic': helptext='No spells learned in this category.'
        elif self.tab=='Synthesis': helptext='No recipes available with the materials you carry.'
        if self.tab=='Party':
            info=[p.name,f'HP   {p.vitals[0]} / {p.vitals[1]}']
            group=self.peer.group
            targets=sorted(group)
            helptext='Left or Right selects a player. Invite within 20 m in the same field.'
            if targets and key in ('Left','Right') and not self.pending:
                index=targets.index(self.peer.focus) if self.peer.focus in targets else 0
                target=targets[(index+(1 if key=='Right' else -1))%len(targets)]
                c.talk.seq+=1
                self.pending=c.talk.seq
                self.until=c.clock+4
                u.log(f'RillTalk {self.pending} 17719296 19 {target}')
            for slot,r in group.items():
                marker='> ' if slot==self.peer.focus else '  '
                info.append(marker+r[1]+(f'  HP {r[4]}  MP {r[6]}  TP {r[7]}' if r[2]=='1' else '  Nearby'))
            if self.peer.invite: helptext='Accept or decline the invitation from '+(self.peer.name or 'another player')+'.'
            blocked=field_requirement(16,c,p) if chosen in ('Invite','Accept') else ''
            if blocked: helptext=blocked
            if key=='Enter' and not blocked:
                c.talk.seq+=1
                self.pending=c.talk.seq
                self.until=c.clock+4
                u.log(f'RillTalk {self.pending} 17719296 16 {self.index}')
        if self.tab=='Help Desk':
            info=[['M   Main menu    Left / Right   Change page','I   Items    K   Equipment','N   Map    V   Commands','Q   Back    F   Zone gate','Page Up / Down   Turn list pages','Search > Zones   Choose a destination'],
                  ['V > Chat   Say within 20 m','T   Next NPC    E   Talk','Trade within 6 m','Review both sides before confirming.'],
                  ['Tab   Target    Z   Engage','V > Abilities > Weapon Skills','Engage and build 1000 TP.','V > Magic   Cast a learned spell.'],
                  ['Carry a crystal and materials.','M > Synthesis > Recipes','Enter uses the selected recipe.','Materials may be lost.']][self.index]
            helptext='Select a help topic.'
        if self.tab=='Search':
            from city_travel import names
            info=[names[c.travel.zone],p.title]
            info.extend([f'{r[2]}   {r[0]**.5/100:.0f} m' for r in c.radar
                         if self.index or (r[1]<0 and r[0]<=2000**2)][:8])
            helptext=['Players within Say range.','Nearby players, residents and enemies.',
                      'Browse installed training zones and request a transfer.'][self.index]
        if self.tab=='Macros':
            j=self.index
            if key in ('Left','Right'):
                idx=self.destinations.index(self.shortcuts[j]) if self.shortcuts[j] in self.destinations else 0
                self.shortcuts[j]=self.destinations[(idx+(1 if key=='Right' else -1))%len(self.destinations)]
            if key=='Enter':
                self.switch('Macro Edit',pc)
                self.edit_slot=j
                u.RillLogin.say_input(self.shortcuts[j] if self.shortcuts[j].startswith('/') else '', 'Macro   /ma, /ja, /ws or /say')
                return True
            info=[f'{k}   {v}' for k,v in zip(rows,self.shortcuts)]
            helptext='Left or Right sets a shortcut. Enter edits a command for this session.'
        if self.tab=='Config':
            if key=='Enter': self.settings[chosen]=not self.settings[chosen]
            info=[f"{k}    {'On' if v else 'Off'}" for k,v in self.settings.items()]
            helptext='Enter to toggle '+chosen+' for this session.'
        if chosen=='Current Time':
            import time
            info=[time.strftime('%H:%M:%S local time')]
        if options:
            op={'Magic':10,'Abilities':12 if chosen=='Weapon Skills' else 9,'Synthesis':11}[self.tab]
            blocked=field_requirement(op,c,p)
            helptext='Enter to browse. '+blocked if blocked else 'Enter to select an action. Page Up and Page Down turn list pages.'
            if key=='Enter':
                self.actions_list=(op,options)
                self.use_ally=False
                self.cursor=min(self.storage_page*SIZE,len(options)-1)
                return self.actions(c,pc,'',p)
        if chosen=='Log Out': helptext='Return to character selection.'
        if self.pending: helptext='Waiting for server...'
        elif c.clock<self.until: helptext=self.notice
        if self.confirm: helptext='Press Enter again to '+chosen.lower()+' or Q to cancel.'
        view=(sidebar(p,True),self.tab,rows,self.index,info,'','',helptext,[],[],[], -1)
        if view!=self.view:
            u.RillLogin.character_panel(*view)
            self.view=view
        return True

    def tick(self,c):
        pc=u.GameplayStatics.get_player_controller(c.world,0)
        if not pc: return False
        now=c.clock
        down={k for k,v in self.keys.items() if pc.is_input_key_down(v)}
        pressed,self.held=down-self.held,down
        key=next((k for k in self.keys if k in pressed),'')
        if now>=self.poll:
            self.poll=now+.2
            try: self.player=self.source.read()
            except ValueError: pass
            except OSError: self.player=None
            allies=[r for r in self.peer.group.values() if r[2]=='1']
            hud=(self.player.name,self.player.vitals,[r[1] for r in allies],
                 [int(v) for r in allies for v in r[4:6]]) if self.player else ('',[],[],[])
            if hud!=self.hud:
                u.RillLogin.vitals(*hud)
                self.hud=hud
        p=self.player
        self.peer.poll(self,p,now)
        if self.pending:
            try: row=c.talk.file.read_text().strip().split('\t')
            except OSError: row=[]
            if row[:2]==[str(self.pending),'17719296'] and row[-1]=='END':
                self.notice=row[2]
                self.say_until=now+5
                if self.phase and c.combat and self.notice.startswith(('Casting started','Synthesis resolved')):
                    c.combat.play_field('sf' if 'Crystal lost' in self.notice else self.phase,c.clock,self.effect_target)
                elif c.combat and self.notice in ('Weapon skill started','Ability started'):
                    c.combat.play_burst(c,self.notice=='Weapon skill started',self.effect_target)
                self.phase=None
                self.effect_target=0
                self.pending=0
                self.until=now+3
                self.poll=0
                self.detail=None
                self.index=self.dest if self.tab=='Equipment' else self.index
                if self.tab in ('Synthesis','Magic','Abilities',None):
                    self.navigation.history=(self.navigation.history+[self.notice])[-5:]
                u.log('RillGear '+self.notice)
            elif now>self.until:
                self.pending=0
                self.phase=None
                self.effect_target=0
                self.notice='No reply. Check current items.'
                self.until=now+3
        if not self.tab and (c.talk.wait or c.travel.wait or (c.combat and c.combat.request)): return False
        if self.tab:
            click=list(u.RillLogin.consume())
            if click: key=click[0]
            if key=='RightMouseButton' and self.tab in ('Inventory','Storage','View House'): key='Q'
        if self.tab=='Set Price':
            from client_market import price
            return price(self,c,pc,p,click)
        if self.tab=='Macro Edit':
            if click:
                self.switch('Macros',pc)
                self.index=self.edit_slot
                if click[0]=='say' and len(click)>1:
                    line=click[1].strip()
                    if line.isprintable() and line.lower().startswith(('/ma ','/ja ','/ws ','/say ')):
                        self.shortcuts[self.index]=line
                    elif line:
                        self.notice='Use /ma, /ja, /ws or /say.'
                        self.until=now+3
            return True
        if self.tab=='Chat':
            if click:
                if click[0]=='say' and len(click)>1 and p:
                    msg=''.join(ch for ch in click[1] if ch.isprintable()).strip()
                    if msg:
                        from client_commands import run
                        run(self,c,p,('/l '+msg) if self.shell else msg)
                self.shell=None
                self.switch(None,pc)
            return True
        if self.pending: key=''
        if self.tab=='Trade' and p: return self.peer.trade(self,c,pc,p,key)
        if self.tab and self.actions_list and p:
            self.navigation.update(c,pc,self,'')
            return self.actions(c,pc,key,p)
        if self.tab=='Commands' and (key=='Enter' or key.startswith('cmd')):
            if key.startswith('cmd'):
                self.index,key=clicked_row(key,self.index,len(PAGES[self.page]),paged=False)
            choice=PAGES[self.page][self.index] if key else None
            if choice=='Communication':
                self.switch('Chat',pc)
                u.RillLogin.say_input('','Say   /   Enter to send')
                return True
            if choice=='Trade' and self.peer.name:
                self.switch('Trade',pc)
                return True
            if choice=='Trade' and c.talk.near:
                self.switch(None,pc)
                if c.talk.target not in c.talk.near: c.talk.target=next(iter(c.talk.near))
                c.talk.send()
                return True
        if key in ('F6','F7','F8','F9'):
            c.talk.close()
            action=self.shortcuts[int(key[1])-6]
            if action.startswith('/') and p:
                from client_commands import run
                self.switch(None,pc)
                run(self,c,p,action)
                return True
            self.switch(action,pc)
            key=''
        if key=='V':
            c.talk.close()
            self.switch(None if self.tab=='Target' else 'Target',pc)
            key=''
        if self.tab=='Target' and key=='Q':
            self.switch(None,pc)
            return True
        if key=='N' or (key=='Enter' and self.tab=='Commands' and PAGES[self.page][self.index]=='Region Info'):
            c.talk.close()
            self.switch(None if self.tab=='Map' else 'Map',pc)
            key=''
        if self.tab=='Map' and key in ('Q','Close','M'):
            self.switch(None,pc)
            key=''
        if key in ('I','K','P') and self.tab=='Map': self.switch(None,pc)
        self.navigation.update(c,pc,self,key)
        if self.tab=='Map': return True
        if key in ('Close','M') and self.tab:
            self.switch(None,pc)
            return True
        if key in ('I','K','P','M') or key in TABS:
            tab={'I':'Inventory','K':'Equipment','P':'Status','M':'Commands'}.get(key,key)
            c.talk.close()
            self.switch(tab,pc)
            key=''
        if not self.tab: return False
        if self.tab=='Inventory' and key in ('Recycle','Delete') and not self.confirm and self.moving is None:
            from client_storage import Storage
            self.storage=Storage(None,'Recycle Bin')
            self.storage.order[1]=list(self.order)
            self.storage.cursor[1]=self.index
            self.switch('Storage',pc)
            key=''
        if self.tab=='Storage':
            if p and self.storage.tick(c,self,p,key): return True
            if self.storage.index is None:
                self.switch('Inventory',pc)
                self.index=self.storage.cursor[1]
                self.order=self.storage.order[1]
            else:
                self.switch('View House',pc)
                self.index=self.storage.index
            key=''
        if self.tab=='Zones':
            from city_travel import names
            if key=='Q':
                if self.confirm: self.confirm=None
                else:
                    self.switch('Search',pc)
                    self.index=2
                return True
            previous=self.index
            if key.startswith('cmd'):
                self.index,key=clicked_row(key,self.index,len(self.zone_list))
            self.index=page_cursor(self.index,len(self.zone_list),key,arrows=True)
            if self.index!=previous: self.confirm=None
            dest=self.zone_list[self.index]
            if key=='Enter' and dest!=c.travel.zone:
                if self.confirm==dest:
                    try: c.travel.request(dest)
                    except ValueError as error:
                        self.confirm=None
                        self.notice=str(error)
                        self.until=now+3
                    else:
                        self.switch(None,pc)
                        return True
                else: self.confirm=dest
            start=self.index//10*10
            rows=[f'{n:03}  {names[n]}' for n in self.zone_list[start:start+10]]
            helptext='Enter again to transfer. Q cancels.' if self.confirm else 'Left and right turn pages. Enter selects a zone.'
            if not self.confirm and self.until>now: helptext=self.notice
            panel=('', 'Zones',rows,self.index-start,[names[dest],f'{self.index+1} / {len(self.zone_list)}'],
                   '', 'select',helptext,[],[],[],-1)
            if self.view!=panel:
                u.RillLogin.character_panel(*panel)
                self.view=panel
            return True
        if key=='Q' and self.tab=='Bazaar' and self.confirm:
            self.confirm=None
            key=''
        if key=='Q':
            if self.moving is not None: self.moving=None; key=''
            elif self.confirm: self.confirm=None; key=''
            elif self.detail is not None: self.index,self.detail=self.detail,None
            elif self.tab!='Commands':
                prev='Items' if self.tab=='Inventory' else self.tab
                self.switch('Commands',pc)
                self.page=int(prev in PAGES[1])
                self.index=PAGES[self.page].index(prev)
            else:
                self.switch(None,pc)
                return True
        if not p:
            if self.view!='offline':
                u.RillLogin.character_panel('Waiting for AirSkyBoat',self.tab,[],-1,['Character unavailable'],'Press M to close','','Waiting for AirSkyBoat',[],[],[],-1)
                self.view='offline'
            return True
        if self.tab=='Bazaar':
            from client_market import show
            return show(self,c,pc,p,key)
        if self.tab=='Target':
            rows=['Chat','Magic','Abilities','Trust','Items','Trade','Check']
            if c.combat and c.combat.target:
                rows.insert(0,'Disengage' if c.combat.active else 'Attack')
            if key.startswith('cmd'):
                self.index,key=clicked_row(key,self.index,len(rows),paged=False)
            self.index=(self.index+(key=='Down')-(key=='Up'))%len(rows)
            chosen=rows[self.index]
            if key=='Enter':
                if chosen in ('Attack','Disengage'):
                    c.combat.menu_action=(chosen,c.combat.target)
                    self.switch(None,pc)
                    return True
                if chosen=='Trust':
                    self.switch('Magic',pc)
                    self.index=SUB['Magic'].index('Trust')
                    return True
                if chosen=='Chat':
                    self.switch('Chat',pc)
                    u.RillLogin.say_input('','Say   /   Enter to send')
                    return True
                if chosen=='Trade' and self.peer.name:
                    self.switch('Trade',pc)
                    return True
                if chosen=='Trade' and c.talk.near:
                    self.switch(None,pc)
                    if c.talk.target not in c.talk.near: c.talk.target=next(iter(c.talk.near))
                    c.talk.send()
                    return True
                if chosen in ('Check','Items','Abilities','Magic'):
                    self.switch({'Check':'Status','Items':'Inventory','Abilities':'Abilities','Magic':'Magic'}[chosen],pc)
                    return True
            helptext={'Check':'View character information.','Attack':'Attack selected enemy.','Disengage':'Stop attacking.'}.get(chosen,HELP.get(chosen,''))
            if chosen=='Chat': helptext='Say something to a nearby player.'
            if chosen=='Trade': helptext='Trade with '+self.peer.name if self.peer.name else 'Open the nearby NPC interaction.' if c.talk.near else 'Move closer to a supported NPC.'
            panel=('Commands','Target',rows,self.index,[],'','',helptext,[],[],[],-1)
            if panel!=self.view:
                u.RillLogin.character_panel(*panel)
                self.view=panel
            return True
        if self.tab in ('Commands',*SUB): return self.commands(p,pc,key,c.talk.item,c)
        name=c.talk.item
        if key.startswith('slot') and not self.confirm:
            self.index=GRID[int(key[4:])]
            self.detail=None
            key='Enter'
        grid=self.tab=='Equipment' and self.detail is None
        if grid and key.isdecimal() and not self.confirm:
            self.switch('Inventory',pc)
            grid=False
        if grid and not self.confirm:
            pos=GRID.index(self.index)
            self.index=GRID[((pos//4+(key=='Down')-(key=='Up'))%4)*4+(pos%4+(key=='Right')-(key=='Left'))%4]
            if key in ('Up','Down','Left','Right') or key.isdecimal(): key=''
        if self.tab=='Inventory' and not self.confirm:
            if key=='Auto':
                self.order=sorted(p.inventory,key=lambda k:(p.inventory[k].id,k))
                self.index=0
                self.moving=None
            elif key=='Manual' and self.index<len(self.order):
                self.moving=self.order[self.index]
        entries=self.entries(p,name)
        if not self.confirm:
            count=max(1,len(entries))
            if key.isdecimal():
                choice=self.index//SIZE*SIZE+int(key)
                if choice<len(entries): self.index=choice
            if not grid: self.index=page_cursor(self.index,count,key)
            if key in ('Prev','Left','Next','Right'):
                page=(self.index//SIZE+(-1 if key in ('Prev','Left') else 1))%((count+SIZE-1)//SIZE)
                self.index=page*SIZE
        selected=entries[self.index][0] if entries and self.index<len(entries) else None
        if self.moving is not None:
            if self.moving not in self.order: self.moving=None
            elif key in ('Apply','Enter') and selected is not None:
                self.order.remove(self.moving)
                self.order.insert(self.index,self.moving)
                selected=self.moving
                self.moving=None
                entries=self.entries(p,name)
                key=''
        info,action=self.describe(p,selected,name)
        if self.moving is not None: action='Move'
        if self.confirm:
            dest,src,ident,options=self.confirm
            if key in ('Left','Right','Prev','Next'):
                dest=options[(options.index(dest)+(1 if key in ('Right','Next') else -1))%len(options)]
                self.confirm=(dest,src,ident,options)
            if key in ('Enter','Apply'):
                c.talk.seq+=1
                self.dest=dest
                self.pending=c.talk.seq
                self.until=now+4
                u.log(self.source.command(self.pending,dest,src,ident))
                self.confirm=None
            else:
                info=['Equip item?' if src else 'Remove item?',name(str(ident)),SLOTS[dest]]
                info.extend(self.source.properties(ident))
                if len(options)>1: info.append('Left / Right   Change slot')
                if src and dest in p.equipment:
                    current=p.equipment[dest][2]
                    info.append('Replaces '+name(str(current)))
                    info.extend(self.source.properties(current))
                action='Confirm'
        elif key in ('Apply','Enter') and action:
            if action=='Choose equipment':
                self.detail,self.index=selected,0
                return True
            if action=='Remove':
                dest=self.detail if self.detail is not None else p.worn(p.inventory[selected])
                self.confirm=(dest,0,p.equipment[dest][2],[dest])
            else:
                it=p.inventory[selected]
                options=it.destinations() if self.detail is None else [self.detail]
                dest=next((i for i in options if i not in p.equipment),options[0])
                self.confirm=(dest,it.slot,it.id,options)
            return True
        start=self.index//SIZE*SIZE
        heading=self.tab+('   /   '+SLOTS[self.detail] if self.detail is not None else '')
        heading+=f'      {self.index+1 if entries else 0} of {len(entries)}'
        footer='Waiting for server...' if self.pending else self.notice if self.until>now else f'{p.gil:,} gil     Bag {len(p.inventory)} / {p.capacity}'
        worn=[p.equipment.get(slot,(0,0,0))[2] for slot in GRID]
        focus=GRID.index(self.index if grid else self.detail) if self.tab=='Equipment' else -1
        shown=list(self.entries_for_bag(p,name))[:9] if grid else entries[start:start+SIZE]
        ids=[p.inventory[k].id if k else 0 for k,_ in shown]
        if self.tab=='Equipment':
            footer=f'Attack {p.attributes[7]}    Defense {p.attributes[8]}'
            helptext=SLOTS[GRID[focus]] if focus else 'Main Weapon (Single-handed, two-handed, and hand-to-hand weapons)'
        else: helptext='Select a destination, then confirm to move.' if self.moving is not None else 'Select an item.'
        if self.pending: helptext='Waiting for server...'
        elif self.confirm: helptext=info[0]+'   Enter to confirm, Q to cancel.'
        elif self.until>now: helptext=self.notice
        title=sidebar(p,False) if self.tab=='Equipment' else f'{len(p.inventory)}/{p.capacity}'
        quantities=[str(p.inventory[k].count) if k and p.inventory[k].count>1 else '' for k,_ in shown]
        if self.tab=='Inventory':
            ident=ids[self.index-start] if ids else 0
            worn=[len(entries),start,flags(ident) | (0x800 if is_gear(ident) else 0)]
        view=(title,'Equipment' if self.tab=='Equipment' else 'Items',[short_name(p.inventory[k].id,name) if self.tab=='Inventory' else text for k,text in shown],
              -1 if grid else self.index-start,info,footer,action if not self.pending else '',helptext,ids,worn,
              [SLOTS[i][:4] for i in GRID] if self.tab=='Equipment' else quantities,focus)
        if self.view!=view:
            u.RillLogin.character_panel(*view)
            self.view=view
            u.log('RillPanel '+heading)
        return True
