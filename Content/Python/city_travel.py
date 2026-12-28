"""Read server routes, request a checked transfer and reopen the destination map."""
import unreal as u
import math,time

maps={230:'Sandy/SouthernSanDoria',231:'Northern/NorthernSanDoria',100:'West/WestRonfaure'}
names={230:"Southern San d'Oria",231:"Northern San d'Oria",100:"West Ronfaure"}

class Travel:
    def __init__(self,folder):
        self.folder=folder
        self.zone=230
        self.arrival=None
        self.routes={}
        self.wait=0
        self.guide=0
        self.notice=''
        self.until=0
        self.keys=[]
        self.held=set()
        for k in ('F','G'):
            key=u.Key()
            key.import_text(k)
            self.keys.append(key)
        path=folder/'rill-zones.tsv'
        if path.exists():
            for line in path.read_text().splitlines():
                a,b,x,y,z,r=map(float,line.split())
                # Reverse route arrival marks the walkable approach to this gate.
                self.routes[int(b),int(a)]=(x*100,z*100,-y*100)

    def enter(self,city,pawn):
        if self.arrival is None: return
        x,y,z,r=self.arrival
        rot=u.Rotator(yaw=-r*360/256)
        pawn.set_actor_location_and_rotation(u.Vector(x*100,z*100,110-y*100),rot,False,True)
        u.GameplayStatics.get_player_controller(city.world,0).set_control_rotation(rot)
        u.log(f'RillArrival {self.zone} {x} {y} {z}')
        self.arrival=None

    def tick(self,city):
        pc=u.GameplayStatics.get_player_controller(city.world,0)
        pawn=u.GameplayStatics.get_player_pawn(city.world,0)
        if not pc or not pawn: return
        talk=city.talk
        down={i for i,k in enumerate(self.keys) if pc.is_input_key_down(k)}
        pressed=down-self.held
        self.held=down
        pos=pawn.get_actor_location()
        at=pos.x,pos.y,pos.z
        gates=[(b,names[b],point) for (a,b),point in self.routes.items() if a==self.zone]
        if not gates: return
        nearest=min(gates,key=lambda g:math.dist(g[2],at))
        can_go=math.dist(nearest[2],at)<=975
        guides=gates+city.landmarks
        if 1 in pressed: self.guide=(self.guide+1)%len(guides)
        self.guide%=len(guides)
        _,label,goal=guides[self.guide]
        angle=math.degrees(math.atan2(goal[1]-pos.y,goal[0]-pos.x))-pc.get_control_rotation().yaw
        direction=['ahead','ahead right','right','back right','behind','back left','left','ahead left'][round(angle/45)%8]
        hint=f'[G] {label}   {math.dist(goal,at)/100:.0f} m   {direction}'
        if can_go: hint+='     [F] Enter '+nearest[1]
        if time.monotonic()<self.until: hint=self.notice
        if self.wait:
            hint='Crossing the zone boundary...'
            try: row=talk.file.read_text().strip().split('\t')
            except OSError: row=[]
            if row[:2]==[str(talk.seq),'17719296'] and row[-1]=='END':
                self.wait=0
                if row[2]=='travel' and int(row[3])==self.dest:
                    self.zone=self.dest
                    self.arrival=tuple(map(float,row[4:8]))
                    self.guide=0
                    city.path=self.folder/('rill-npcs.tsv' if self.zone==230 else f'rill-npcs-{self.zone}.tsv')
                    city.slots.clear()
                    city.assigned.clear()
                    city.used.clear()
                    city.landmarks=[]
                    talk.near={}
                    talk.target=None
                    world=city.world
                    u.RillLogin.field_effect('',0.)
                    city.combat=None
                    city.world=None
                    u.GameplayStatics.open_level(world,'/Game/'+maps[self.zone])
                    return True
                hint=row[2]
                self.notice,self.until=hint,time.monotonic()+3
            elif time.monotonic()>self.wait:
                self.wait=0
                hint='Travel timed out'
                self.notice,self.until=hint,time.monotonic()+3
        elif 0 in pressed and can_go and not talk.wait:
            talk.close()
            talk.seq+=1
            self.dest=nearest[0]
            self.wait=time.monotonic()+8
            u.log(f'RillTalk {talk.seq} 17719296 3 {self.dest}')
        u.RillLogin.message_line(1,hint)
        return bool(self.wait)
