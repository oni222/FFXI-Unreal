import os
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
