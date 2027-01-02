"""Map texture coordinates are measured in pixels from the top left of each 512px page."""
import math,time,json
from pathlib import Path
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
BUILTIN=(230,231,100)
origin_file=Path(__file__).with_name('map_origins.json')
ORIGINS={int(k):tuple(v) for k,v in json.loads(origin_file.read_text()).items()}
PAGES={}
index=Path(__file__).resolve().parents[2]/'Saved/MapPages/pages.json'
NO_MAP=index.with_name('13900.png').is_file()
if index.exists():
    for code in sorted(map(int,json.loads(index.read_text()))):
        if code//100 in names and (index.parent/f'{code}.png').is_file():
            PAGES.setdefault(code//100,[]).append(code)

# Sprite offsets are measured in pixels. Grid sizes are inferred separately
# from entry gates and spawn positions. Smaller dungeon pages can share the
# same offsets across levels, so XY alone cannot distinguish every floor.
SMALL_GRID={9,14,26,27,28,32,42,48,50,53,70,71,80,87,94,157,158,173,174,
            184,185,186,187,188,205,208,256,257,281,294,295,296,297} | set(range(230,253))
MEDIUM_GRID={11,12,34,35,43,54,55,56,62,63,65,66,68,69,72,73,74,75,76,77,
             85,86,92,93,99,127,128,129,138,258,259,264,271,275} | set(range(140,214)) | set(range(268,277))

def page_projection(zone,code):
    left,top=ORIGINS[code]
    # Bostaunieux's cell block (Chateau gate at x=256),
    # Ru'Avitau's eastern chambers and the palace annexes are
    # twice the resolution of the other pages in the same zone.
    detail=code==16715 or 17702<=code<=17709 or 17803<=code<=17805
    scale=.8 if detail or zone in SMALL_GRID else .4 if zone in MEDIUM_GRID else .2
    return left,top,scale

def has_position(zone,floor):
    pages=PAGES.get(zone,())
    return 0<=floor and (zone in BUILTIN or (floor<len(pages) and pages[floor] in ORIGINS))

def on_chart(zone,world_y,px,py):
    # The Hall artwork ends at the first Shimmering Circle. Beyond the
    # transfer at 200 m the Ru'Aun approach has no corresponding drawing.
    return 0<=px<512 and 0<=py<512 and not (zone==251 and world_y>=20000)

# Retain coordinate lookup for the compass without local texture imports.
LAYOUT={}
for code in sorted(ORIGINS):
    zone=code//100
    LAYOUT.setdefault(zone,[]).append(code)
LAYOUT.update(PAGES)

OPTIONS=['Markers','Wide Scan','Change Map']

# Upward metres keyed by DAT page suffix. The server's vertical coordinate
# has the opposite sign. Heights come from gates and spawn clusters.
FLOOR_HEIGHTS={
    92:{1:0,15:-24},                     # Beadeaux [S]
    143:{1:0,2:16,3:32},                 # Palborough Mines
    145:{1:0,15:-16},                    # Giddeus
    147:{1:0,15:-24},                    # Beadeaux
    155:{1:0,2:16,3:52,4:68},            # Castle Zvahl Keep [S]
    157:{4:48,5:64,6:80,7:96,8:112,9:128},
    158:{1:144,2:160,3:176},             # Upper Delkfutt's Tower
    162:{1:0,2:16,3:52,4:68},            # Castle Zvahl Keep
    167:{15:24,16:0,17:-16},             # Bostaunieux Oubliette
    184:{1:0,2:16,3:32,15:-16},          # Lower Delkfutt's Tower
}

def section_page(zone,x,y,h):
    """DAT suffix for areas where several maps share a height or floor plan.

    Coordinates are in metres. Boundaries between measured landings are
    approximate, particularly on stairs. Use Change Map to browse manually.
    """
    if zone in (26,42):  # Tavnazian Safehold and Dynamis-Tavnazia
        # Both surface exits are on the middle page, above the bridge.
        # The shop wings at the two ends have distinct spiral staircases.
        if y>90 or x<-40: return 2
        if x>40: return 1
        return 3 if h<17 else 2 if h<30 else 1
    if zone in (138,161):  # Castle Zvahl Baileys
        # Entrance and keep are at opposite ends of the upper walkway.
        # The past and present maps number their lower passages differently.
        if h<-10: return 4 if zone==138 else 16
        if h<12 and x<120: return 3 if zone==138 else 15
        return 1 if x>40 else 2
    if zone in (99,151):  # Castle Oztroja
        # The courtyard plans are centred at (60,-140) and (-220,140).
        if zone==151 and h<-8: return 15
        if abs(x-60)<=60 and abs(y+140)<=60: return 5
        if abs(x+220)<=60 and abs(y-140)<=60: return 6
        if h<8: return 1
        if h<28 or y>0: return 2
        return 3 if h<56 else 4
    if zone==204:  # Fei'Yin
        if h<8: return 15
        # The Strange Apparatus is behind the Cermet Door at (-66,220).
        if -120<=x<=-25 and abs(y-220)<=20: return 14
        return 1

def map_floor(zone,x,y,z=None):
    pages=LAYOUT.get(zone,())
    if zone==35:
        # Garden quadrants have separate pages. A missing texture must not
        # shift the player onto the next available quadrant in the list.
        code=3501+(2 if x>0 else 0)+(1 if y<0 else 0)
        return pages.index(code) if code in pages else len(pages)
    if len(pages)<=1: return 0
    if z is not None:
        suffix=section_page(zone,x/100,y/100,z/100)
        if suffix is not None and zone*100+suffix in pages:
            return pages.index(zone*100+suffix)
    heights=FLOOR_HEIGHTS.get(zone,{})
    candidates=[]
    for floor,code in enumerate(pages):
        if code not in ORIGINS: continue
        left,top,scale=page_projection(zone,code)
        px,py=left+x*scale/100,top-y*scale/100
        # On overlapping levels a nearer page centre can still put the
        # player beyond that page's edge. Prefer a page containing the point.
        outside=not (0<=px<512 and 0<=py<512)
        vertical=0
        if z is not None and code%100 in heights:
            vertical=abs(z/100-heights[code%100])
        elif z is not None and zone==158:
            # Pages 4-6 cover the descent shafts up to the 109 m gate.
            # Below it, their distinct XY centres identify the shaft.
            vertical=max(0,z/100-109)
        candidates.append((outside,vertical,math.hypot(px-256,py-256),floor))
    return min(candidates)[-1] if candidates else 0

def project(zone,x,y,z=None):
    if zone==35:
        # Warp_1F and Warp_3F are both at pixel (256,272). Ebon panels
        # on the fourth page are at (128,240), (384,240) and (256,144).
        anchor=(420 if x>0 else -420,-340 if y<0 else 460)
        left,top,scale=calibration(80,anchor,(256,240))
    elif zone in PROJECTION:
        left,top,scale=PROJECTION[zone]
    else:
        pages=LAYOUT.get(zone,())
        code=pages[map_floor(zone,x,y,z)] if pages else None
        left,top,scale=page_projection(zone,code) if code in ORIGINS else (256,256,.2)
    return left+x*scale/100,top-y*scale/100

def map_choices(zone,routes):
    # Include the home area even without local art, so it remains possible to
    # return after browsing a neighbouring area.
    choices=[zone]
    for other in sorted({b for a,b in routes if a==zone})+list(BUILTIN):
        if other not in choices and (other in BUILTIN or PAGES.get(other)):
            choices.append(other)
    return choices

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
        self.last_floor=None
        self.floor=0
        self.offset=(0,0)

    def update(self,c,pc,menu,key):
        opened=menu.tab=='Map'
        if not key and self.page is not None and opened==self.view and c.clock<self.next: return
        pawn=u.GameplayStatics.get_player_pawn(c.world,0)
        if not pawn: return
        self.next=c.clock+.09
        zone=c.travel.zone
        at=pawn.get_actor_location()
        altitude=getattr(at,'z',None)
        here=map_floor(zone,at.x,at.y,altitude)
        if self.last_zone!=zone:
            self.offset=(0,0)
            self.page=zone
            self.floor=here
            self.scan=False
            self.last_zone=zone
            self.history.append('=== Area: '+names[zone]+' ===')
            self.history=self.history[-5:]
        elif self.page==zone and self.floor==self.last_floor and here!=self.last_floor:
            # Follow floor changes on the current page only. Browsing a
            # different floor or a neighbouring area remains under user control.
            self.floor=here
            self.offset=(0,0)
        self.last_floor=here
        if not opened or not self.view:
            self.page=zone
            self.floor=here
            self.scan=False
            self.zoom=1
            self.offset=(0,0)
        self.view=opened
        current=self.page==zone and self.floor==here
        x,y=project(zone,at.x,at.y,altitude)
        plotted=on_chart(zone,at.y,x,y)
        yaw=u.GameplayStatics.get_player_camera_manager(c.world,0).get_camera_rotation().yaw
        a=math.radians(yaw)
        available=False
        if opened:
            if key and key.startswith('cmd') and key[3:].isdigit():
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
                    zones=map_choices(zone,getattr(c.travel,'routes',{}))
                    self.offset=(0,0)
                    pages=PAGES.get(self.page,())
                    # A missing Garden quadrant has a sentinel after the last
                    # page. Let the player browse the remaining artwork first.
                    if current and pages and here==len(pages):
                        self.floor=0
                    elif self.floor+1<len(pages):
                        self.floor+=1
                    else:
                        self.page=zones[(zones.index(self.page)+1)%len(zones)] if self.page in zones else zone
                        self.floor=here if self.page==zone and here>=len(PAGES.get(zone,())) else 0
                    self.scan=False
                    current=self.page==zone and self.floor==here
                elif current and plotted and has_position(zone,here):
                    if menu.index==1: self.scan=not self.scan
                    elif (zone,here) in self.pin: del self.pin[zone,here]
                    else: self.pin[zone,here]=(x,y)
            pages=PAGES.get(self.page,[])
            available=self.page in BUILTIN or self.floor<len(pages)
            positioned=has_position(self.page,self.floor)
            off_chart=current and positioned and not plotted
            current=current and positioned and plotted
            if not available:
                action='Map unavailable. Select Change Map to browse other areas.'
            elif menu.index==2: action='Change map'
            elif not positioned: action='Route map. Position unavailable.'
            elif off_chart: action='Current position outside this map.'
            elif not current: action='Return to the current map to use this option.'
            elif menu.index==1: action='Hide scan' if self.scan else 'Show nearby actors'
            else: action='Remove marker' if (zone,here) in self.pin else 'Mark current position'
            helptext=names[self.page]+'    '+action
            if available and len(pages)>1: helptext+=f'    {self.floor+1}/{len(pages)}'
            if current and zone not in PROJECTION and zone not in (35,48,101,232,244,245,246):
                helptext+='    Approximate position'
            panel=('Map','Map',OPTIONS,menu.index,[],'','',helptext,[],[],[],-1)
            if menu.view!=panel:
                u.RillLogin.character_panel(*panel)
                menu.view=panel
        points=[]
        if opened and (self.page,self.floor) in self.pin: points.append(u.Vector(*self.pin[self.page,self.floor],1))
        if current:
            if not opened or self.scan:
                for _,ident,_,px,py,pz,_ in getattr(c,'radar',[]):
                    dx,dy=px-at.x,py-at.y
                    if opened:
                        if map_floor(zone,px,py,pz)!=here: continue
                        rx,ry=project(zone,px,py,pz)
                        if not on_chart(zone,py,rx,ry): continue
                    else:
                        if math.hypot(dx,dy)>3000: continue
                        rx,ry=radar_offset(dx,dy,a)
                    points.append(u.Vector(rx,ry,2 if ident in c.enemies else 3 if ident<0 else 1))
            points.append(u.Vector(x if opened else 0,y if opened else 0,0))
        mins=int((time.time()-1009810800)*25/60)%1440
        clock=f'{mins//60:02}:{mins%60:02}'
        # Radar only needs world-space offsets. A grid reference also needs
        # a positioned page, even when the full map isn't installed locally.
        layout=LAYOUT.get(zone,())
        if plotted and (zone in PROJECTION or (here<len(layout) and layout[here] in ORIGINS)):
            clock+=f' ({grid(x,y)})'
        if not opened and (menu.tab in ('Target','Inventory','Storage','Zones') or getattr(menu,'actions_list',None)
                           or not menu.settings['Compass']): clock=''
        if opened: clock='('+grid(x,y)+')' if current else ''
        zoom=0.
        center=(x,y) if self.zoom and current else (256,256)
        if opened and self.zoom:
            center=tuple(max(0,min(512,v+d)) for v,d in zip(center,self.offset))
        code=self.page
        if opened:
            if available:
                zoom=(.999,1.,2.)[self.zoom]
                if self.page not in BUILTIN or self.floor:
                    code=10000+PAGES[self.page][self.floor]
            elif NO_MAP:
                code,zoom=10000+13900,.999
        u.RillLogin.navigate(code,zoom,u.Vector2D(*center),points,clock,yaw)
