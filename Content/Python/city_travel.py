"""Read server routes, request a checked transfer and reopen the destination map."""
import unreal as u
import math,time,json
from pathlib import Path

maps={230:'Sandy/SouthernSanDoria',231:'Northern/NorthernSanDoria',100:'West/WestRonfaure'}
names={230:"Southern San d'Oria",231:"Northern San d'Oria",100:"West Ronfaure"}

root=Path(__file__).resolve().parents[2]
catalog=json.loads((root/'Content/Python/zones.json').read_text())
for ident,row in catalog.items():
    names.setdefault(int(ident),row['name'].replace('_',' '))

def available(zone):
    folder=root/'Saved/ZoneCache'/str(zone)
    return zone in maps or ((folder/'ready.json').is_file() and (folder/'City.obj').is_file())

class Travel:
    def __init__(self,folder):
        self.folder=folder
        self.zone=230
        self.requested=None
        self.arrival=None
        self.routes={}
        self.wait=0
        self.guide=-1
        self.notice=''
        self.until=0
        self.guide_until=0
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
                if available(int(a)): self.routes[int(b),int(a)]=(x*100,z*100,-y*100)

    def request(self,zone):
        if self.wait or self.requested: raise ValueError('Already travelling.')
        if zone not in names or not available(zone): raise ValueError('Zone terrain unavailable.')
        self.requested=zone

    def enter(self,city,pawn):
        if self.arrival is None: return
        x,y,z,r=self.arrival
        rot=u.Rotator(yaw=-r*360/256)
        if self.zone not in maps:
            from terrain import place
            if u.RillLogin.load_landscape(pawn,self.zone)<=0:
                u.log_error('Landscape missing or invalid '+str(self.zone))
                u.SystemLibrary.execute_console_command(city.world,'quit')
                return
            for actor in u.GameplayStatics.get_all_actors_of_class(city.world,u.StaticMeshActor):
                actor.set_actor_hidden_in_game(True)
                actor.set_actor_enable_collision(False)
            place(city.world,pawn,str(self.zone),(x,y,z))
            pawn.set_actor_rotation(rot,False)
        else:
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
        if not gates: gates=[(None,"No connecting gate",at)]
        nearest=min(gates,key=lambda g:math.dist(g[2],at))
        can_go=nearest[0] is not None and math.dist(nearest[2],at)<=975
        guides=gates+city.landmarks
        if 1 in pressed:
            self.guide=(self.guide+1)%len(guides)
            self.guide_until=time.monotonic()+12
        if self.guide>=len(guides): self.guide=0
        _,label,goal=guides[self.guide]
        angle=math.degrees(math.atan2(goal[1]-pos.y,goal[0]-pos.x))-pc.get_control_rotation().yaw
        direction=['ahead','ahead right','right','back right','behind','back left','left','ahead left'][round(angle/45)%8]
        hint=f'[G] {label}   {math.dist(goal,at)/100:.0f} m   {direction}'
        if nearest[0] is None: hint="Training travel    /zone <number>"
        if time.monotonic()>self.guide_until: hint=''
        if can_go: hint+=('     ' if hint else '')+'[F] Enter '+nearest[1]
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
                    self.guide=-1
                    self.guide_until=0
                    city.path=self.folder/('rill-npcs.tsv' if self.zone==230 else f'rill-npcs-{self.zone}.tsv')
                    city.slots.clear()
                    city.blends.clear()
                    city.appearance.clear()
                    city.locations.clear()
                    city.ground.clear()
                    city.enemies.clear()
                    city.assigned.clear()
                    city.used.clear()
                    city.landmarks=[]
                    talk.near={}
                    talk.target=None
                    world=city.world
                    u.RillLogin.field_effect('',0.,u.Vector(0,0,0),False)
                    city.combat=None
                    city.world=None
                    u.GameplayStatics.open_level(world,'/Game/'+maps.get(self.zone,maps[230]))
                    return True
                hint=row[2]
                self.notice,self.until=hint,time.monotonic()+3
            elif time.monotonic()>self.wait:
                self.wait=0
                hint='Travel timed out'
                self.notice,self.until=hint,time.monotonic()+3
        elif (self.requested or (0 in pressed and can_go)) and not talk.wait:
            talk.close()
            talk.seq+=1
            self.dest=self.requested or nearest[0]
            choice=300+self.dest if self.requested else self.dest
            self.requested=None
            self.wait=time.monotonic()+8
            u.log(f'RillTalk {talk.seq} 17719296 3 {choice}')
        u.RillLogin.message_line(1,hint)
        return bool(self.wait)
