"""Keyboard and mouse character menus for the in-game Unreal viewport."""
import unreal as u
from character_state import LocalPlayer, ATTRIBUTES, SLOTS, JOBS

SIZE=10
GRID=[0,1,2,3,4,9,11,12,5,6,13,14,15,10,7,8]
PAGES=['Status|Equipment|Magic|Items|Synthesis|Abilities|Party|Trade|Search|Linkshell|Region Info|Mog House'.split('|'),
       'Missions|Quests|Key Items|View House|Bazaar|Macros|Config|Help Desk|Current Time|Communication|Shut Down|Log Out'.split('|')]
SUB={'Status':'Profile|Job Levels|Master Levels|Combat Skl.|Magic Skl.|Craft Skl.|Currencies|Currencies 2|Unity|Play Time|Merit Points|Job Points'.split('|'),
     'Missions':'Nations|Zilart|Promathia|Aht Urhgan|Altana|Adoulin|Add-ons'.split('|'),
     'View House':['Mog Safe','Mog Safe 2','Storage','Mog Locker','Mog Satchel','Mog Sack','Mog Case','Mog Wardrobe']+[f'Mog Wardrobe {i}' for i in range(2,9)]}
HELP={'Status':'View your character status.','Equipment':'Equip weapons and armor.','Items':'Select an item.',
      'Missions':'View list of current missions.','View House':'View storage options.',
      'Job Levels':'View current job levels.','Profile':'View your profile.','Currencies':'View current gil.',
      'Current Time':'View local time.','Shut Down':'Exit the game.'}

def sidebar(p,xp):
    h,mx,m,mm,t,_,exp,limit=p.vitals
    lines=['Status',p.name,f'Lv{p.level}  {JOBS[p.job]}']
    if p.sub: lines.append(f'Lv{p.sublevel}  {JOBS[p.sub]}')
    lines.extend([f'HP   {h}/{mx}',f'MP   {m}/{mm}',f'TP   {t}'])
    lines.extend(f'{k}       {v}' for k,v in zip(ATTRIBUTES[:7],p.attributes))
    lines+=['',f'Level {p.level}',f'EXP  {exp:,}',f'NEXT  {limit:,}'] if xp else ['', 'Current Gil',f'{p.gil:,} G']
    return chr(10).join(lines)

TABS=('Status','Inventory','Equipment')


class Menu:
    def __init__(self,folder):
        self.source=LocalPlayer(folder)
        self.player=self.tab=self.detail=self.confirm=self.view=self.hud=None
        self.page=self.storage_page=0
        import json
        try: self.snapshot=json.loads((self.source.path.parent/'rill-status.json').read_text())
        except (OSError,ValueError): self.snapshot={}
        self.index=self.poll=self.pending=self.until=0
        self.held=set()
        self.keys={}
        for k in ('M','I','K','P','Q','Up','Down','Left','Right','Enter'):
            key=u.Key()
            key.import_text(k)
            self.keys[k]=key

    def switch(self,tab,pc):
        if bool(tab)!=bool(self.tab):
            pc.set_ignore_move_input(bool(tab))
            pc.set_ignore_look_input(bool(tab))
        if not tab: u.RillLogin.dismiss()
        self.tab=tab
        self.until=0
        self.detail=self.confirm=self.view=None
        self.index=self.storage_page=0

    def entries_for_bag(self,p,name):
        return [(it.slot,name(str(it.id))+(f'  {it.count}' if it.count>1 else '')) for it in p.inventory.values()]

    def entries(self,p,name):
        if self.tab=='Inventory':
            return self.entries_for_bag(p,name)
        if self.detail is not None:
            return [(0,'Remove current item')] * int(self.detail in p.equipment) + [
                (it.slot,name(str(it.id))) for it in p.inventory.values()
                if self.detail in it.destinations() and p.worn(it) is None]
        return [(i,slot+'     '+(name(str(p.equipment[i][2])) if i in p.equipment else '-'))
                for i,slot in enumerate(SLOTS)]

    def describe(self,p,key,name):
        summary=[f'{p.gil:,} gil',f'Inventory   {len(p.inventory)} / {p.capacity}']
        if key is None: return ['No items available',*summary],''
        if self.tab=='Equipment' and self.detail is None:
            gear=p.equipment.get(key)
            stats=self.source.properties(gear[2]) if gear else []
            return [SLOTS[key],name(str(gear[2])) if gear else 'Empty',*stats,*summary],'Choose equipment'
        if not key:
            return [SLOTS[self.detail],name(str(p.equipment[self.detail][2]))],'Remove'
        it=p.inventory[key]
        info=[name(str(it.id)),f'Inventory slot {key}     Stack {it.count} / {it.stack}']
        info.extend(self.source.properties(it.id))
        if not it.mask: return info+summary,''
        info.append(f'Level {it.level}     '+', '.join(SLOTS[i] for i in it.destinations()))
        jobs=[JOBS[i] for i in range(1,len(JOBS)) if it.jobs & (1<<(i-1))]
        info.append('All jobs' if len(jobs)==len(JOBS)-1 else '  '.join(jobs))
        worn=p.worn(it)
        if worn is not None: return info+['Equipped   '+SLOTS[worn]],'Remove'
        if p.level<it.level or JOBS[p.job] not in jobs: return info+['Job or level requirement not met'],''
        return info,'Equip'

    def commands(self,p,pc,key,name):
        rows=PAGES[self.page] if self.tab=='Commands' else SUB[self.tab]
        if key in ('Left','Right') and self.tab=='Commands':
            self.page=1-self.page
            self.index=0
            rows=PAGES[self.page]
        if key.startswith('cmd'):
            self.index=int(key[3:])
            key='Enter'
        self.index=(self.index+(key=='Down')-(key=='Up'))%len(rows)
        chosen=rows[self.index]
        if key=='Enter':
            if chosen in ('Equipment','Items',*SUB):
                self.switch('Inventory' if chosen=='Items' else chosen,pc)
                return True
            if chosen=='Shut Down' and self.confirm:
                u.SystemLibrary.execute_console_command(pc,'quit')
                return True
            self.confirm=chosen=='Shut Down'
        elif key: self.confirm=None
        helptext=HELP.get(chosen,'Unavailable on this local client.')
        info=[]
        if chosen=='Profile':
            info=[p.title,*[f'{k}   {v}' for k,v in zip(ATTRIBUTES[7:],p.attributes[7:])]]
        snapshot=self.snapshot if self.snapshot.get('id')==p.id else {}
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
        if chosen=='Play Time' and snapshot:
            t=snapshot['time']
            info=[f'{t//3600} hours {t//60%60} minutes']
        if self.tab=='View House' and snapshot:
            loc=[1,9,2,4,5,6,7,8,*range(10,17)][self.index]
            contents=[f'{name(str(item))}   x{qty}' for bag,item,qty in snapshot['storage'] if bag==loc]
            pages=max(1,(len(contents)+9)//10)
            self.storage_page=(self.storage_page+(key=='Right')-(key=='Left'))%pages if key in ('Right','Left') else self.storage_page if not key else 0
            start=self.storage_page*10
            info=[f'{chosen}     {self.storage_page+1}/{pages}',*(contents[start:start+10] or ['Empty'])]
        if info and chosen!='Profile': helptext=chosen+'   /   Saved at login'
        if chosen=='Current Time':
            import time
            info=[time.strftime('%H:%M:%S local time')]
        if self.confirm: helptext='Press Enter again to quit or Q to cancel.'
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
            hud=(self.player.name,self.player.vitals) if self.player else ('',[])
            if hud!=self.hud:
                u.RillLogin.vitals(*hud)
                self.hud=hud
        p=self.player
        if self.pending:
            try: row=c.talk.file.read_text().strip().split('\t')
            except OSError: row=[]
            if row[:2]==[str(self.pending),'17719296'] and row[-1]=='END':
                self.notice=row[2]
                self.pending=0
                self.until=now+3
                self.poll=0
                self.detail=None
                self.index=self.dest if self.tab=='Equipment' else self.index
                u.log('RillGear '+self.notice)
            elif now>self.until:
                self.pending=0
                self.notice='No reply. Check current gear.'
                self.until=now+3
        if not self.tab and (c.talk.wait or c.travel.wait or (c.combat and c.combat.request)): return False
        if self.tab:
            click=list(u.RillLogin.consume())
            if click: key=click[0]
        if self.pending: key=''
        if key in ('Close','M') and self.tab:
            self.switch(None,pc)
            return True
        if key in ('I','K','P','M') or key in TABS:
            tab={'I':'Inventory','K':'Equipment','P':'Status','M':'Commands'}.get(key,key)
            c.talk.close()
            self.switch(tab,pc)
            key=''
        if not self.tab: return False
        if key=='Q':
            if self.confirm: self.confirm=None; key=''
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
        if self.tab in ('Commands',*SUB): return self.commands(p,pc,key,c.talk.item)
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
        entries=self.entries(p,name)
        if not self.confirm:
            count=max(1,len(entries))
            if key.isdecimal(): self.index=self.index//SIZE*SIZE+int(key)
            self.index=(self.index+{'Down':1,'Up':-1}.get(key,0))%count
            if key in ('Prev','Left','Next','Right'):
                page=(self.index//SIZE+(-1 if key in ('Prev','Left') else 1))%((count+SIZE-1)//SIZE)
                self.index=page*SIZE
        selected=entries[self.index][0] if entries and self.index<len(entries) else None
        info,action=self.describe(p,selected,name)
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
        else: helptext='Select an item.'
        if self.pending: helptext='Waiting for server...'
        elif self.confirm: helptext=info[0]+'   Enter to confirm, Q to cancel.'
        elif self.until>now: helptext=self.notice
        view=(sidebar(p,False),'Equipment' if self.tab=='Equipment' else 'Items',[text for _,text in shown],
              -1 if grid else self.index-start,info,footer,action if not self.pending else '',helptext,ids,worn,
              [SLOTS[i][:4] for i in GRID],focus)
        if self.view!=view:
            u.RillLogin.character_panel(*view)
            self.view=view
            u.log('RillPanel '+heading)
        return True
