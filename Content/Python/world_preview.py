"""Explore extracted terrain without opening a server session."""
import os,time,json
from pathlib import Path
import unreal as u

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
zones=json.loads((root/'Content/Python/zones.json').read_text())
zone=os.environ['RILL_WORLD']
ready=0
pawn=None
held=set()
keys={}
for key in ['PageUp','PageDown','Home']:
    k=u.Key()
    k.import_text(key)
    keys[key]=k

def place(world):
    x,y,z=zones[zone].get('entry',[0,0,0])
    if zone=='100': x,y,z=-438,-19.807,-222
    x,y,z=x*100,z*100,-y*100
    if zone=='100':
        u.GameplayStatics.get_player_controller(world,0).set_control_rotation(u.Rotator(yaw=180))
    for dz in (250,3000,50000):
        for dx,dy in ((0,0),(500,0),(0,500),(-500,0),(0,-500),(3000,0),(0,3000)):
            hit=u.SystemLibrary.line_trace_single(world,u.Vector(x+dx,y+dy,z+dz),u.Vector(x+dx,y+dy,z-dz),
                u.TraceTypeQuery.TRACE_TYPE_QUERY1,True,[pawn],u.DrawDebugTrace.NONE,True)
            if hit and hit.to_tuple()[0]:
                if abs(hit.to_tuple()[6].z)<.65: continue
                pos=hit.to_tuple()[4]
                pawn.character_movement.stop_movement_immediately()
                pawn.set_actor_location(u.Vector(pos.x,pos.y,pos.z+120),False,True)
                u.log(f'World entry {zone} {pos}')
                return
    u.log_warning(f'No floor at entry for {zone}')
    pawn.set_actor_location(u.Vector(x,y,z+300),False,True)
    pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)

def tick(dt):
    global pawn,ready,zone,held
    world=next((w for w in u.ObjectIterator(u.World) if w.get_name()=='SouthernSanDoria'),None)
    if not world: return
    player=u.GameplayStatics.get_player_pawn(world,0)
    if not player: return
    if player!=pawn:
        pawn=player
        count=u.RillLogin.load_landscape(pawn,int(zone))
        if count<=0:
            u.log_error('Landscape missing or invalid '+zone)
            u.SystemLibrary.execute_console_command(world,'quit')
            return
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
            u.log(f'Preview position {player.get_actor_location()}')
            u.SystemLibrary.execute_console_command(world,'Shot showui')
            ready=-time.monotonic()-2
        elif time.monotonic()>-ready: u.SystemLibrary.execute_console_command(world,'quit')
    elif pressed.intersection(('PageUp','PageDown')):
        available=[k for k in zones if (root/'Saved/ZoneCache'/k/'ready.json').exists()]
        zone=available[(available.index(zone)+(1 if 'PageDown' in pressed else -1))%len(available)]
        u.GameplayStatics.open_level(world,'/Game/Sandy/SouthernSanDoria')
