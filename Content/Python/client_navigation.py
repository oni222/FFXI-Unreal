"""Map texture coordinates are measured in pixels from the top left of each 512px page."""
import math,time
import unreal as u
from city_travel import names

# 32 pixels per grid square. Town squares span 40 world units and field
# squares span 160. Origins align the gates, guild entrances and outpost.
def calibration(square,world,pixel):
    scale=32/square
    return pixel[0]-world[0]*scale,pixel[1]+world[1]*scale,scale

# Anchor points are in server metres and in the unscaled DAT map, respectively.
# South auction counter row, North parade ground and West outpost flag.
PROJECTION={
    230:calibration(40,(0,-40),(288,304)),
    231:calibration(40,(0,40),(304,272)),
    100:calibration(160,(-450.571,-219.970),(220.5,292.5)),
}
OPTIONS=['Markers','Wide Scan','Change Map']

def project(zone,x,y):
    left,top,scale=PROJECTION[zone]
    return left+x*scale/100,top-y*scale/100

def radar_offset(dx,dy,a):
    # Heading in radians from east. The compass projects a 30 m circle into an ellipse.
    return (dx*math.sin(a)-dy*math.cos(a))/78, -(dx*math.cos(a)+dy*math.sin(a))/156

def grid(x,y):
    return chr(65+max(0,min(14,int((x-16)//32))))+'-'+str(max(1,min(15,int((y-16)//32)+1)))

class Navigation:
    def __init__(self):
        self.page=None
        self.pin={}
        self.scan=False
        self.next=0
        self.zoom=0
        self.view=None
        self.history=[]
        self.last_zone=None
        self.offset=(0,0)

    def update(self,c,pc,menu,key):
        opened=menu.tab=='Map'
        if not key and self.page is not None and opened==self.view and c.clock<self.next: return
        pawn=u.GameplayStatics.get_player_pawn(c.world,0)
        if not pawn: return
        self.next=c.clock+.09
        zone=c.travel.zone
        if self.last_zone!=zone:
            self.offset=(0,0)
            self.page=zone
            self.scan=False
            self.last_zone=zone
            self.history.append('=== Area: '+names[zone]+' ===')
            self.history=self.history[-5:]
        if not opened or not self.view:
            self.page=zone
            self.scan=False
            self.zoom=1
            self.offset=(0,0)
        self.view=opened
        at=pawn.get_actor_location()
        x,y=project(zone,at.x,at.y)
        yaw=u.GameplayStatics.get_player_camera_manager(c.world,0).get_camera_rotation().yaw
        a=math.radians(yaw)
        if opened:
            if key.startswith('cmd'):
                menu.index=int(key[3:])%3
                key='Enter'
            menu.index=(menu.index+(key=='Down')-(key=='Up'))%3
            self.zoom=(self.zoom+(key=='Right')-(key=='Left'))%3
            dx,dy=self.offset
            if key=='Home': dx=dy=0
            if self.zoom:
                dx+=16*((key=='NumPadSix')-(key=='NumPadFour'))
                dy+=16*((key=='NumPadTwo')-(key=='NumPadEight'))
            self.offset=(max(-512,min(512,dx)),max(-512,min(512,dy)))
            if key=='Enter':
                if menu.index==2:
                    zones=list(PROJECTION)
                    self.offset=(0,0)
                    self.page=zones[(zones.index(self.page)+1)%len(zones)]
                    self.scan=False
                elif self.page==zone:
                    if menu.index==1: self.scan=not self.scan
                    elif zone in self.pin: del self.pin[zone]
                    else: self.pin[zone]=(x,y)
            helptext=names[self.page]+'    '+(['Remove marker' if zone in self.pin else 'Mark current position','Hide scan' if self.scan else 'Show nearby actors','Change map'][menu.index] if self.page==zone or menu.index==2 else 'Return to the current zone to use this option.')
            panel=('Map','Map',OPTIONS,menu.index,[],'','',helptext,[],[],[],-1)
            if menu.view!=panel:
                u.RillLogin.character_panel(*panel)
                menu.view=panel
        points=[]
        if opened and self.page in self.pin: points.append(u.Vector(*self.pin[self.page],1))
        if self.page==zone:
            if not opened or self.scan:
                for _,ident,_,px,py,_,_ in getattr(c,'radar',[]):
                    dx,dy=px-at.x,py-at.y
                    if opened: rx,ry=project(zone,px,py)
                    else:
                        if math.hypot(dx,dy)>3000: continue
                        rx,ry=radar_offset(dx,dy,a)
                    points.append(u.Vector(rx,ry,2 if ident in c.enemies else 3 if ident<0 else 1))
            points.append(u.Vector(x if opened else 0,y if opened else 0,0))
        mins=int((time.time()-1009810800)*25/60)%1440
        clock=f'{mins//60:02}:{mins%60:02} ({grid(x,y)})'
        if menu.tab=='Target' or (not opened and not menu.settings['Compass']): clock=''
        if opened: clock='('+grid(x,y)+')' if self.page==zone else ''
        zoom=(.999,1.,2.)[self.zoom] if opened else 0.
        center=(x,y) if self.zoom and self.page==zone else (256,256)
        if opened and self.zoom:
            center=tuple(max(0,min(512,v+d)) for v,d in zip(center,self.offset))
        u.RillLogin.navigate(self.page,zoom,u.Vector2D(*center),points,clock,yaw)
