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

from terrain import place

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
        place(world,pawn,zone)
        ready=time.monotonic()+3
    pc=u.GameplayStatics.get_player_controller(world,0)
    down={k for k,v in keys.items() if pc.is_input_key_down(v)}
    pressed,held=down-held,down
    if 'Home' in pressed or player.get_actor_location().z < -200000: place(world,pawn,zone)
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
