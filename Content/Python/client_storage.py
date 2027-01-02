"""Two-pane storage browser. Each move is checked by the local map server."""
import time
import unreal as u
from menu_input import page_cursor
from item_help import details, flags, is_gear, short_name

LOCATIONS=(1,9,2,4,5,6,7,8,10,11,12,13,14,15,16)
RECYCLE=17

def read_storage(path,owner):
    if time.time()-path.stat().st_mtime>6: raise ValueError('Old storage data')
    lines=path.read_text().splitlines()
    sig,cid,frame=lines[0].split()
    if sig!='RILLBAG' or int(cid)!=owner or lines[-1]!='END '+frame: raise ValueError('Incomplete storage data')
    result={}
    for line in lines[1:-1]:
        bag,slot,item,qty=map(int,line.split())
        if not slot: result[bag]=(qty,[])
        else: result[bag][1].append((slot,item,qty))
    return result

class Storage:
    def __init__(self,index,title):
        self.index=index
        self.loc=RECYCLE if index is None else LOCATIONS[index]
        self.title=title
        self.side=1 if self.loc==RECYCLE else 0
        self.cursor=[0,0]
        self.intent=None
        self.next=0
        self.contents=(0,[])
        self.order=[[],[]]
        self.moving=None

    def tick(self,c,menu,p,key):
        now=c.clock
        if now>=self.next or key or menu.pending:
            self.next=now+.2
            try: self.contents=read_storage(menu.source.path.parent/'rill-storage.tsv',p.id).get(self.loc,(0,[]))
            except (OSError,ValueError,IndexError,KeyError): pass
        cap,items=self.contents
        bags=[items,[(it.slot,it.id,it.count) for it in p.inventory.values()]]
        for i,bag in enumerate(bags):
            current={row[0]:row for row in bag}
            order=self.order[i]=[slot for slot in self.order[i] if slot in current]
            order.extend(slot for slot in current if slot not in order)
            bags[i]=[current[slot] for slot in order]
        if self.moving and (self.moving[0]!=self.side or self.moving[1] not in bags[self.side]):
            self.moving=None
        if self.moving and key in ('Q','Switch','Left','Right'):
            self.moving=None
            if key=='Q': key=''
        if not self.intent and key=='Auto':
            self.moving=None
            bags[self.side].sort(key=lambda row:(row[1],row[0]))
            self.order[self.side]=[row[0] for row in bags[self.side]]
            self.cursor[self.side]=0
        if key=='Q':
            if not self.intent: return False
            self.intent=None
        if not self.intent:
            if key in ('Left','Right','Switch'): self.side=1-self.side
            if key in ('bagUp0','bagDown0','bagUp1','bagDown1'):
                new_side=int(key[-1])
                if new_side!=self.side: self.moving=None
                self.side=new_side
                key='PageUp' if key.startswith('bagUp') else 'PageDown'
            if key.startswith('bag') and len(key)==5 and key[3] in '01' and key[4].isdecimal():
                side=int(key[3])
                idx=self.cursor[side]//10*10+int(key[4])
                if idx<len(bags[side]):
                    if self.side==side and idx==self.cursor[side]: key='Enter'
                    if self.side!=side: self.moving=None
                    self.side=side
                    self.cursor[side]=idx
            side=self.side
            self.cursor[side]=page_cursor(self.cursor[side],len(bags[side]),key)
        side=self.side
        pos=self.cursor[side]
        selected=bags[side][pos] if pos<len(bags[side]) else None
        if key=='Manual' and selected and not self.intent:
            self.moving=(side,selected)
        if self.moving and selected and self.moving[0]==side and key in ('Enter','Apply'):
            bag=bags[side]
            bag.remove(self.moving[1])
            bag.insert(pos,self.moving[1])
            self.order[side]=[row[0] for row in bag]
            selected=self.moving[1]
            self.moving=None
            key=''
        info=[]
        action=''
        helptext='Bin items vanish on character reload. Switch to move items.' if self.loc==RECYCLE else 'Left / Right   Switch container'
        if selected:
            slot,item,qty=selected
            name=short_name(item,c.talk.item)
            info=details(item,p.inventory[slot] if side else None) or [name,*menu.source.properties(item),f'Quantity   {qty}']
            if self.loc in (1,2,4,9): helptext='View only outside the Mog House.'
            elif not cap: helptext='Container unavailable.'
            elif side and p.worn(p.inventory[slot]) is not None: helptext='Remove equipment first.'
            elif side and 8<=self.loc<=16 and not p.inventory[slot].mask: helptext='Wardrobes hold equipment only.'
            elif side and self.loc==RECYCLE and (qty>99 or len(items)>=cap): helptext='Stack too large.' if qty>99 else 'Recycle Bin full.'
            elif slot>99: helptext='Slot cannot be moved.'
            else:
                action='Store' if side else 'Retrieve'
                helptext='Move an item into storage.' if side else 'Move an item to your inventory.'
                intent=(side,slot,item,qty)
                if self.intent and self.intent!=intent:
                    self.intent=None
                    key=''
                if key in ('Enter','Apply'):
                    if self.intent==intent:
                        c.talk.seq+=1
                        menu.pending=c.talk.seq
                        menu.until=now+4
                        self.intent=None
                        recycle=side and self.loc==RECYCLE
                        op=20 if recycle else 7 if side else 8
                        u.log(f'RillTalk {menu.pending} 17719296 {op} {item*10000+(qty if recycle else self.loc)*100+slot}')
                    else: self.intent=intent
                if self.intent:
                    if side and self.loc==RECYCLE:
                        helptext=f'Recycle {qty} x {name}? Items left in the bin vanish on character reload. Enter to confirm, Q to cancel.'
                    else: helptext=f'{action} {name}? Enter to confirm the entire stack, Q to cancel.'
                    action='Confirm'
                elif side and self.loc==RECYCLE:
                    helptext='Move a stack to the Recycle Bin. Items left there vanish on character reload.'
        if self.moving:
            action='Move'
            helptext='Select a destination and press Enter. Q cancels.'
        if not action: self.intent=None
        if menu.pending: action='';helptext='Waiting for server...'
        elif menu.until>now and not self.intent: helptext=menu.notice
        labels=[]
        quantities=[]
        ids=[]
        for i,bag in enumerate(bags):
            first=self.cursor[i]//10*10
            for j in range(first,first+10):
                if j<len(bag):
                    _,item,qty=bag[j]
                    labels.append(short_name(item,c.talk.item))
                    quantities.append(str(qty) if qty>1 else '')
                    ids.append(item)
                else: labels.append('');ids.append(0);quantities.append('')
        title=self.title.replace('Mog Wardrobe','M.Ward.')
        pages=[v for i,bag in enumerate(bags) for v in (len(bag),self.cursor[i]//10*10)]
        ident=selected[1] if selected else 0
        pages.append(flags(ident) | (0x800 if is_gear(ident) else 0))
        panel=(title,'Storage',labels,10*side+pos%10 if selected else -1,info,f'{len(items)}/{cap}    {len(p.inventory)}/{p.capacity}',action,helptext,ids,pages,quantities,side)
        if panel!=menu.view:
            u.RillLogin.character_panel(*panel)
            menu.view=panel
        return True
