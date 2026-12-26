"""Keyboard and mouse character menus for the in-game Unreal viewport."""
import unreal as u
from character_state import LocalPlayer, ATTRIBUTES, SLOTS, JOBS

SIZE=8
TABS=('Status','Inventory','Equipment')


class Menu:
    def __init__(self,folder):
        self.source=LocalPlayer(folder)
        self.player=self.tab=self.detail=self.confirm=self.view=self.hud=None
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
        self.index=0

    def entries(self,p,name):
        if self.tab=='Status':
            return [(i,f'{key}     {p.attributes[i]}') for i,key in enumerate(ATTRIBUTES)]
        if self.tab=='Inventory':
            return [(it.slot, ('* ' if p.worn(it) is not None else '')+name(str(it.id))+f'   x{it.count}')
                    for it in p.inventory.values()]
        if self.detail is not None:
            return [(0,'Remove current item')] * int(self.detail in p.equipment) + [
                (it.slot,name(str(it.id))) for it in p.inventory.values()
                if self.detail in it.destinations() and p.worn(it) is None]
        return [(i,slot+'     '+(name(str(p.equipment[i][2])) if i in p.equipment else '-'))
                for i,slot in enumerate(SLOTS)]

    def describe(self,p,key,name):
        summary=[f'{p.gil:,} gil',f'Inventory   {len(p.inventory)} / {p.capacity}']
        if self.tab=='Status':
            h,hmax,m,mmax,t,_,xp,limit=p.vitals
            return [p.title, f'HP   {h} / {hmax}     MP   {m} / {mmax}',f'TP   {t} / 3000',
                    f'Experience   {xp:,} / {limit:,}',f'Next level   {max(0,limit-xp):,} XP',*summary],''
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
            hud=(self.player.title,self.player.vitals) if self.player else ('',[])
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
            tab={'I':'Inventory','K':'Equipment','P':'Status','M':'Status'}.get(key,key)
            c.talk.close()
            self.switch(tab,pc)
            key=''
        if not self.tab: return False
        if key=='Q':
            if self.confirm: self.confirm=None
            elif self.detail is not None: self.index,self.detail=self.detail,None
            else:
                self.switch(None,pc)
                return True
        if not p:
            if self.view!='offline':
                u.RillLogin.character_panel('Waiting for AirSkyBoat',self.tab,[],-1,['Character unavailable'],'Press M to close','')
                self.view='offline'
            return True
        name=c.talk.item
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
        view=(p.title,heading,[text for _,text in entries[start:start+SIZE]],self.index-start,info,footer,action if not self.pending else '')
        if self.view!=view:
            u.RillLogin.character_panel(*view)
            self.view=view
            u.log('RillPanel '+heading)
        return True
