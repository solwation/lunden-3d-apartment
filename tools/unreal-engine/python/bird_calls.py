"""#2345: the gulls' and corvids' calls and a flushed gull flock's alarm in the derived site level (src/birdsong.js BirdSong.update).

The web (main.js, every BIRD_SONG.every s) hands BirdSong the gulls (birds.gullPoint for every gull while the flock is shown),
the corvids shown (birds.corvidAt: each bird's place and species) and the gull roost's running flush count with the place of
the last flush. Each tick: when the count has grown and that place is within BIRD_SONG.gullRange m (3D) of the eye, the
alarm (gullCall 'alarm'); then a Poisson draw at corvidRate x min(3, corvids shown) for a call of a random corvid within
corvidRange (its species' corvidCall); then one at gullRate for a random gull within gullRange ('laugh' 35 %, else 'call').
Every call goes through sfx.birdCall: the voice cap shared with the songbirds, the walls' losses.

BP_LundenBirdCalls (one, spawned by small_birds.py after the gulls) does the same with the site's own birds: the gulls'
BP_LundenGull (Visible, Pos, Flushes, FlushFrom: a standing gull flushed by the eye, gulls.py) and the corvids'
BP_LundenSmallBird loops (Visible, Bird: their mesh actor), their kinds fixed at the build. The rates, the baked calls,
the voice cap and the occlusion are on the player's BPC_LundenAudio (bird_song.py CallRates / PlayCall), which also gives
the month, day, hour, rain and SongOn. Locally, as on the web: every Windows player hears the birds near their own eye.

*Approximations:* a gull counts only while it is drawn (the web's gullPoint also gives the three high gulls hidden under a
cloudy sky; they circle far above gullRange anyway); the alarm is per tick in which any gull was flushed (the web's roost
flushes all gulls in reach in one call: the same one alarm), at the place of the last gull flushed in that tick.
"""
import unreal as u

import player_parts as pp
from river_ducks import join

NAME = "BP_LundenBirdCalls"
TAG = "bird-calls"
AUDIO = "/Game/Lunden/Audio/BPC_LundenAudio"  # build_audio.py COMPONENT (versioned)
ARRAY = "KismetArrayLibrary:"
R, V, I, B = pp.REAL, pp.VEC, pp.INT, pp.BOOL
CORVID_KINDS = ("jackdaw", "crow", "magpie")  # audio-params.json birdCalls.kinds 3..5 (gull_call, gull_laugh, gull_alarm first)
GULL_CALL, GULL_LAUGH, GULL_ALARM = 0, 1, 2


def variables(gull_class, bird_class, audio_class):
    ref = u.BlueprintEditorLibrary.get_object_reference_type
    return {
        "Gulls": pp.array(ref(gull_class)), "Corvids": pp.array(ref(bird_class)), "CorvidKinds": pp.array(I), "GullSeen": pp.array(I),
        "Audio": ref(audio_class), "Every": R, "T": R, "Step": R, "Eye": V, "GullRangeCm": R, "CorvidRangeCm": R, "Laugh": R,
        "CorvidCap": I, "AnyGull": B, "FlushHit": B, "FlushAt": V, "Shown": I, "Near": I, "Pick": I, "PickAt": V,
        "GullRate": R, "CorvidRate": R,
        # for tests: draws made (whether or not a voice was free)
        "Alarms": I, "GullCalls": I, "CorvidCalls": I, "Ticks": I,
    }


def graph_of(gull_class, bird_class, audio_class):
    go, bo = gull_class.get_path_name(), bird_class.get_path_name()
    audio_path = pp.class_path(AUDIO)
    ao = audio_class.get_path_name()

    def chance(g, rate):  # BirdSong.hit: 1 - exp(-perMin x dt / 60)
        return g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Exp", A=g.op("Divide_DoubleDouble", A=g.op(
            "Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=rate, B=-1.0), B=g.get("Step")), B=60.0)))

    def play(g, kind, at, counter):
        g.run(audio_path + ":PlayCall", target=g.get("Audio"), Kind=kind, At=at)
        g.set(counter, g.op("Add_IntInt", A=g.get(counter), B=1))

    def graph(bp, me, sky_class):
        g, _ = pp.function(bp, "Advance")
        g.set("T", g.op("Add_DoubleDouble", A=g.get("T"), B=g.pure("GameplayStatics:GetWorldDeltaSeconds")))
        g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("T"), B=g.get("Every")))
        g.set("Step", g.get("T"))
        g.set("T", 0.0)
        pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
        found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=audio_path)
        g.set("Audio", pp.cast_component(g, found, AUDIO))
        g.branch(g.get("SongOn", ao, g.get("Audio")))
        camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=camera))
        g.set("Eye", g.pure("PlayerCameraManager:GetCameraLocation", target=camera))
        g.set("Ticks", g.op("Add_IntInt", A=g.get("Ticks"), B=1))

        # the gulls: shown at all, and a flush since the last tick (the roost's running count: every gull's own here)
        g.set("AnyGull", False)
        g.set("FlushHit", False)
        gull, i, done = g.loop(g.get("Gulls"))
        flushes = g.get("Flushes", go, gull)
        seen = g.item(g.get("GullSeen"), i)
        hit = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=seen, B=0), B=g.op("Greater_IntInt", A=flushes, B=seen))
        g.set("FlushAt", g.op("SelectVector", A=g.get("FlushFrom", go, gull), B=g.get("FlushAt"), bPickA=hit))
        g.set("FlushHit", g.op("BooleanOR", A=g.get("FlushHit"), B=hit))
        g.set("AnyGull", g.op("BooleanOR", A=g.get("AnyGull"), B=g.get("Visible", go, gull)))
        g.run(ARRAY + "Array_Set", TargetArray=g.get("GullSeen"), Index=i, Item=g.get("Flushes", go, gull))

        # the alarm: a flushed gull within gullRange while the flock is shown
        a = g.fork(done, 400)
        quiet = a.branch(a.op("BooleanAND", A=a.op("BooleanAND", A=a.get("AnyGull"), B=a.get("FlushHit")),
                              B=a.op("Less_DoubleDouble", A=a.op("Vector_Distance", V1=a.get("FlushAt"), V2=a.get("Eye")),
                                     B=a.get("GullRangeCm"))))
        play(a, GULL_ALARM, a.get("FlushAt"), "Alarms")
        c = g.fork(None, 700)
        join(c, a.exec, quiet)
        c.set("GullRate", c.pure(audio_path + ":CallRates", target=c.get("Audio"), result="Gull", Month=c.get("Month", ao, c.get("Audio")),
                                 Day=c.get("Day", ao, c.get("Audio")), Hour=c.get("Hour", ao, c.get("Audio")), Rain=c.get("Rain", ao, c.get("Audio"))))
        c.set("CorvidRate", c.pure(audio_path + ":CallRates", target=c.get("Audio"), result="Corvid", Month=c.get("Month", ao, c.get("Audio")),
                                   Day=c.get("Day", ao, c.get("Audio")), Hour=c.get("Hour", ao, c.get("Audio")), Rain=c.get("Rain", ao, c.get("Audio"))))

        # the corvids: a Poisson draw at corvidRate x min(3, shown), a random one within corvidRange calls
        c.set("Shown", 0)
        bird, _, done = c.loop(c.get("Corvids"))
        c.set("Shown", c.op("Add_IntInt", A=c.get("Shown"), B=c.op("SelectInt", A=1, B=0, bPickA=c.get("Visible", bo, bird))))
        d = c.fork(done, 1000)
        rate = d.op("Multiply_DoubleDouble", A=d.get("CorvidRate"),
                    B=d.op("Conv_IntToDouble", InInt=d.op("Min", A=d.get("CorvidCap"), B=d.get("Shown"))))
        none = d.branch(d.op("BooleanAND", A=d.op("Greater_IntInt", A=d.get("Shown"), B=0), B=d.op("Less_DoubleDouble", A=d.op("RandomFloat"), B=chance(d, rate))))
        d.set("Near", 0)
        d.set("Pick", -1)
        bird, j, done = d.loop(d.get("Corvids"))
        d.branch(d.get("Visible", bo, bird))
        at = d.pure("Actor:K2_GetActorLocation", target=d.get("Bird", bo, bird))
        d.branch(d.op("LessEqual_DoubleDouble", A=d.op("Vector_Distance", V1=at, V2=d.get("Eye")), B=d.get("CorvidRangeCm")))
        d.set("Near", d.op("Add_IntInt", A=d.get("Near"), B=1))
        d.branch(d.op("Less_DoubleDouble", A=d.op("Multiply_DoubleDouble", A=d.op("RandomFloat"), B=d.op("Conv_IntToDouble", InInt=d.get("Near"))), B=1.0))
        d.set("Pick", j)
        d.set("PickAt", d.pure("Actor:K2_GetActorLocation", target=d.get("Bird", bo, bird)))
        e = d.fork(done, 1300)
        far = e.branch(e.op("GreaterEqual_IntInt", A=e.get("Pick"), B=0))
        play(e, e.item(e.get("CorvidKinds"), e.get("Pick")), e.get("PickAt"), "CorvidCalls")

        # the gulls: a Poisson draw at gullRate while the flock is shown, a random one within gullRange calls
        h = g.fork(None, 1600)
        join(h, none, far, e.exec)
        h.branch(h.op("BooleanAND", A=h.get("AnyGull"), B=h.op("Less_DoubleDouble", A=h.op("RandomFloat"), B=chance(h, h.get("GullRate")))))
        h.set("Near", 0)
        h.set("Pick", -1)
        gull, k, done = h.loop(h.get("Gulls"))
        h.branch(h.get("Visible", go, gull))
        h.branch(h.op("LessEqual_DoubleDouble", A=h.op("Vector_Distance", V1=h.get("Pos", go, gull), V2=h.get("Eye")), B=h.get("GullRangeCm")))
        h.set("Near", h.op("Add_IntInt", A=h.get("Near"), B=1))
        h.branch(h.op("Less_DoubleDouble", A=h.op("Multiply_DoubleDouble", A=h.op("RandomFloat"), B=h.op("Conv_IntToDouble", InInt=h.get("Near"))), B=1.0))
        h.set("Pick", k)
        h.set("PickAt", h.get("Pos", go, gull))
        m = h.fork(done, 1900)
        m.branch(m.op("GreaterEqual_IntInt", A=m.get("Pick"), B=0))
        kind = m.op("SelectInt", A=GULL_LAUGH, B=GULL_CALL, bPickA=m.op("Less_DoubleDouble", A=m.op("RandomFloat"), B=m.get("Laugh")))
        play(m, kind, m.get("PickAt"), "GullCalls")
    return graph


def blueprint(folder, wanted, graph):
    """BP_LundenBirdCalls: kept in place when it exists (as small_birds.controller, #3161), its Advance rebuilt, ticked."""
    assets, bpl = u.EditorAssetLibrary, u.BlueprintEditorLibrary
    path = folder + "/" + NAME
    bp = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if isinstance(bp, u.Blueprint):
        if bpl.find_graph(bp, "Advance"):
            bpl.remove_function_graph(bp, "Advance")
        bpl.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, folder, u.Blueprint, factory)
        if not bp:
            raise RuntimeError("Could not create " + path)
    me = pp.class_path(path) + ":"
    pp.variables(bp, wanted)
    for prop in wanted:
        bpl.set_blueprint_variable_instance_editable(bp, prop, True)
    graph(bp, me, None)
    events = pp.events(bp)
    pp.event(events, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    events.run(me + "Advance")
    pp.compiled(bp)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return bp.generated_class()


def build(params, folder, spawner, gull_class, gull_days, bird_class, corvids):
    """One BP_LundenBirdCalls over the gulls' day actors and the corvids' loops [(loop actor, kind)]. `params` is
    audio-params.json."""
    C = params.get("birdCalls")
    if not C:
        raise RuntimeError("audio-params.json has no birdCalls: run export-audio.mjs (#2345)")
    audio_class = u.load_class(None, pp.class_path(AUDIO))
    if not audio_class:
        raise RuntimeError(f"Missing {AUDIO} (build_audio.py first): the birds call through it (#2345)")
    kinds = list(C["kinds"])
    cls = blueprint(folder, variables(gull_class, bird_class, audio_class), graph_of(gull_class, bird_class, audio_class))
    calls = spawner.spawn_actor_from_class(cls, u.Vector(0, 0, 0), u.Rotator())
    calls.set_actor_label("Bird calls")
    calls.tags = [u.Name(TAG)]
    calls.set_editor_properties({
        "Gulls": list(gull_days), "GullSeen": [-1] * len(gull_days), "Corvids": [loop for loop, _ in corvids],
        "CorvidKinds": [kinds.index(kind) for _, kind in corvids], "Every": float(params["birdSong"]["every"]),
        "GullRangeCm": 100.0 * C["gullRange"], "CorvidRangeCm": 100.0 * C["corvidRange"], "Laugh": float(C["laugh"]),
        "CorvidCap": int(C["corvidCap"])})
    u.log(f"LUNDEN_BIRD_CALLS_OK {len(gull_days)} gulls, {len(corvids)} corvids")
    return calls
