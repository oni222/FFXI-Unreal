"""Standalone city interaction panel. All transactions require a server reply."""
import unreal as u
import json, secrets, textwrap, time, os

class Talk:
    def __init__(self,path):
        self.file=path.with_name("rill.reply")
        self.data=json.loads(path.with_name("rill-dialog.json").read_text())
        self.seq=secrets.randbelow(500000000)+1
        self.target=None
        self.near={}
        self.keys={}
        self.held=set()
        self.test=os.getenv('RILL_TALK_TEST')=='1'
        for name in ("T","E","Q","Up","Down","Enter"):
            key=u.Key()
            key.import_text(name)
            self.keys[name]=key
        self.close()

    def close(self):
        self.wait=0
        self.menu=[]
        self.lines=[]
        self.index=0
        self.confirm=False
        self.quest=None
        self.turn=None

    def send(self,op=0):
        choice=self.index+1 if op==1 or self.turn else 0
        self.close()
        self.seq+=1
        self.wait=time.monotonic()+4
        u.log(f"RillTalk {self.seq} {self.target} {op} {choice}")

    def item(self,item):
        return self.data['items'].get(item,'Item '+item).replace('_',' ').title()

    def receive(self):
        if time.monotonic()>self.wait:
            self.close()
            self.lines=['No reply. Check your connection before trying again.']
            return
        try: row=self.file.read_text().strip().split('\t')
        except OSError: return
        if row[:2]!=[str(self.seq),str(self.target)] or row[-1]!='END': return
        self.close()
        kind=row[2]
        if kind=='shop':
            self.gil=row[3]
            self.greeting=self.data['text'].get(str(self.data['direct'].get(row[4])),'')
            self.menu=[f'{self.item(item)}    {price} gil' for item,price in (s.split(':') for s in row[5:-1])]
            return
        if kind=='turn':
            self.quest=row[3]
            self.lines=textwrap.wrap(row[4],64)
            self.turn=row[5]
        elif kind=='reward':
            rewards=[self.item(v[5:]) if v.startswith('item:') else v for v in row[4:-1] if v]
            self.lines=[row[3],*textwrap.wrap('  /  '.join(rewards),64)]
        elif kind=='Bought':
            self.lines=[f'Purchased {self.item(row[3])}.   Balance: {row[4]} gil']
        elif kind in ('quest','event','text'):
            if kind=='quest': self.quest=row[4]
            ids=[self.data['direct'].get(row[3],row[3])] if kind=='text' else self.data['events'].get(f'{self.target}:{row[3]}',[])
            words=' '.join(self.data['text'].get(str(i),'') for i in ids)
            if self.quest and row[3] in ('523','524'):
                for pair in ('Pieuje/Trion','Trion/Pieuje'):
                    words=words.replace('['+pair+']',pair.split('/')[int(row[5])])
            self.lines=textwrap.wrap(words,64) or ['This scene has no supported dialogue.']
            if os.getenv('RILL_TALK_TEST')=='1' and words:
                u.log(f'RillDisplayed {self.target} {row[3]}')
        else: self.lines=[kind]

    def tick(self,world):
        pc=u.GameplayStatics.get_player_controller(world,0)
        if not pc: return
        down={k for k,v in self.keys.items() if pc.is_input_key_down(v)}
        keys=down-self.held
        self.held=down
        if self.target not in self.near:
            self.close()
            self.target=next(iter(self.near),None)
        if not self.target: return
        if self.test:
            self.test=False
            u.SystemLibrary.execute_console_command(world,'Input.+key E')
        if self.wait: self.receive()
        elif 'T' in keys:
            ids=list(self.near)
            self.target=ids[(ids.index(self.target)+1)%len(ids)]
            self.close()
        elif 'Q' in keys: self.close()
        elif self.menu:
            if self.confirm:
                if 'Enter' in keys: self.send(1)
            elif 'E' in keys: self.confirm=True
            else: self.index=(self.index+int('Down' in keys)-int('Up' in keys))%len(self.menu)
        elif self.turn:
            if self.turn=='prince' and keys.intersection({'Up','Down'}):
                self.index=1-self.index
            elif 'Enter' in keys: self.send(2)
        elif self.lines:
            if 'E' in keys:
                if self.index+4<len(self.lines): self.index+=4
                elif not self.quest: self.close()
            elif 'Enter' in keys and self.quest and self.index+4>=len(self.lines): self.send(2)
        elif 'E' in keys: self.send()
        title=self.near[self.target].replace('_',' ')
        hint='[E] Talk     [T] Next target'
        body=[]
        if self.wait: hint='Waiting for AirSkyBoat...'
        elif self.menu:
            title+=f'     |     {self.gil} gil'
            start=self.index//6*6
            body=[('>  ' if i==self.index else '    ')+v for i,v in enumerate(self.menu) if start<=i<start+6]
            if self.greeting: body.insert(0,self.greeting)
            hint='[Up/Down] Select    [E] Buy one    [Q] Close'
            if self.confirm: hint='[Enter] Confirm purchase    [Q] Cancel'
        elif self.turn:
            title+='     |     '+self.quest
            body=self.lines.copy()
            hint='[Enter] Confirm handoff    [Q] Cancel'
            if self.turn=='prince':
                body.append('> Pieuje     Trion' if not self.index else '  Pieuje   > Trion')
                hint='[Up/Down] Choose    [Enter] Deliver    [Q] Cancel'
        elif self.lines:
            body=self.lines[self.index:self.index+4]
            hint='[E] Next    [Q] Close' if self.index+4<len(self.lines) else '[Q] Close'
            if self.quest:
                title+='     |     '+self.quest
                if self.index+4>=len(self.lines): hint='[Enter] Accept quest    [Q] Decline'
        if self.menu or self.lines or self.wait or self.turn:
            u.RillLogin.message_line(0,'\n'.join([title,*body,hint]))
