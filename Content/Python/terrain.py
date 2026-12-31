import unreal as u
import json
from pathlib import Path
from city_travel import maps

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
zones=json.loads((root/'Content/Python/zones.json').read_text())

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

def probes(zone,x,y,z):
    if 'entry' not in zones[zone]:
        # The three residential interiors have broad roof polygons above the floor.
        yield x,y,z,150
        for point in candidate_floors(zone):
            yield (*point,180)
    for dz in (250,3000,50000):
        for dx,dy in ((0,0),(150,0),(-150,0),(0,150),(0,-150),
                      (500,0),(0,500),(-500,0),(0,-500),(3000,0),(0,3000),(500,500),(-500,500),(500,-500),(-500,-500)):
            yield x+dx,y+dy,z,dz
    if int(zone) not in maps and 'entry' in zones[zone]:
        for point in candidate_floors(zone):
            yield (*point,180)

def clearance(world,pawn,pos):
    # A centre ray can hit trim or an overhang. Leave space for the capsule
    # and check that the ground extends beyond the centre of the pawn.
    radius=pawn.capsule_component.get_scaled_capsule_radius()
    half=pawn.capsule_component.get_scaled_capsule_half_height()
    start=pos+u.Vector(0,0,half+20)
    trace=u.TraceTypeQuery.TRACE_TYPE_QUERY1
    hit=u.SystemLibrary.capsule_trace_single(world,start,start+u.Vector(0,0,8),
        radius,half,trace,True,[pawn],u.DrawDebugTrace.NONE,True)
    if hit and hit.to_tuple()[0]: return False
    r=radius*.85
    for dx,dy in ((r,0),(-r,0),(0,r),(0,-r)):
        base=pos+u.Vector(dx,dy,0)
        hit=u.SystemLibrary.line_trace_single(world,base+u.Vector(0,0,35),base-u.Vector(0,0,35),
            trace,True,[pawn],u.DrawDebugTrace.NONE,True)
        if not hit or not hit.to_tuple()[0] or abs(hit.to_tuple()[4].z-pos.z)>12: return False
    return True

def place(world,pawn,zone,arrival=None):
    x,y,z=arrival or zones[zone].get('entry',[0,0,0])
    if zone=='100' and not arrival: x,y,z=-438,-19.807,-222
    x,y,z=x*100,z*100,-y*100
    if zone=='100' and not arrival:
        facing=u.Rotator(yaw=180)
        pawn.set_actor_rotation(facing,False)
        u.GameplayStatics.get_player_controller(world,0).set_control_rotation(facing)
    for px,py,pz,dz in probes(zone,x,y,z):
        for direction in (1,-1):
            hit=u.SystemLibrary.line_trace_single(world,u.Vector(px,py,pz+dz*direction),u.Vector(px,py,pz-dz*direction),
                u.TraceTypeQuery.TRACE_TYPE_QUERY1,True,[pawn],u.DrawDebugTrace.NONE,True)
            if not hit or not hit.to_tuple()[0]: continue
            fields=hit.to_tuple()
            if abs(fields[6].z)<.94: continue
            if int(zone) not in maps and not any(isinstance(v,u.ProceduralMeshComponent) for v in fields):
                continue
            pos=fields[4]
            if int(zone) not in maps and not clearance(world,pawn,pos): continue
            pawn.character_movement.stop_movement_immediately()
            pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
            pawn.set_actor_location(u.Vector(pos.x,pos.y,pos.z+120),False,True)
            u.log(f'World entry {zone} {pos}')
            return
    u.log_warning(f'No floor at entry for {zone}')
    pawn.set_actor_location(u.Vector(x,y,z+300),False,True)
    pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
