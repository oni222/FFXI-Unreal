"""Explore extracted terrain without opening a server session."""
import os,time,json
from pathlib import Path
import unreal as u

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
zones=json.loads((root/'Content/Python/zones.json').read_text())
zone=os.environ['RILL_WORLD']
queue=os.getenv('RILL_WORLD_SEQUENCE','').split()

from city_travel import maps
def level():
    return '/Game/'+maps.get(int(zone),maps[230])

ready=0
pawn=None
held=set()
keys={}
for key in ['PageUp','PageDown','Home']:
    k=u.Key()
    k.import_text(key)
    keys[key]=k

def candidate_floors(ident):
    # Noesis writes positive global OBJ indices. Sample the first contiguous
    # chunks only when the normal zoneline / NPC location has no walkable floor.
    source=root/'Saved/ZoneCache'/ident/'City.obj'
    if not source.exists(): return
    vertices=[None]
    candidates={}
    with source.open('rb') as stream:
        for i,line in enumerate(stream):
            if i>300000: break
            if line.startswith(b'v '):
                vertices.append(tuple(map(float,line.split()[1:4])))
            elif line.startswith(b'f '):
                a,b,c=(vertices[int(t.split(b'/')[0])] for t in line.split()[1:4])
                if max(a[1],b[1],c[1])-min(a[1],b[1],c[1])>.25: continue
                area=abs((a[0]-b[0])*(a[2]-c[2])-(a[2]-b[2])*(a[0]-c[0]))
                if not 4<area<500: continue
                x,y,z=((u+v+w)/3 for u,v,w in zip(a,b,c))
                cell=(int(x//12),int(z//12),int(y//3))
                if cell not in candidates: candidates[cell]=(x*100,z*100,-y*100)
                if len(candidates)>=64: break
    yield from sorted(candidates.values(),key=lambda p:sum(v*v for v in p))

def probes(x,y,z):
    if 'entry' not in zones[zone]:
        # The three residential interiors have broad roof polygons above the floor.
        yield x,y,z,150
        for point in candidate_floors(zone):
            yield (*point,180)
    for dz in (250,3000,50000):
        for dx,dy in ((0,0),(500,0),(0,500),(-500,0),(0,-500),(3000,0),(0,3000)):
            yield x+dx,y+dy,z,dz
    if int(zone) not in maps and 'entry' in zones[zone]:
        for point in candidate_floors(zone):
            yield (*point,180)

def place(world):
    x,y,z=zones[zone].get('entry',[0,0,0])
    if zone=='100': x,y,z=-438,-19.807,-222
    x,y,z=x*100,z*100,-y*100
    if zone=='100':
        facing=u.Rotator(yaw=180)
        pawn.set_actor_rotation(facing,False)
        u.GameplayStatics.get_player_controller(world,0).set_control_rotation(facing)
    for px,py,pz,dz in probes(x,y,z):
        for direction in (1,-1):
            hit=u.SystemLibrary.line_trace_single(world,u.Vector(px,py,pz+dz*direction),u.Vector(px,py,pz-dz*direction),
                u.TraceTypeQuery.TRACE_TYPE_QUERY1,True,[pawn],u.DrawDebugTrace.NONE,True)
            if not hit or not hit.to_tuple()[0]: continue
            fields=hit.to_tuple()
            if abs(fields[6].z)<.65: continue
            if int(zone) not in maps and not any(isinstance(v,u.ProceduralMeshComponent) for v in fields):
                continue
            pos=fields[4]
            pawn.character_movement.stop_movement_immediately()
            pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
            pawn.set_actor_location(u.Vector(pos.x,pos.y,pos.z+120),False,True)
            u.log(f'World entry {zone} {pos}')
            return
    u.log_warning(f'No floor at entry for {zone}')
    pawn.set_actor_location(u.Vector(x,y,z+300),False,True)
    pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)

def tick(dt):
    global pawn,ready,zone,held
    world=next((w for w in u.ObjectIterator(u.World) if w.get_name()==level().split('/')[-1]),None)
    if not world: return
    player=u.GameplayStatics.get_player_pawn(world,0)
    if not player: return
    if player!=pawn:
        pawn=player
        count=1 if int(zone) in maps else u.RillLogin.load_landscape(pawn,int(zone))
        if count<=0:
            u.log_error('Landscape missing or invalid '+zone)
            u.SystemLibrary.execute_console_command(world,'quit')
            return
        if int(zone) not in maps:
            # Hide the staging level's remaining props and their collision.
            for actor in u.GameplayStatics.get_all_actors_of_class(world,u.StaticMeshActor):
                actor.set_actor_hidden_in_game(True)
                actor.set_actor_enable_collision(False)
        place(world)
        ready=time.monotonic()+3
    pc=u.GameplayStatics.get_player_controller(world,0)
    down={k for k,v in keys.items() if pc.is_input_key_down(v)}
    pressed,held=down-held,down
    if 'Home' in pressed or player.get_actor_location().z < -200000: place(world)
    u.RillLogin.message_line(0,zone+'   '+zones[zone]['name'].replace('_',' ')+'    Page Up / Page Down    Home')
    if time.monotonic()<ready: return
    if os.getenv('RILL_WORLD_TEST'):
        if ready>0:
            u.log(f'Preview position {zone} {player.get_actor_location()}')
            u.SystemLibrary.execute_console_command(world,'Shot showui')
            ready=-time.monotonic()-2
        elif time.monotonic()>-ready:
            if not queue:
                u.SystemLibrary.execute_console_command(world,'quit')
            else:
                zone=queue.pop(0)
                ready=float('inf')
                u.GameplayStatics.open_level(world,level())
    elif pressed.intersection(('PageUp','PageDown')):
        available=[k for k in zones if int(k) in maps or (root/'Saved/ZoneCache'/k/'ready.json').exists()]
        zone=available[(available.index(zone)+(1 if 'PageDown' in pressed else -1))%len(available)]
        u.GameplayStatics.open_level(world,level())
