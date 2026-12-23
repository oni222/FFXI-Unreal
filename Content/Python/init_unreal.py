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
