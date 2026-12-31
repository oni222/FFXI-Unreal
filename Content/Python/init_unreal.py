import os

# Project Ultra uses UE's highest scalability tiers at native resolution.
# Leave asset import, commandlets and interactive editor sessions alone.
def configure_ultra():
    import unreal as u
    if '-game' not in u.SystemLibrary.get_command_line().lower().split(): return
    if os.getenv('RILL_PRESET','Ultra').lower()!='ultra': return
    world=next((w for w in u.ObjectIterator(u.World) if u.GameplayStatics.get_player_controller(w,0)),None)
    if not world: return False
    groups='ViewDistance AntiAliasing Shadow GlobalIllumination Reflection PostProcess Texture Effects Foliage Shading Landscape'
    for name in groups.split():
        u.SystemLibrary.execute_console_command(world,'sg.'+name+'Quality 4')
    u.SystemLibrary.execute_console_command(world,'r.ScreenPercentage 100')
    u.SystemLibrary.execute_console_command(world,'r.RayTracing.ResidentGeometryMemoryPoolSizeInMB 1024')
    u.log('Rill Ultra '+str([u.SystemLibrary.get_console_variable_int_value('sg.'+g+'Quality') for g in groups.split()])+
          ' RT pool MiB '+str(u.SystemLibrary.get_console_variable_int_value('r.RayTracing.ResidentGeometryMemoryPoolSizeInMB')))
    return True

import unreal as _ue
def _preset_tick(dt):
    if configure_ultra() is not False:
        _ue.unregister_slate_post_tick_callback(_preset_handle)
_preset_handle=_ue.register_slate_post_tick_callback(_preset_tick)
if os.environ.get("RILL_SNAPSHOT"):
    import unreal
    import observer
    observer.live = observer.Observer(os.environ["RILL_SNAPSHOT"])
    observer.handle = unreal.register_slate_post_tick_callback(observer.live.tick)
if os.environ.get("RILL_NPCS"):
    import unreal
    import npc_preview
    npc_preview.live = npc_preview.Preview(os.environ["RILL_NPCS"])
    npc_preview.handle = unreal.register_slate_post_tick_callback(npc_preview.live.tick)

if os.environ.get("RILL_CITY"):
    import unreal, city_live
    city_live.live=city_live.City(os.environ["RILL_CITY"])
    city_live.handle=unreal.register_slate_post_tick_callback(city_live.live.tick)
    if '-RillRouteTest' in unreal.SystemLibrary.get_command_line():
        import route_test
        route_test.live=route_test.RouteTest(city_live.live)
        route_test.handle=unreal.register_slate_post_tick_callback(route_test.live.tick)

if os.environ.get("RILL_PIPE"):
    import unreal, rill_login
    rill_login.live = rill_login.Login()
    rill_login.handle = unreal.register_slate_post_tick_callback(rill_login.live.tick)

if os.environ.get("RILL_WORLD"):
    import unreal, world_preview
    world_preview.handle=unreal.register_slate_post_tick_callback(world_preview.tick)
