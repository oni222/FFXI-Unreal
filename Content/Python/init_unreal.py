import os
if os.environ.get("RILL_SNAPSHOT"):
    import unreal
    import observer
    observer.live = observer.Observer(os.environ["RILL_SNAPSHOT"])
    observer.handle = unreal.register_slate_post_tick_callback(observer.live.tick)
