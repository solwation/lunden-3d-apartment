"""#3372: let Nanite stream a SceneCapture's view before a PIE test takes its picture.

Nanite streams the pages a view needs only between engine frames: FStreamingManager::BeginAsyncUpdate runs once per
render frame (it skips a second update in the same GFrameCounterRenderThread) and its GPU page requests come back by
readback some frames later. A test that renders its capture 24 times within one tick from a view the player is not
looking at therefore draws every Nanite mesh with its coarsest root pages only: in #2970 the paddock fence's thin rails
all but vanished from the footpath view and the far bank became a flat plateau, though the game drew both right.

    from capture_warm import capture, stream
    ...
    component.set_editor_properties({...})               # place the view and set its target first
    yield from capture(component)                         # stream a new view, then the usual 24 captures
    # or: yield from stream(component); then the test's own capture loop

Both are generators: call them with `yield from` inside the test's latent generator. The first capture of a view
renders it once per tick for `ticks` engine ticks (STREAM_TICKS); a later capture of the same view (same place,
rotation, field of view and target size) streams nothing again. The PIE world is paused meanwhile (`freeze`), so the
moment the picture shows (an animal's pose, a moving actor) does not move on; the previous pause state is restored.
`ticks=0` opts out, for a test that needs its picture at once. Each streamed view logs
`LUNDEN_CAPTURE_WARM {...}` with its ticks and seconds, so a run's added time can be summed from the log.
"""
import json
import time

import unreal as u

# Engine ticks at a new view. #3372 dropped the footpath view of #2970 to its root pages (r.Nanite.Streaming.
# ResetStreamingPool) and captured it each tick: the picture was final from the 3rd tick on (the fence and the far bank
# whole, the same as after 120). 20 leaves room for a cold disk read; paused, it took 0.25-0.6 s per view (#3372).
STREAM_TICKS = 20
TAG = "lunden:capture-warm:"  # component tag holding the streamed view's key: it lives and dies with the component


def view_key(component):
    """Place, rotation, field of view and target size of the capture, rounded to 1 cm / 0.1 degree."""
    at, turn = component.get_world_location(), component.get_world_rotation()
    target = component.get_editor_property("texture_target")
    size = (target.size_x, target.size_y) if target else (0, 0)
    return "%d,%d,%d,%.1f,%.1f,%.1f,%.2f,%dx%d" % (round(at.x), round(at.y), round(at.z), turn.roll, turn.pitch,
                                                   turn.yaw, component.get_editor_property("fov_angle"), *size)


def _streamed(component, key):
    """True when this view already streamed; otherwise records it as streamed (on the component's tags)."""
    tags = [str(t) for t in component.get_editor_property("component_tags")]
    if TAG + key in tags:
        return True
    component.set_editor_property("component_tags", [t for t in tags if not t.startswith(TAG)] + [TAG + key])
    return False


def stream(component, ticks=STREAM_TICKS, freeze=True, again=False):
    """Render the capture's view once per tick for `ticks` ticks, unless the view already streamed (or `again`)."""
    if ticks <= 0:
        return
    key = view_key(component)
    if _streamed(component, key) and not again:
        return
    world = component.get_world()
    paused = u.GameplayStatics.is_game_paused(world)
    if freeze and not paused:
        u.GameplayStatics.set_game_paused(world, True)
    start = time.monotonic()
    try:
        for _ in range(ticks):
            component.capture_scene()
            yield
    finally:
        if freeze and not paused:
            u.GameplayStatics.set_game_paused(world, False)
    u.log("LUNDEN_CAPTURE_WARM " + json.dumps({"view": key, "ticks": ticks, "seconds": round(time.monotonic() - start, 2),
                                              "frozen": bool(freeze and not paused)}))


def capture(component, count=24, ticks=STREAM_TICKS, freeze=True):
    """stream(), then `count` captures within this tick (the tests' usual burst that settles temporal AA)."""
    yield from stream(component, ticks, freeze)
    for _ in range(count):
        component.capture_scene()
