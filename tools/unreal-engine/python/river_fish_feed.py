"""#2969: a swimmer feeds the river fish a cracked blue mussel from the hand and scares them with a stroke (the web's #1946:
src/riverfishfeed.js FishFeed, src/riverfish.js feedStep, src/main.js riverFish.bait / onFeed). Numbers: fish-feed-contract.json
(fish-feed-contract.mjs, from RIVER_FISH.feed).

As on the web it is a LOCAL drawing layer over the shared fish: nothing is sent, the baked loop (river_fish.py) stays the fish's
shared place and every fish is drawn at that place plus its own offset while the layer has it.

- The coordinator lives in BP_LundenRiverFishing (`station`, Level_RiverFishing, built before the site): BP_LundenRiverSwim
  tells it every frame whether the player swims (its Phase is the surface; diving included, climbing out not) and how fast its
  own stroke is (`FeedSwim`). TickFeed (in TickFishing) keeps the web's frame state `W`: the eye, `moving` (a stroke faster than
  `scareSpeed`), the bait (a cracked mussel in the hand, river_mussels.py: its place), `still` (seconds the swimmer has held the
  bait without a stroke) and, after `wait` s of it, the lure: the nearest free fish within `radius` that is not on the hook
  (FeedBusy: the rod's bite or reeling). Each fish reports its drawn place and whether it is free (FeedReport). FeedTook takes the
  mussel out of the hand (the hand releases it, the pool's MusselVanish) and counts it: the statistic `fishFeeds` and the
  bestiary's `feed` on `fish:<species>` (main.js onFeed).
- Each BP_LundenRiverFish (`fish`) keeps its own entry (FishFeed's `off` row: mode, t, offset, heading...) and steps it in Advance
  (FeedStep, after the loop's place): scared by a stroke within `scare` (or wherever, when lured or eating) it darts `flee` m away
  along the channel (FeedFleeTo, in the river frame of river_shark.py's RiverAt and FeedProject: the web's riverPoint /
  riverProject on the same centre line), waits `calm` s and eases back over `back` s; lured it comes along the channel at `dash`
  while far, then round the swimmer's head to the hand (`speed`, `slow`, `clear`, `lead`) and takes the bait within `take` +
  `grab`, staying `eat` s at the drifting hand. The bite bursts the web's hearts (BP_LundenRiverFishHearts: paddock_ponies.py's
  Burst / StepHearts at RIVER_FISH.feed.heartScale) and plays the baked chew and bubbles (2D).
Deviations: the rod's bite is measured from the drawn fish (the web measures from the shared place); a gone fish's lure ends
when it has not been stepped for `forget` s; the web's half-raised look of a fish at a hand at the surface is not ported (Unreal
draws the fish where it swims, #2952); the chew and the bubbles are heard in 2D.
"""

import json
from pathlib import Path

import unreal as u

import player_parts as pp

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "fish-feed-contract.json"
STATION = "/Game/Lunden/Generated/RiverFishing/BP_LundenRiverFishing"
ST = pp.class_path(STATION)
HEARTS = "/Game/Lunden/Generated/SiteWorld/BP_LundenRiverFishHearts"
HAND = pp.class_path("/Game/Lunden/Player/BPC_LundenHand")
BESTIARY = "/Game/Lunden/Bestiary/BPC_LundenBestiary"
ARRAY = "KismetArrayLibrary:"
TEXT = "KismetStringLibrary:"
NONE, BACK, LURE, EAT, FLEE = range(5)
BITE, FISH = 4, 5  # river_fishing_play.py's phases: the bite waits for the strike, the fish is reeled in (fishing.bite / pending)
COUNT = 18  # RIVER_FISH.count
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


# ---- small graph helpers ----------------------------------------------------------------------------------------------------
def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def div(g, a, b):
    return g.op("Divide_DoubleDouble", A=a, B=b)


def plus(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def minus(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def less(g, a, b):
    return g.op("Less_DoubleDouble", A=a, B=b)


def greater(g, a, b):
    return g.op("Greater_DoubleDouble", A=a, B=b)


def both(g, *values):
    out = values[0]
    for v in values[1:]:
        out = g.op("BooleanAND", A=out, B=v)
    return out


def either(g, *values):
    out = values[0]
    for v in values[1:]:
        out = g.op("BooleanOR", A=out, B=v)
    return out


def not_(g, v):
    return g.op("Not_PreBool", A=v)


def ieq(g, a, b):
    return g.op("EqualEqual_IntInt", A=a, B=b)


def clamp(g, v, lo, hi):
    return g.op("FClamp", Value=v, Min=lo, Max=hi)


def comps(g, v):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=v)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def vec(g, x, y, z):
    return g.op("MakeVector", X=x, Y=y, Z=z)


def vadd(g, a, b):
    return g.op("Add_VectorVector", A=a, B=b)


def vsub(g, a, b):
    return g.op("Subtract_VectorVector", A=a, B=b)


def flat(g, v):
    return g.op("Multiply_VectorVector", A=v, B="1,1,0")


def now(g):
    return g.pure("GameplayStatics:GetTimeSeconds")


def join(g, *pins):
    """One exec line again from g's own and several other exec pins (a Branch on true that every pin enters)."""
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    if g.exec is not None:
        pp.link(g.exec, pp.inp(node, "execute"))
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")
    return g


def when(g, condition, y=None):
    """g goes on through a branch on `condition`; returns the chain for its true side (`t`), which ends back on g's line
    after `close(t)`: `t = when(g, c); ...t...; close(g, t)`."""
    other = g.branch(condition)
    t = g.fork(g.exec, g.y if y is None else y)
    t.x = g.x
    g.exec = None
    return t, other


def close(g, t, other):
    g.exec = t.exec
    join(g, other)


def side(g):
    """A Sequence: the returned chain runs first (then_0); g goes on after it (then_1)."""
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 320)


def hand(g):
    who = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    value = g.pure("Actor:GetComponentByClass", who, ComponentClass=HAND)
    return g.cast(value, ["CastToActorComponent"], u.ActorComponent.static_class(), u.load_class(None, HAND))


# ---- the coordinator in BP_LundenRiverFishing ---------------------------------------------------------------------------------
STATION_METHODS = ("FeedSwim", "FeedBusy", "FeedReport", "FeedTook", "TickFeed")
STATION_VARIABLES = {
    "FeedSwimIn": pp.BOOL, "FeedStroke": pp.REAL, "FeedSwimAt": pp.REAL, "FeedOn": pp.BOOL, "FeedMoving": pp.BOOL,
    "FeedEye": pp.VEC, "FeedHand": pp.VEC, "FeedHeld": pp.INT, "FeedBait": pp.BOOL, "FeedStill": pp.REAL, "FeedLure": pp.INT,
    "FeedNew": pp.INT, "FeedFed": pp.INT, "FeedPos": pp.array(pp.VEC), "FeedFree": pp.array(pp.BOOL), "FeedSeen": pp.array(pp.REAL),
    "FeedBest": pp.REAL, "FeedPick": pp.INT, "FeedRadius": pp.REAL, "FeedWait": pp.REAL, "FeedScareSpeed": pp.REAL,
    "FeedFresh": pp.REAL, "FeedForget": pp.REAL,
}
STATION_EDITABLE = tuple(STATION_VARIABLES)


def station_defaults():
    c = contract()
    return {"FeedHeld": -1, "FeedLure": -1, "FeedNew": -1, "FeedSwimAt": -10.0, "FeedPos": [u.Vector()] * COUNT,
            "FeedFree": [False] * COUNT, "FeedSeen": [-10.0] * COUNT, "FeedRadius": float(c["radiusCm"]), "FeedWait": float(c["wait"]),
            "FeedScareSpeed": float(c["scareSpeedCm"]), "FeedFresh": float(c["fresh"]), "FeedForget": float(c["forget"])}


def install_station(bp, me):
    """After MusselVanish / SaveMussel (river_mussels.py), CountStat and SetPhase; TickFishing calls TickFeed."""
    # FeedSwim(In, Stroke): BP_LundenRiverSwim's report, every frame (player.swim && !swim.exit; the own stroke in cm/s)
    g, p = pp.function(bp, "FeedSwim", [("In", pp.BOOL), ("Stroke", pp.REAL)])
    g.set("FeedSwimIn", p["In"])
    g.set("FeedStroke", p["Stroke"])
    g.set("FeedSwimAt", now(g))

    # FeedBusy(Id) -> Yes: the fish is on the hook (main.js busy: fishing.bite / fishing.pending)
    g, p = pp.function(bp, "FeedBusy", [("Id", pp.INT)], [("Yes", pp.BOOL)])
    phase = g.get("Phase")
    g.ret(Yes=both(g, ieq(g, g.get("Hooked"), p["Id"]), g.op("GreaterEqual_IntInt", A=phase, B=BITE),
                   g.op("LessEqual_IntInt", A=phase, B=FISH)))

    # FeedReport(Id, Pos, Free): where the fish is drawn without its school offset, and whether it may be lured
    g, p = pp.function(bp, "FeedReport", [("Id", pp.INT), ("Pos", pp.VEC), ("Free", pp.BOOL)])
    for name, value in (("FeedPos", p["Pos"]), ("FeedFree", p["Free"]), ("FeedSeen", now(g))):
        g.run(ARRAY + "Array_Set", TargetArray=g.get(name), Index=p["Id"], Item=value, bSizeToFit=True)

    # FeedTook(Id) -> Took: the held mussel is eaten (Mussels.consumeHeld) and onFeed counts it
    g, p = pp.function(bp, "FeedTook", [("Id", pp.INT)], [("Took", pp.BOOL)])
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("FeedHeld"), B=0)), 300).ret(Took=False)
    g.set("FeedPick", g.get("FeedHeld"))
    h = hand(g)
    held = g.get("Held", HAND, h)
    mine = both(g, g.op("GreaterEqual_IntInt", A=held, B=0),
                g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, h), B=g.item(g.get("Mussels"), g.get("FeedPick"))))
    g.fork(g.branch(mine), 520).ret(Took=False)
    held = g.get("Held", HAND, h)
    g.run(HAND + ":Release", target=h, Location=g.item(g.get("HomeLocation", HAND, h), held),
          Rotation=g.item(g.get("HomeRotation", HAND, h), held), Returned=True)
    g.run(me + "MusselVanish", Index=g.get("FeedPick"))
    g.run(me + "SaveMussel")
    g.set("FeedHeld", -1)
    g.set("FeedStill", 0.0)
    g.set("FeedLure", -1)
    g.set("FeedFed", g.op("Add_IntInt", A=g.get("FeedFed"), B=1))
    g.run(me + "CountStat", Key="fishFeeds", Amount=1)  # main.js onFeed: bump('fishFeeds')
    # discoverCreature(`fish:<species>`, 'feed'): the card found and the feed counted (the book lives on the player controller)
    r = side(g)
    pc = r.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    r.branch(r.pure("KismetSystemLibrary:IsValid", Object=pc))
    book = pp.cast_component(r, r.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(BESTIARY)), BESTIARY)
    word = r.item(r.get("SpeciesWord"), r.item(r.get("FishSpecies"), p["Id"]))
    r.run(pp.class_path(BESTIARY) + ":Record", book, Id=r.pure(TEXT + "Concat_StrStr", A="fish:", B=word), Action="feed", Times=1)
    g.ret(Took=True)

    # TickFeed(Delta): the web's W for this frame, `still`, and a new lure
    g, p = pp.function(bp, "TickFeed", [("Delta", pp.REAL)])
    dt = p["Delta"]
    g.set("FeedOn", both(g, g.get("FeedSwimIn"), less(g, minus(g, now(g), g.get("FeedSwimAt")), g.get("FeedFresh"))))
    g.set("FeedEye", g.pure("PlayerCameraManager:GetCameraLocation", g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)))
    g.set("FeedMoving", both(g, g.get("FeedOn"), greater(g, g.get("FeedStroke"), g.get("FeedScareSpeed"))))
    g.set("FeedHeld", -1)
    s = side(g)  # (the hand's cast ends this chain when there is no hand)
    h = hand(s)
    s.branch(s.op("GreaterEqual_IntInt", A=s.get("Held", HAND, h), B=0))
    s.set("FeedPick", s.pure(ARRAY + "Array_Find", TargetArray=s.get("Mussels"), ItemToFind=s.get("HeldActor", HAND, h)))
    s.branch(s.op("GreaterEqual_IntInt", A=s.get("FeedPick"), B=0))
    s.branch(s.item(s.get("MusselCracked"), s.get("FeedPick")))  # (#1950: only a cracked mussel is bait)
    s.set("FeedHeld", s.get("FeedPick"))
    s.set("FeedHand", s.pure("Actor:K2_GetActorLocation", s.item(s.get("Mussels"), s.get("FeedHeld"))))
    g.set("FeedBait", both(g, g.get("FeedOn"), g.op("GreaterEqual_IntInt", A=g.get("FeedHeld"), B=0), not_(g, g.get("FeedMoving"))))
    g.set("FeedStill", g.op("SelectFloat", A=plus(g, g.get("FeedStill"), dt), B=0.0, bPickA=g.get("FeedBait")))
    # a lured fish that is no longer stepped (caught, gone) is no lure any more (the web deletes its entry)
    lured = g.op("GreaterEqual_IntInt", A=g.get("FeedLure"), B=0)
    stale = greater(g, minus(g, now(g), g.item(g.get("FeedSeen"), g.op("Max", A=g.get("FeedLure"), B=0))), g.get("FeedForget"))
    t, other = when(g, both(g, lured, stale))
    t.set("FeedLure", -1)
    close(g, t, other)
    # the nearest free fish, once the swimmer has been still with the bait for `wait` s
    g.branch(both(g, g.get("FeedBait"), g.op("Less_IntInt", A=g.get("FeedLure"), B=0),
                  g.op("GreaterEqual_DoubleDouble", A=g.get("FeedStill"), B=g.get("FeedWait"))))
    g.set("FeedPick", -1)
    g.set("FeedBest", g.get("FeedRadius"))
    i, done = g.count(0, g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("FeedPos")), B=1))
    fresh = g.op("LessEqual_DoubleDouble", A=minus(g, now(g), g.item(g.get("FeedSeen"), i)), B=g.get("FeedForget"))
    g.branch(both(g, fresh, g.item(g.get("FeedFree"), i)))
    g.branch(not_(g, g.pure(me + "FeedBusy", result="Yes", Id=i)))
    d = g.op("Vector_Distance2D", V1=g.item(g.get("FeedPos"), i), V2=g.get("FeedHand"))
    g.branch(less(g, d, g.get("FeedBest")))
    g.set("FeedBest", g.op("Vector_Distance2D", V1=g.item(g.get("FeedPos"), i), V2=g.get("FeedHand")))
    g.set("FeedPick", i)
    f = g.fork(done, 900)
    f.branch(f.op("GreaterEqual_IntInt", A=f.get("FeedPick"), B=0))
    f.set("FeedLure", f.get("FeedPick"))
    f.set("FeedNew", f.get("FeedPick"))


# ---- the swimmer's report from BP_LundenRiverSwim ------------------------------------------------------------------------------
def install_swim(bp, me, surface):
    """TellFeed: the station's FeedSwim(Phase is the surface, StrokeCm there). `surface`: the swim's SURFACE phase."""
    pp.variables(bp, {"FeedStation": ACTOR, "StrokeCm": pp.REAL})
    g, _ = pp.function(bp, "TellFeed")
    t, other = when(g, not_(g, g.pure("KismetSystemLibrary:IsValid", Object=g.get("FeedStation"))))
    t.set("FeedStation", t.pure("GameplayStatics:GetActorOfClass", ActorClass=ST))
    close(g, t, other)
    station = g.cast(g.get("FeedStation"), ("CastToActor",), u.Actor.static_class(), u.load_class(None, ST))
    on = ieq(g, g.get("Phase"), surface)
    g.run(ST + ":FeedSwim", target=station, In=on, Stroke=g.op("SelectFloat", A=g.get("StrokeCm"), B=0.0, bPickA=on))


# ---- the hearts on SiteWorld --------------------------------------------------------------------------------------------------
def hearts_class():
    """BP_LundenRiverFishHearts: Burst(At) and StepHearts every tick (paddock_ponies.py, the web's Hearts)."""
    import paddock_ponies
    from build_pilot_doors import blueprint
    from build_drawings import save
    V, R, B = pp.VEC, pp.REAL, pp.BOOL
    bp, fresh = blueprint(HEARTS, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in ("Burst", "StepHearts"):
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    names = {"Hearts": pp.array(ACTOR), "HeartDir": pp.array(V), "HeartFrom": pp.array(V), "HeartVel": pp.array(V), "HeartStart": R,
             "HeartLife": R, "HeartStagger": R, "HeartCm": R, "HeartScale": R, "HeartsLive": B, "HeartNow": R, "HeartDelay": pp.array(R),
             "HeartPhase": pp.array(R), "HeartFade": R, "HeartT": R, "HeartWobble": R, "HeartOut": R, "HeartDrift": R, "Bursts": pp.INT}
    pp.variables(bp, names)
    for name in names:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    paddock_ponies.burst(bp)
    paddock_ponies.step_hearts(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    g.run(pp.class_path(HEARTS) + ":StepHearts")
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def place_hearts(spawner, cls):
    import math
    import paddock_ponies
    c = contract()["hearts"]
    heart, plane = paddock_ponies.heart_material(), u.EditorAssetLibrary.load_asset(paddock_ponies.PLANE)
    actors = []
    for i in range(c["count"]):
        h = spawner.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -100000), u.Rotator())
        h.set_actor_label(f"River fish hearts {i}")
        h.tags = [u.Name("river-fish-heart")]
        comp = h.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(plane)
        comp.set_material(0, heart)
        comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        comp.set_editor_property("cast_shadow", False)
        h.set_actor_scale3d(u.Vector(.001, .001, .001))
        h.set_actor_hidden_in_game(True)
        actors.append(h)
    n = len(actors)
    owner = spawner.spawn_actor_from_class(cls, u.Vector(0, 0, 0), u.Rotator())
    owner.set_actor_label("River fish hearts")
    owner.tags = [u.Name("river-fish-hearts")]
    owner.set_editor_properties({
        "Hearts": actors, "HeartDir": [u.Vector(math.sin(i * 2.39996), math.cos(i * 2.39996), 0) for i in range(n)],
        "HeartFrom": [u.Vector() for _ in range(n)], "HeartVel": [u.Vector() for _ in range(n)], "HeartLife": float(c["life"]),
        "HeartStagger": float(c["stagger"]), "HeartDelay": [i * float(c["stagger"]) for i in range(n)],
        "HeartPhase": [float(i) for i in range(n)], "HeartCm": float(c["cm"]), "HeartScale": float(c["scale"]), "HeartsLive": False})
    return owner


# ---- each fish's own entry in BP_LundenRiverFish -----------------------------------------------------------------------------
FISH_METHODS = ("RiverAt", "FeedFind", "FeedAwake", "FeedProject", "FeedEntry", "FeedGoBack", "FeedFleeTo", "FeedScare", "FeedFx",
                "FeedApproach", "FeedLure", "FeedFlee", "FeedBack", "FeedStep")


def fish_variables():
    station = pp.BP.get_object_reference_type(u.load_class(None, ST))
    hearts = pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(HEARTS)))
    v = {name: pp.REAL for name in ("FeedLookAt", "FeedT", "FeedYaw", "FeedCalm", "FeedS", "FeedD", "FeedSeen", "FeedSide", "FeedLen",
                                    "FeedFace", "FeedStepCm", "FeedDist", "FeedDh", "FeedBS", "FeedBD", "FeedFS", "FeedFD", "FeedES",
                                    "FeedED", "FeedDs", "FeedDd", "FeedL", "FeedNow", "FeedEl", "FeedSd", "FeedK", "FeedRoom",
                                    "FeedProjBest", "FeedProjS", "FeedProjD", "FeedProjT", "RiverLength", "FeedChewVolume",
                                    "FeedBubblesVolume")}
    v.update({name: pp.VEC for name in ("FeedOff", "FeedOff0", "FeedTarget", "FeedA", "FeedHandAt", "FeedEyeAt", "FeedDrawn", "FeedP",
                                        "FeedP0", "FeedH", "FeedEye", "FeedDv", "FeedF", "FeedE", "FeedU", "FeedTv", "FeedAway")})
    v.update({"FeedMode": pp.INT, "FeedFar": pp.BOOL, "FeedHasS": pp.BOOL, "FeedHasDrawn": pp.BOOL, "FeedFaced": pp.BOOL,
              "FeedFront": pp.BOOL, "FeedFeeds": pp.INT, "FeedScares": pp.INT, "FeedLures": pp.INT,
              "FeedStation": station, "FeedHearts": hearts, "FeedChew": SOUND, "FeedBubbles": SOUND,
              "RiverS": pp.array(pp.REAL), "RiverPoints": pp.array(pp.VEC), "RiverNormals": pp.array(pp.VEC), "RiverHalf": pp.array(pp.REAL)})
    return v


def fish_defaults(fish_spec, row, sounds):
    """Per placed fish: the river frame (site.riverFish.shark.river, as river_shark_attack.defaults), its length and side."""
    r = fish_spec["shark"]["river"]
    c = contract()
    length = next(s["lengthCm"] for s in fish_spec["species"] if s["name"] == row["species"])
    return {"RiverS": [float(v) for v in r["s"]], "RiverPoints": [u.Vector(x, y, 0) for x, y in r["cm"]],
            "RiverNormals": [u.Vector(x, y, 0) for x, y in r["normal"]], "RiverHalf": [float(v) for v in r["halfWidthM"]],
            "RiverLength": float(r["s"][-1]), "FeedLen": float(length), "FeedSide": 1.0 if int(row["id"]) % 2 else -1.0,
            "FeedSeen": -10.0, "FeedLookAt": -10.0, "FeedChew": sounds[0], "FeedBubbles": sounds[1],
            "FeedChewVolume": float(c["sounds"]["chewVolume"]), "FeedBubblesVolume": float(c["sounds"]["bubblesVolume"])}


def st(g):
    return g.get("FeedStation")


def sget(g, name):
    return g.get(name, ST, st(g))


def sset(g, name, value):
    g.set(name, value, ST, st(g))


def install_fish(bp, me):
    """Before Advance (river_fish.py fish_graph), which calls FeedAwake and FeedStep."""
    import river_shark
    C = contract()
    edge_m = C["edgeCm"] / 100.0
    river_shark.river_at(bp)

    # FeedFind: the station (Level_RiverFishing streams in on its own), looked for at most once a second
    g, _ = pp.function(bp, "FeedFind")
    g.branch(not_(g, g.pure("KismetSystemLibrary:IsValid", Object=st(g))))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now(g), B=g.get("FeedLookAt")))
    g.set("FeedLookAt", plus(g, now(g), 1.0))
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=ST)
    g.set("FeedStation", g.cast(found, ("CastToActor",), u.Actor.static_class(), u.load_class(None, ST)))

    # FeedAwake -> Yes: step the fish although the eye is far from its stretch (a swimmer anywhere in the river, or its entry)
    g, _ = pp.function(bp, "FeedAwake", [], [("Yes", pp.BOOL)])
    g.run(me + "FeedFind")
    g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=st(g))), 300).ret(Yes=False)
    g.ret(Yes=either(g, sget(g, "FeedOn"), g.op("NotEqual_IntInt", A=g.get("FeedMode"), B=NONE)))

    # FeedProject(Point) -> S, D: riverProject (m along the centre line, m across it along RiverAt's normal)
    g, p = pp.function(bp, "FeedProject", [("Point", pp.VEC)], [("S", pp.REAL), ("D", pp.REAL)])
    point = flat(g, p["Point"])
    g.set("FeedProjBest", 1.0e12)
    last = g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("RiverPoints")), B=2)
    i, done = g.count(0, last)
    a = g.item(g.get("RiverPoints"), i)
    b = g.item(g.get("RiverPoints"), g.op("Add_IntInt", A=i, B=1))
    ab = vsub(g, b, a)
    g.set("FeedProjT", clamp(g, div(g, g.op("Dot_VectorVector", A=vsub(g, point, a), B=ab),
                                    g.op("FMax", A=g.op("Dot_VectorVector", A=ab, B=ab), B=0.0001)), 0.0, 1.0))
    q = vadd(g, a, g.op("Multiply_VectorFloat", A=ab, B=g.get("FeedProjT")))
    g.branch(less(g, g.op("Vector_Distance2D", V1=point, V2=q), g.get("FeedProjBest")))
    g.set("FeedProjBest", g.op("Vector_Distance2D", V1=point, V2=q))
    s0 = g.item(g.get("RiverS"), i)
    s1 = g.item(g.get("RiverS"), g.op("Add_IntInt", A=i, B=1))
    g.set("FeedProjS", plus(g, s0, mul(g, minus(g, s1, s0), g.get("FeedProjT"))))
    n = g.op("Normal", A=g.op("VLerp", A=g.item(g.get("RiverNormals"), i), B=g.item(g.get("RiverNormals"), g.op("Add_IntInt", A=i, B=1)),
                              Alpha=g.get("FeedProjT")), Tolerance=0.0001)
    g.set("FeedProjD", div(g, g.op("Dot_VectorVector", A=vsub(g, point, q), B=n), 100.0))
    e = g.fork(done, 700)
    e.ret(S=e.get("FeedProjS"), D=e.get("FeedProjD"))

    # FeedEntry(Yaw): FishFeed.entry: a fresh entry at the shared place (mode back, nothing offset), when it has none
    g, p = pp.function(bp, "FeedEntry", [("Yaw", pp.REAL)])
    g.branch(ieq(g, g.get("FeedMode"), NONE))
    for name, value in (("FeedOff", "0,0,0"), ("FeedOff0", "0,0,0"), ("FeedYaw", p["Yaw"]), ("FeedT", 0.0), ("FeedHasDrawn", False),
                        ("FeedMode", BACK)):
        g.set(name, value)

    # FeedGoBack: FishFeed.goBack
    g, _ = pp.function(bp, "FeedGoBack")
    g.branch(g.op("NotEqual_IntInt", A=g.get("FeedMode"), B=BACK))
    g.set("FeedMode", BACK)
    g.set("FeedT", 0.0)
    g.set("FeedOff0", g.get("FeedOff"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=st(g)))
    g.branch(ieq(g, sget(g, "FeedLure"), g.get("Id")))
    sset(g, "FeedLure", -1)

    # FeedFleeTo(Px, Eye): FishFeed.fleeTo: a point in the open channel `flee` further from the swimmer, mostly along the river
    g, p = pp.function(bp, "FeedFleeTo", [("Px", pp.VEC), ("Eye", pp.VEC)])
    a = g.node_of(me + "FeedProject", Point=p["Px"])
    g.set("FeedFS", pp.out(a, "S"))
    g.set("FeedFD", pp.out(a, "D"))
    w = g.node_of(me + "FeedProject", Point=p["Eye"])
    g.set("FeedDs", minus(g, g.get("FeedFS"), pp.out(w, "S")))
    g.set("FeedDd", minus(g, g.get("FeedFD"), pp.out(w, "D")))
    g.set("FeedL", g.op("Sqrt", A=plus(g, mul(g, g.get("FeedDs"), g.get("FeedDs")), mul(g, g.get("FeedDd"), g.get("FeedDd")))))
    tiny = less(g, g.get("FeedL"), 1e-3)
    safe = g.op("FMax", A=g.get("FeedL"), B=1e-3)
    g.set("FeedDs", g.op("SelectFloat", A=g.get("FeedSide"), B=div(g, g.get("FeedDs"), safe), bPickA=tiny))
    g.set("FeedDd", g.op("SelectFloat", A=0.0, B=div(g, g.get("FeedDd"), g.op("FMax", A=g.get("FeedL"), B=1e-3)), bPickA=tiny))
    # (never only sideways: the bank is close)
    t, other = when(g, less(g, g.op("Abs", A=g.get("FeedDs")), 0.6))
    neg = either(t, less(t, t.get("FeedDs"), 0.0), both(t, t.op("EqualEqual_DoubleDouble", A=t.get("FeedDs"), B=0.0), less(t, t.get("FeedSide"), 0.0)))
    t.set("FeedDs", t.op("SelectFloat", A=-0.6, B=0.6, bPickA=neg))
    t.set("FeedDd", mul(t, t.op("SignOfFloat", A=t.get("FeedDd")), 0.8))
    close(g, t, other)
    flee_m = C["fleeCm"] / 100.0
    s = clamp(g, plus(g, g.get("FeedFS"), mul(g, g.get("FeedDs"), flee_m)), 1.0, minus(g, g.get("RiverLength"), 1.0))
    c = g.node_of(me + "RiverAt", S=s)
    g.set("FeedRoom", g.op("FMax", A=minus(g, pp.out(c, "Half"), edge_m), B=0.0))
    room = g.get("FeedRoom")
    d = clamp(g, plus(g, g.get("FeedFD"), mul(g, g.get("FeedDd"), flee_m)), mul(g, room, -1.0), room)
    px, py, pz = comps(g, pp.out(c, "Point"))
    nx, ny, _ = comps(g, pp.out(c, "Normal"))
    g.set("FeedTarget", vec(g, plus(g, px, mul(g, nx, mul(g, d, 100.0))), plus(g, py, mul(g, ny, mul(g, d, 100.0))), 0.0))
    g.set("FeedNow", g.op("Vector_Distance2D", V1=p["Px"], V2=p["Eye"]))
    # (beyond the fish's own stretch of the river the frame is no help: straight away)
    g.branch(less(g, g.op("Vector_Distance2D", V1=g.get("FeedTarget"), V2=p["Eye"]), plus(g, g.get("FeedNow"), C["fleeCm"] / 2)))
    ox, oy, _ = comps(g, vsub(g, p["Px"], p["Eye"]))
    far = greater(g, g.get("FeedNow"), 0.1)
    k = g.op("FMax", A=g.get("FeedNow"), B=0.1)
    ax = g.op("SelectFloat", A=div(g, ox, k), B=ny, bPickA=far)
    ay = g.op("SelectFloat", A=div(g, oy, k), B=mul(g, nx, -1.0), bPickA=far)
    qx, qy, _ = comps(g, p["Px"])
    g.set("FeedTarget", vec(g, plus(g, qx, mul(g, ax, C["fleeCm"])), plus(g, qy, mul(g, ay, C["fleeCm"])), 0.0))

    # FeedScare(Shared, Yaw): a stroke scares the fish near the swimmer, and the one on its way to (or at) the hand
    g, p = pp.function(bp, "FeedScare", [("Shared", pp.VEC), ("Yaw", pp.REAL)])
    px = vadd(g, p["Shared"], g.get("FeedOff"))
    mode = g.get("FeedMode")
    lured = ieq(g, sget(g, "FeedLure"), g.get("Id"))
    near = g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance", V1=px, V2=sget(g, "FeedEye")), B=C["scareCm"])
    fresh = both(g, ieq(g, mode, FLEE), less(g, g.get("FeedT"), C["reaim"]))
    g.branch(both(g, sget(g, "FeedMoving"), either(g, lured, ieq(g, mode, EAT), near), not_(g, fresh)))
    g.run(me + "FeedEntry", Yaw=p["Yaw"])
    t, other = when(g, ieq(g, sget(g, "FeedLure"), g.get("Id")))
    t.set("FeedLure", -1, ST, st(t))
    close(g, t, other)
    g.set("FeedMode", FLEE)
    g.set("FeedT", 0.0)
    g.set("FeedCalm", 0.0)
    g.set("FeedScares", g.op("Add_IntInt", A=g.get("FeedScares"), B=1))
    g.run(me + "FeedFleeTo", Px=vadd(g, p["Shared"], g.get("FeedOff")), Eye=sget(g, "FeedEye"))

    # FeedFx(At): main.js onFeed's hearts, chew and bubbles
    g, p = pp.function(bp, "FeedFx", [("At", pp.VEC)])
    g.set("FeedFeeds", g.op("Add_IntInt", A=g.get("FeedFeeds"), B=1))
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("FeedChew"), VolumeMultiplier=g.get("FeedChewVolume"))
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("FeedBubbles"), VolumeMultiplier=g.get("FeedBubblesVolume"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("FeedHearts")))
    g.run(pp.class_path(HEARTS) + ":Burst", target=g.get("FeedHearts"), At=p["At"])

    # FeedApproach(Delta, Stop): towards the hand from in front of the swimmer (a fish behind or beside the head goes round it)
    g, p = pp.function(bp, "FeedApproach", [("Delta", pp.REAL)])
    dt = p["Delta"]
    hx, hy, _ = comps(g, g.get("FeedH"))
    wx, wy, _ = comps(g, g.get("FeedEye"))
    dx, dy, dz = comps(g, g.get("FeedDv"))
    fx, fy = minus(g, hx, wx), minus(g, hy, wy)
    fl = g.op("Sqrt", A=plus(g, mul(g, fx, fx), mul(g, fy, fy)))
    dh = g.op("FMax", A=g.get("FeedDh"), B=1e-4)
    big = greater(g, fl, 5.0)
    g.set("FeedF", vec(g, g.op("SelectFloat", A=div(g, fx, g.op("FMax", A=fl, B=1e-4)), B=div(g, mul(g, dx, -1.0), dh), bPickA=big),
                       g.op("SelectFloat", A=div(g, fy, g.op("FMax", A=fl, B=1e-4)), B=div(g, mul(g, dy, -1.0), dh), bPickA=big), 0.0))
    ffx, ffy, _ = comps(g, g.get("FeedF"))
    dot = plus(g, mul(g, mul(g, dx, -1.0), ffx), mul(g, mul(g, dy, -1.0), ffy))
    g.set("FeedFront", either(g, less(g, g.get("FeedDh"), 0.01), greater(g, div(g, dot, dh), 0.3)))
    g.set("FeedE", flat(g, vsub(g, g.get("FeedP"), g.get("FeedEye"))))
    g.set("FeedEl", g.op("VSizeXY", A=g.get("FeedE")))
    g.set("FeedTv", g.get("FeedDv"))
    t, other = when(g, not_(g, g.get("FeedFront")))  # behind the eye: beside the head first; beside it: out in front of the hand
    ex, ey, _ = comps(t, t.get("FeedE"))
    fx, fy, _ = comps(t, t.get("FeedF"))
    ahead = plus(t, mul(t, ex, fx), mul(t, ey, fy))
    across = plus(t, mul(t, mul(t, ex, -1.0), fy), mul(t, ey, fx))
    t.set("FeedSd", t.op("SelectFloat", A=t.op("SignOfFloat", A=across), B=t.get("FeedSide"), bPickA=greater(t, t.op("Abs", A=across), 5.0)))
    sd = mul(t, t.get("FeedSd"), C["clearCm"] * 1.3)
    px, py, _ = comps(t, t.get("FeedP"))
    ewx, ewy, _ = comps(t, t.get("FeedEye"))
    hx, hy, _ = comps(t, t.get("FeedH"))
    _, _, tz = comps(t, t.get("FeedDv"))
    beside_x = minus(t, minus(t, plus(t, ewx, mul(t, fx, 30.0)), mul(t, fy, sd)), px)
    beside_y = minus(t, plus(t, plus(t, ewy, mul(t, fy, 30.0)), mul(t, fx, sd)), py)
    front_x = minus(t, plus(t, hx, mul(t, fx, C["leadCm"])), px)
    front_y = minus(t, plus(t, hy, mul(t, fy, C["leadCm"])), py)
    early = less(t, ahead, 15.0)
    t.set("FeedTv", vec(t, t.op("SelectFloat", A=beside_x, B=front_x, bPickA=early), t.op("SelectFloat", A=beside_y, B=front_y, bPickA=early), tz))
    t.set("FeedStepCm", t.op("FMin", A=mul(t, C["speedCm"], dt), B=t.op("VSize", A=t.get("FeedTv"))))  # (no slowing down on the way round)
    close(g, t, other)
    g.set("FeedU", g.op("Normal", A=g.get("FeedTv"), Tolerance=0.0001))
    t, other = when(g, both(g, not_(g, g.get("FeedFront")), less(g, g.get("FeedEl"), C["clearCm"])))  # never closer to the eye than `clear`
    t.set("FeedK", mul(t, 2.0, minus(t, 1.0, div(t, t.get("FeedEl"), C["clearCm"]))))
    ex, ey, _ = comps(t, t.get("FeedE"))
    fx, fy, _ = comps(t, t.get("FeedF"))
    out = greater(t, t.get("FeedEl"), 0.01)
    el = t.op("FMax", A=t.get("FeedEl"), B=0.01)
    ox = t.op("SelectFloat", A=div(t, ex, el), B=mul(t, fx, -1.0), bPickA=out)
    oy = t.op("SelectFloat", A=div(t, ey, el), B=mul(t, fy, -1.0), bPickA=out)
    ux, uy, uz = comps(t, t.get("FeedU"))
    t.set("FeedU", t.op("Normal", A=vec(t, plus(t, ux, mul(t, ox, t.get("FeedK"))), plus(t, uy, mul(t, oy, t.get("FeedK"))), uz), Tolerance=0.0001))
    close(g, t, other)
    ux, uy, uz = comps(g, g.get("FeedU"))
    step = g.get("FeedStepCm")
    g.set("FeedP", vadd(g, g.get("FeedP"), vec(g, mul(g, ux, step), mul(g, uy, step), mul(g, uz, step))))
    g.branch(less(g, g.get("FeedDh"), C["nearCm"]))
    dx, dy, _ = comps(g, g.get("FeedDv"))
    g.set("FeedFace", minus(g, g.op("DegAtan2", Y=dy, X=dx), 90.0))
    g.set("FeedFaced", True)

    # FeedLure(Shared, Delta): FishFeed.update's lure / eat
    g, p = pp.function(bp, "FeedLure", [("Shared", pp.VEC), ("Delta", pp.REAL)])
    dt = p["Delta"]
    g.set("FeedH", sget(g, "FeedHand"))
    g.set("FeedEye", sget(g, "FeedEye"))
    stop = plus(g, div(g, g.get("FeedLen"), 2.0), C["takeCm"])
    mode = g.get("FeedMode")
    rows = iter(range(400, 9000, 260))

    def back(pin, still=False):
        b = g.fork(pin, next(rows))
        b.run(me + "FeedGoBack")
        if still:
            b.set("FeedStill", 0.0, ST, st(b))

    # (the bait is gone or the swimmer left the water; a stroke was handled by FeedScare)
    gone = both(g, not_(g, sget(g, "FeedBait")), ieq(g, mode, LURE))
    nxt = g.branch(gone)
    back(g.exec)
    g.exec = nxt
    tired = both(g, ieq(g, mode, LURE), either(g, g.pure(ST + ":FeedBusy", target=st(g), result="Yes", Id=g.get("Id")),
                                               greater(g, g.get("FeedT"), C["giveUp"])))
    nxt = g.branch(tired)
    back(g.exec, still=True)
    g.exec = nxt
    full = both(g, ieq(g, mode, EAT), either(g, greater(g, g.get("FeedT"), C["eat"]), not_(g, sget(g, "FeedOn"))))
    nxt = g.branch(full)
    back(g.exec)
    g.exec = nxt
    eating = g.branch(ieq(g, mode, EAT))
    # stays at the hand (which may drift) while it eats
    ax, ay, _ = comps(g, g.get("FeedA"))
    stop_ = plus(g, div(g, g.get("FeedLen"), 2.0), C["takeCm"])
    at = vadd(g, g.get("FeedHandAt"), vsub(g, g.get("FeedEye"), g.get("FeedEyeAt")))
    g.set("FeedP", vsub(g, at, vec(g, mul(g, ax, stop_), mul(g, ay, stop_), 0.0)))
    ax, ay, _ = comps(g, g.get("FeedA"))
    g.set("FeedFace", minus(g, g.op("DegAtan2", Y=ay, X=ax), 90.0))
    g.set("FeedFaced", True)
    g = g.fork(eating, next(rows) + 200)
    g.set("FeedDv", vsub(g, g.get("FeedH"), g.get("FeedP")))
    g.set("FeedDh", g.op("VSizeXY", A=g.get("FeedDv")))
    g.set("FeedDist", g.op("VSize", A=g.get("FeedDv")))
    reach = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("FeedDist"), B=plus(g, stop, C["grabCm"])))
    # at the hand (within `grab`: the hand drifts on between two frames): the bait is taken
    took = g.node_of(ST + ":FeedTook", target=st(g), Id=g.get("Id"))
    dx, dy, _ = comps(g, g.get("FeedDv"))
    some = greater(g, g.get("FeedDh"), 1e-4)
    dh = g.op("FMax", A=g.get("FeedDh"), B=1e-4)
    g.set("FeedA", vec(g, g.op("SelectFloat", A=div(g, dx, dh), B=0.0, bPickA=some), g.op("SelectFloat", A=div(g, dy, dh), B=1.0, bPickA=some), 0.0))
    for name, value in (("FeedHandAt", g.get("FeedH")), ("FeedEyeAt", g.get("FeedEye")), ("FeedMode", EAT), ("FeedT", 0.0)):
        g.set(name, value)
    g.set("FeedLure", -1, ST, st(g))
    g.set("FeedStill", 0.0, ST, st(g))
    ax, ay, _ = comps(g, g.get("FeedA"))
    g.set("FeedFace", minus(g, g.op("DegAtan2", Y=ay, X=ax), 90.0))
    g.set("FeedFaced", True)
    g.branch(pp.out(took, "Took"))
    g.run(me + "FeedFx", At=g.get("FeedH"))
    g = g.fork(reach, next(rows) + 400)
    d = g.get("FeedDist")
    v = g.op("SelectFloat", A=C["dashCm"], B=g.op("SelectFloat", A=C["speedCm"], B=C["slowCm"], bPickA=greater(g, d, C["nearCm"])),
             bPickA=greater(g, d, C["sightCm"]))
    g.set("FeedStepCm", g.op("FMin", A=mul(g, v, dt), B=minus(g, g.get("FeedDist"), stop)))
    near = g.branch(g.get("FeedFar"))
    b = g.node_of(me + "FeedProject", Point=g.get("FeedH"))
    g.set("FeedBS", pp.out(b, "S"))
    g.set("FeedBD", pp.out(b, "D"))
    # (its own place in the river frame, kept: re-projecting every frame can stall at a bend)
    t, other = when(g, not_(g, g.get("FeedHasS")))
    a = t.node_of(me + "FeedProject", Point=t.get("FeedP"))
    t.set("FeedS", pp.out(a, "S"))
    t.set("FeedD", pp.out(a, "D"))
    t.set("FeedHasS", True)
    close(g, t, other)
    along = greater(g, mul(g, g.op("Abs", A=minus(g, g.get("FeedBS"), g.get("FeedS"))), 100.0), C["sightCm"])
    close_ = g.branch(both(g, along, greater(g, g.get("FeedDist"), C["sightCm"])))
    # far off: along the channel (never across a bank on a bend)
    stepm = div(g, g.get("FeedStepCm"), 100.0)
    g.set("FeedS", plus(g, g.get("FeedS"), mul(g, g.op("SignOfFloat", A=minus(g, g.get("FeedBS"), g.get("FeedS"))), stepm)))
    c = g.node_of(me + "RiverAt", S=g.get("FeedS"))
    g.set("FeedRoom", g.op("FMax", A=minus(g, pp.out(c, "Half"), edge_m), B=0.0))
    want = clamp(g, g.get("FeedBD"), mul(g, g.get("FeedRoom"), -1.0), g.get("FeedRoom"))
    half = div(g, div(g, g.get("FeedStepCm"), 100.0), 2.0)
    g.set("FeedD", plus(g, g.get("FeedD"), clamp(g, minus(g, want, g.get("FeedD")), mul(g, half, -1.0), half)))
    cx, cy, _ = comps(g, pp.out(c, "Point"))
    nx, ny, _ = comps(g, pp.out(c, "Normal"))
    _, _, pz = comps(g, g.get("FeedP"))
    _, _, dz = comps(g, g.get("FeedDv"))
    rise = clamp(g, dz, mul(g, div(g, g.get("FeedStepCm"), 2.0), -1.0), div(g, g.get("FeedStepCm"), 2.0))
    g.set("FeedP", vec(g, plus(g, cx, mul(g, nx, mul(g, g.get("FeedD"), 100.0))), plus(g, cy, mul(g, ny, mul(g, g.get("FeedD"), 100.0))),
                       plus(g, pz, rise)))
    n = g.fork(near, next(rows) + 600)
    join(n, close_)
    n.set("FeedFar", False)
    n.run(me + "FeedApproach", Delta=dt)

    # FeedFlee(Shared, Delta): darting to the target, back to its own depth as it goes; calm there, then back
    g, p = pp.function(bp, "FeedFlee", [("Shared", pp.VEC), ("Delta", pp.REAL)])
    dt = p["Delta"]
    g.set("FeedDv", flat(g, vsub(g, g.get("FeedTarget"), g.get("FeedP"))))
    g.set("FeedDist", g.op("VSizeXY", A=g.get("FeedDv")))
    g.set("FeedStepCm", g.op("FMin", A=mul(g, C["fleeSpeedCm"], dt), B=g.get("FeedDist")))
    dx, dy, _ = comps(g, g.get("FeedDv"))
    moves = greater(g, g.get("FeedDist"), 0.1)
    k = div(g, g.get("FeedStepCm"), g.op("FMax", A=g.get("FeedDist"), B=0.1))
    _, _, pz = comps(g, g.get("FeedP"))
    _, _, sz = comps(g, p["Shared"])
    lift = clamp(g, minus(g, sz, pz), mul(g, -C["slowCm"], dt), mul(g, C["slowCm"], dt))
    g.set("FeedP", vadd(g, g.get("FeedP"), vec(g, g.op("SelectFloat", A=mul(g, dx, k), B=0.0, bPickA=moves),
                                                g.op("SelectFloat", A=mul(g, dy, k), B=0.0, bPickA=moves), lift)))
    g.set("FeedOff", vsub(g, g.get("FeedP"), p["Shared"]))
    g.branch(less(g, minus(g, g.get("FeedDist"), g.get("FeedStepCm")), 5.0))
    g.set("FeedCalm", plus(g, g.get("FeedCalm"), dt))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("FeedCalm"), B=C["calm"]))
    g.run(me + "FeedGoBack")

    # FeedBack(Shared): the offset eases to nothing over `back` s; then the entry is gone (the fish is the shared one again)
    g, p = pp.function(bp, "FeedBack", [("Shared", pp.VEC)])
    done = g.branch(less(g, g.get("FeedT"), C["back"]))
    tt = clamp(g, div(g, g.get("FeedT"), C["back"]), 0.0, 1.0)
    g.set("FeedK", minus(g, 1.0, mul(g, mul(g, tt, tt), minus(g, 3.0, mul(g, tt, 2.0)))))
    ox, oy, oz = comps(g, g.get("FeedOff0"))
    k = g.get("FeedK")
    g.set("FeedOff", vec(g, mul(g, ox, k), mul(g, oy, k), mul(g, oz, k)))
    g.set("FeedP", vadd(g, p["Shared"], g.get("FeedOff")))
    e = g.fork(done, 500)
    for name, value in (("FeedMode", NONE), ("FeedOff", "0,0,0"), ("FeedHasDrawn", False)):
        e.set(name, value)

    # FeedStep(Shared, SharedYaw, Delta) -> Draw, Yaw, On: one frame of this fish's entry over its shared place
    g, p = pp.function(bp, "FeedStep", [("Shared", pp.VEC), ("SharedYaw", pp.REAL), ("Delta", pp.REAL)],
                       [("Draw", pp.VEC), ("Yaw", pp.REAL), ("On", pp.BOOL)])
    shared, dt = p["Shared"], p["Delta"]
    rows = iter(range(500, 9000, 260))

    def off(pin):
        o = g.fork(pin, next(rows))
        o.ret(Draw=shared, Yaw=p["SharedYaw"], On=False)

    off(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=st(g))))
    # out of sight / gone for a while: no entry any more
    t, other = when(g, greater(g, minus(g, now(g), g.get("FeedSeen")), C["forget"]))
    for name, value in (("FeedMode", NONE), ("FeedOff", "0,0,0"), ("FeedHasDrawn", False)):
        t.set(name, value)
    close(g, t, other)
    g.set("FeedSeen", now(g))
    # a new lure picked by the coordinator
    t, other = when(g, ieq(g, sget(g, "FeedNew"), g.get("Id")))
    t.run(me + "FeedEntry", Yaw=p["SharedYaw"])
    for name, value in (("FeedMode", LURE), ("FeedT", 0.0), ("FeedFar", True), ("FeedHasS", False)):
        t.set(name, value)
    t.set("FeedLures", t.op("Add_IntInt", A=t.get("FeedLures"), B=1))
    t.set("FeedNew", -1, ST, st(t))
    close(g, t, other)
    g.run(me + "FeedScare", Shared=shared, Yaw=p["SharedYaw"])

    def report(c, pos, free):
        c.run(ST + ":FeedReport", target=st(c), Id=c.get("Id"), Pos=pos, Free=free)

    idle = g.branch(g.op("NotEqual_IntInt", A=g.get("FeedMode"), B=NONE))
    i = g.fork(idle, next(rows))
    report(i, shared, True)
    i.ret(Draw=shared, Yaw=p["SharedYaw"], On=False)
    # where it was drawn last frame: its own swimming (not the shared fish's) moves it from there
    g.set("FeedP", g.op("SelectVector", A=g.get("FeedDrawn"), B=vadd(g, shared, g.get("FeedOff")), bPickA=g.get("FeedHasDrawn")))
    g.set("FeedP0", g.get("FeedP"))
    g.set("FeedT", plus(g, g.get("FeedT"), dt))
    g.set("FeedFaced", False)
    t, other = when(g, either(g, ieq(g, g.get("FeedMode"), LURE), ieq(g, g.get("FeedMode"), EAT)))
    t.run(me + "FeedLure", Shared=shared, Delta=dt)
    close(g, t, other)
    t, other = when(g, ieq(g, g.get("FeedMode"), FLEE))
    t.run(me + "FeedFlee", Shared=shared, Delta=dt)
    f = g.fork(other, next(rows))
    b, rest = when(f, ieq(f, f.get("FeedMode"), BACK))
    b.run(me + "FeedBack", Shared=shared)
    r = f.fork(rest, next(rows))
    r.set("FeedOff", vsub(r, r.get("FeedP"), shared))
    f.exec = b.exec
    join(f, r.exec)
    g.exec = t.exec
    join(g, f.exec)
    gone = g.branch(g.op("NotEqual_IntInt", A=g.get("FeedMode"), B=NONE))
    i = g.fork(gone, next(rows))
    report(i, shared, True)
    i.ret(Draw=shared, Yaw=p["SharedYaw"], On=False)
    # the heading follows the way the drawn fish moves (or the hand, close to it)
    mx, my, _ = comps(g, vsub(g, g.get("FeedP"), g.get("FeedP0")))
    g.set("FeedDrawn", g.get("FeedP"))
    g.set("FeedHasDrawn", True)
    moving = both(g, not_(g, g.get("FeedFaced")), greater(g, dt, 0.0),
                  greater(g, div(g, g.op("Sqrt", A=plus(g, mul(g, mx, mx), mul(g, my, my))), g.op("FMax", A=dt, B=1e-4)), 5.0))
    t, other = when(g, moving)
    mx, my, _ = comps(t, t.op("Subtract_VectorVector", A=t.get("FeedP"), B=t.get("FeedP0")))
    t.set("FeedFace", minus(t, t.op("DegAtan2", Y=my, X=mx), 90.0))
    t.set("FeedFaced", True)
    close(g, t, other)
    t, other = when(g, both(g, not_(g, g.get("FeedFaced")), ieq(g, g.get("FeedMode"), BACK)))
    t.set("FeedFace", p["SharedYaw"])
    t.set("FeedFaced", True)
    close(g, t, other)
    t, other = when(g, g.get("FeedFaced"))
    turn = mul(t, C["turnDeg"], dt)
    delta = t.op("NormalizeAxis", Angle=minus(t, t.get("FeedFace"), t.get("FeedYaw")))
    t.set("FeedYaw", plus(t, t.get("FeedYaw"), clamp(t, delta, mul(t, turn, -1.0), turn)))
    close(g, t, other)
    report(g, vadd(g, shared, g.get("FeedOff")), ieq(g, g.get("FeedMode"), BACK))
    g.ret(Draw=g.get("FeedP"), Yaw=g.get("FeedYaw"), On=True)
