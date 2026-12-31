"""Nearby players, party members and the selected interaction partner."""
import textwrap
import unreal as u
from menu_input import clicked_row,page_cursor

class Peer:
    def __init__(self,folder):
        from pathlib import Path
        self.folder=Path(folder)
        self.name=None
        self.group={}
        self.seat=self.tax=0
        self.focus=-1
        self.can_trade=False
        self.party=None
        self.invite=0
        self.heard=0
        self.revision=None
        self.seen=None
        self.trade_rows=[]
        self.state=''
        self.next=0

    def poll(self,menu,p,now):
        if not p or now<self.next: return
        self.next=now+.12
        try:
            lines=(self.folder/'rill-group.tsv').read_text().splitlines()
            if lines and lines[-1]=='END':
                owner,seat,focus,tax=map(int,lines[0].split())
                rows=[line.split() for line in lines[1:-1]]
                if owner==p.id and all(len(r)==13 for r in rows):
                    self.group={int(r[0]):r for r in rows}
                    self.seat,self.focus,self.tax=seat,focus,tax
        except (OSError,ValueError): pass
        try:
            file=self.folder/'rill-peer.tsv'
            if not file.exists(): return
            row=file.read_text().split()
            if len(row)<25 or row[-1]!='END' or int(row[0])!=p.id: return
            self.name=None if row[2]=='-' else row[2]
            self.revision=int(row[1])
            self.offers=list(map(int,row[3:9]))
            self.position=list(map(float,row[11:15]))
            self.can_trade=row[15]=='1'
            self.yaw=int(row[16])*360/256
            invite=int(row[17])
            if invite and invite!=self.invite:
                menu.navigation.history=(menu.navigation.history+['Party invitation. Open M > Party.'])[-5:]
                menu.say_until=now+6
            self.invite=invite
            self.party=None if row[18]=='-' else (row[18],*map(int,row[19:23]))
            status=' '.join(row[23:-1])
            if status!=self.state and status in ('Completed','Review','Cancelled','Expired','Transfer failed','Changed or full'):
                menu.navigation.history=(menu.navigation.history+['Trade   '+status])[-5:]
                menu.say_until=now+6
            self.state=status
            seq=int(row[9])
            if seq and seq!=self.heard:
                who,encoded=row[10].split(':',1)
                msg=bytes.fromhex(encoded).decode()
                if msg.isprintable():
                    menu.navigation.history=(menu.navigation.history+textwrap.wrap(who+' : '+msg,62))[-5:]
                    menu.say_until=now+6
            self.heard=seq
        except (OSError,ValueError): pass

    def say(self,msg):
        if not self.name and not self.group and not msg.startswith('/l '): return
        temp=self.folder/'rill-say.tmp'
        temp.write_text(msg,encoding='utf8')
        temp.replace(self.folder/'rill-say.txt')

    def trade(self,menu,c,pc,p,key):
        if not self.name:
            menu.switch(None,pc)
            return True
        name=c.talk.item
        items=[it for it in p.inventory.values() if p.worn(it) is None]
        rows=['Confirm','Cancel']+[name(str(it.id))+' x'+str(it.count) for it in items]
        targets=['Confirm','Cancel']+[(it.slot,it.id,it.count) for it in items]
        if c.talk.near:
            npc_id=c.talk.target if c.talk.target in c.talk.near else next(iter(c.talk.near))
            rows.append('Talk to NPC')
            targets.append(('NPC',npc_id))
        if key.startswith('cmd'):
            menu.index,key=clicked_row(key,menu.index,len(rows))
        # Validate the row that was shown before clamping a shortened list.
        # Moving out of NPC range must never offer the last stack in the bag.
        if key=='Enter' and menu.view is not None:
            idx=menu.index
            if idx>=min(len(targets),len(self.trade_rows)) or targets[idx]!=self.trade_rows[idx]:
                key=''
        self.trade_rows=targets
        menu.index=page_cursor(menu.index,len(rows),key,arrows=True)
        i=menu.index
        if key in ('Q','M','Close'):
            if self.state=='Review':
                c.talk.seq+=1
                u.log(f'RillTalk {c.talk.seq} 17719296 15 0')
            menu.switch(None,pc)
            return True
        # Talking uses the nearby NPC list, independent of the player's
        # six-metre trading radius and offer revision.
        npc=rows[i]=='Talk to NPC'
        if key=='Enter' and npc:
            menu.switch(None,pc)
            c.talk.target=npc_id
            c.talk.send()
            return True
        offer=(self.name,self.revision,tuple(self.offers))
        if key=='Enter' and menu.view is not None and self.seen==offer and self.can_trade:
            if i<2: op,value=(14,self.revision) if i==0 else (15,0)
            else:
                item=items[i-2]
                op,value=13,item.id*100+item.slot
            c.talk.seq+=1
            menu.pending=c.talk.seq
            menu.until=c.clock+4
            u.log(f'RillTalk {menu.pending} 17719296 {op} {value}')
        self.seen=offer
        def summary(item,qty,ready):
            return (name(str(item))+' x'+str(qty) if item else 'Nothing')+('   OK' if ready else '')
        info=[p.name,summary(*self.offers[:3]),self.name,summary(*self.offers[3:]),self.state]
        start=i//10*10
        helptext='Select a stack to offer. Confirm accepts both sides, including gifts.'
        if npc: helptext='Open the nearby NPC interaction.'
        elif not self.can_trade: helptext='Move within 6 m to trade.'
        if menu.pending: helptext='Waiting for server...'
        elif c.clock<menu.until: helptext=menu.notice
        view=('Trade','Trade',rows[start:start+10],i-start,info,'','select',helptext,[],[],[],-1)
        if menu.view!=view:
            u.RillLogin.character_panel(*view)
            menu.view=view
        return True
