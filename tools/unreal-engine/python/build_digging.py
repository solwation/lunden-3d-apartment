"""#3581: the sandboxes' toys, digging on a lawn for worms, and the worms (the web's #3572: src/digging.js, src/sandpitmodels.js).

    run-python.ps1 tools/unreal-engine/python/build_digging.py [measurements.json] [--check | --force]

BP_LundenDigging stands in Level_Digging with the seven toys, DIGGING.maxWorms worms and DIGGING.maxHoles turned turfs, made from the
zone `digging-props` (export-digging.js, measurements interaction.digging). build_hand_classes.py builds it before the hand compiles:
the hand calls it (digging_hand.py), and so does the hedgehogs' brain (hedgehogs.py Yard).

- The toys are carry items (`carry:<id>` on a grab box) whose home is where they lie in the sand.
- Dig(Held, Location, Normal, Lawn): E with the spade where it could be put down. On a lawn it digs; DigRefusal (digging.js digRefusal)
  says why not anywhere else, and the hand puts the spade down there, as it does for somebody crouching. TickDig moves the spade
  (Digging.stab) and stops when the hand changes or one walks off (LIFE.job); Turn leaves the hole and perhaps a worm.
- The holes' grass closes over them in DIGGING.regrow real seconds; holes and worms are in the player's save (KitchenValues `digging.*`).
- A worm on grass stays up for a while, longer while a hedgehog is on its way (ClaimWorm), and then goes down; `Lying` is the worms a
  hedgehog can smell, EatWorm takes one away. Elsewhere, in the hand or in a place it just stays.

Not as on the web: the worms are not shared with the room, each takes a place of its own in the inventory (the web stacks them), and
E lays the spade down on a lawn only when crouching (the web has a choice list). The worm's wriggle is its material's.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
from build_stats import count_function  # noqa: E402
from hedgehogs import M  # noqa: E402
from river_fishing_input import controller, pawn, typed_component  # noqa: E402

ASSETS = u.EditorAssetLibrary
LEVELS = u.EditorLoadingAndSavingUtils
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
FOLDER = "/Game/Lunden/Generated/Digging"
CONTROL, LEVEL = FOLDER + "/BP_LundenDigging", FOLDER + "/Level_Digging"
ME = pp.class_path(CONTROL) + ":"
DISK = PROJECT / "Content" / FOLDER.removeprefix("/Game/")
STAMP = DISK / "digging-stamp.json"
TAG, TOY, WORM, HOLE = "digging:station", "digging:toy", "digging:worm", "digging:hole"
MASTER, WORM_MASTER = "/Game/Lunden/Materials/M_LundenGltfVertexColor", FOLDER + "/M_LundenWorm"
HAND, STEP = pp.class_path("/Game/Lunden/Player/BPC_LundenHand"), pp.class_path("/Game/Lunden/Player/BPC_LundenStepSurface")
SKY = pp.class_path("/Game/Lunden/Lighting/BP_LundenSky")
SEASON = "/Game/Lunden/Seasons/MPC_LundenVegetation.MPC_LundenVegetation"
SAVE, LIBRARY = pp.class_path("/Game/Lunden/Save/SG_LundenSave"), pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
TRANSCRIBED = "d047755901da286aa2de83e92c7851281c209f2dff3a55e3ca7023ac04c8778f"  # src/audio.js dig(), to its closing "},"
WALK_CM = 60.0  # src/config.js LIFE.job.walk: further off than this the digging stops
DEPTH = 5000.0  # cm below the sandbox where the unused worms and turfs wait
GROUND_CM = 35.0  # a worm put down this near the height of one's own feet lies on the ground and not on a table or a bench (*guess*)
HINT = "Använd spaden på en gräsmatta för att gräva. Huka dig om du vill lägga ner den där."  # (ours: the web shows its choices)
V, R, I, B, S, ROT = pp.VEC, pp.REAL, pp.INT, pp.BOOL, pp.STRING, pp.ROT
A, K, TEXT, MAP = "KismetArrayLibrary:", "KismetSystemLibrary:", "KismetStringLibrary:", "/Script/Engine.BlueprintMapLibrary:"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
MESH = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())

VARS = {
    "Now": R, "Sky": ACTOR, "WetUntil": R, "Slow": R, "Loaded": B, "Profile": S, "Off": B, "WasOff": B, "Hinted": B,
    "Toys": pp.array(ACTOR), "ToyBoxes": pp.array(ACTOR), "ToyIn": pp.array(B), "ToySpade": pp.array(B), "ToyDown": pp.array(MESH), "ToyUp": pp.array(MESH),
    "Spade": ACTOR, "DigT": R, "DigAt": V, "DigUp": V, "DigFrom": V, "DigStab": I, "DigLoc": V, "DigRot": ROT, "DigOffset": V, "Down": R, "K": R, "DigSounds": pp.array(SOUND), "Digs": I,
    "Holes": pp.array(ACTOR), "HoleT": pp.array(R), "HoleAt": pp.array(V), "HoleUp": pp.array(V), "HoleYaw": pp.array(R), "Hole": I, "Oldest": R, "Left": R,
    "Worms": pp.array(ACTOR), "WormBoxes": pp.array(ACTOR), "WormUsed": pp.array(B), "WormIn": pp.array(B), "WormGrass": pp.array(B), "WormT": pp.array(R),
    "WormStay": pp.array(R), "WormDown": pp.array(R), "WormClaim": pp.array(R), "WormAt": pp.array(V), "WormYaw": pp.array(R), "Worm": I, "WormMesh": MESH,
    "WormHeldMesh": MESH, "Lying": pp.array(ACTOR), "Roll": R, "Odds": R, "Found": I, "Chance": R, "Wet": R, "Side": V, "Point": V,
}
FUNCTIONS = ("Clock", "Say", "InHand", "HandIndex", "Within", "DigRefusal", "SaveDigging", "ShowHole", "WormGone", "LayWorm", "EatWorm", "ClaimWorm", "OnGrass",
             "CountStat", "Turn", "Rest", "Dig", "TickDig", "TickToys", "TickWorms", "Weather", "Restore", "Step")


def put(g, name, index, value):
    g.run(A + "Array_Set", TargetArray=g.get(name), Index=index, Item=value, bSizeToFit=True)


def join(g, *pins):
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_0")
    for pin in pins:
        pp.link(pin, pp.inp(node, "execute"))
    return g


def last(g, name): return M(g).isub(M(g).count(name), 1)
def hand(g): return typed_component(g, pawn(g), HAND)
def key(g, kind, index, field):
    text = lambda a, b: g.pure(TEXT + "Concat_StrStr", A=a, B=b)  # noqa: E731
    return text(text(f"digging.{kind}.", g.pure(TEXT + "Conv_IntToString", InInt=index)), "." + field)
def valid(g, thing): return g.pure(K + "IsValid", Object=thing)
def where(g, actor): return g.pure("Actor:K2_GetActorLocation", target=actor)
def smooth(m, t):
    c = m.g.op("FClamp", Value=t, Min=0.0, Max=1.0)
    return m.mul(m.mul(c, c), m.sub(3.0, m.mul(c, 2.0)))
def mesh(g, actor, asset):
    g.run("StaticMeshComponent:SetStaticMesh", target=g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", actor), NewMesh=asset)


def actor_part(g, name, index):
    """The array's actor as the StaticMeshActor it is."""
    return g.cast(g.item(g.get(name), index), ["CastToActor"], u.Actor.static_class(), u.StaticMeshActor.static_class())


# the hand, the clock and the ground --------------------------------------------------------------------------------------

def small(bp, spec):
    g, _ = pp.function(bp, "Clock")  # Now: the UTC clock since the epoch the hedgehogs share
    start = g.op("MakeDateTime", Year=1970, Month=1, Day=1)
    g.set("Now", M(g).sub(g.pure("KismetMathLibrary:GetTotalSeconds", A=g.op("Subtract_DateTimeDateTime", A=g.op("UtcNow"), B=start)), float(spec["epoch"])))

    g, p = pp.function(bp, "Say", [("Words", S)])  # the hand's badge line
    g.run(HAND + ":Say", target=hand(g), Text=p["Words"])

    g, p = pp.function(bp, "InHand", [("Thing", ACTOR)], [("Yes", B)])  # in the hand or in one of its places
    h = hand(g)
    slot = g.pure(A + "Array_Find", TargetArray=g.get("SlotActors", HAND, h), ItemToFind=p["Thing"])
    g.ret(Yes=M(g).both(g.op("GreaterEqual_IntInt", A=slot, B=0),
                        g.op("GreaterEqual_IntInt", A=g.item(g.get("SlotItems", HAND, h), g.op("Max", A=slot, B=0)), B=0)))

    g, p = pp.function(bp, "HandIndex", [("Box", ACTOR)], [("Index", I)])  # which of the hand's items the grab box is (its tag carry:<id>)
    # (the box is asked for each tag: in an actor's own graph a Get of `Tags` reads the actor itself, whatever it is given)
    tag, i, done = g.loop(g.get("ItemTags", HAND, hand(g)))
    carry = g.pure(TEXT + "Conv_StringToName", InString=g.pure(TEXT + "Concat_StrStr", A="carry:", B=g.pure(TEXT + "Conv_NameToString", InName=tag)))
    g.branch(g.pure("Actor:ActorHasTag", p["Box"], Tag=carry))
    g.ret(Index=i)
    g.fork(done, 500).ret(Index=-1)


def ground(bp, spec):
    """Within(At) -> Box: 1 in a sandbox, 2 in a cultivation box, 0 elsewhere. DigRefusal(At) -> Why: src/digging.js digRefusal, "" on a lawn.
    OnGrass(At) -> Yes: Digging.onGrass; the height is compared with one's own feet (the web: with the drawn ground)."""
    say = spec["say"]
    g, p = pp.function(bp, "Within", [("At", V)], [("Box", I)])
    for kind, rows in ((1, spec["sandboxes"]), (2, spec["beds"])):
        for x0, y0, x1, y1 in rows:
            m = M(g)
            x, y = m.x(p["At"]), m.y(p["At"])
            other = g.branch(m.both(m.both(m.ge(x, float(x0)), m.le(x, float(x1))), m.both(m.ge(y, float(y0)), m.le(y, float(y1)))))
            g.ret(Box=kind)
            g = g.fork(other, g.y + 250)
    g.ret(Box=0)

    def name_is(g, pin, text): return g.op("EqualEqual_NameName", A=pin, B=text)
    g, p = pp.function(bp, "DigRefusal", [("At", V)], [("Why", S)])
    step = g.node_of(STEP + ":StepInfo", typed_component(g, pawn(g), STEP), Location=p["At"])
    box, surface = g.pure(ME + "Within", result="Box", At=p["At"]), pp.out(step, "Surface")
    snow = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=SEASON, ParameterName="SnowLies")
    m = M(g)
    for holds, why in ((m.eq(box, 1), "sand"), (m.eq(box, 2), "bed"), (m.no(name_is(g, pp.out(step, "Where"), "ground")), "floor"), (pp.out(step, "Road"), "road"),
                       (name_is(g, surface, "hard"), "hard"), (m.no(name_is(g, surface, "grass")), "gravel"), (m.ge(snow, 0.5), "frozen")):
        other = g.branch(holds)
        g.ret(Why=say[why])
        g = g.fork(other, g.y + 250)
    g.ret(Why="")

    g, p = pp.function(bp, "OnGrass", [("At", V)], [("Yes", B)])
    sensor = typed_component(g, pawn(g), STEP)
    step = g.node_of(STEP + ":StepInfo", sensor, Location=p["At"])
    feet = g.node_of(STEP + ":FeetLocation", sensor)
    m = M(g)
    low = m.lt(g.op("Abs", A=m.sub(g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=p["At"]),
                                   g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=pp.out(feet, "Location")))), GROUND_CM)
    lawn = m.both(name_is(g, pp.out(step, "Surface"), "grass"), name_is(g, pp.out(step, "Where"), "ground"))
    g.ret(Yes=m.both(m.both(low, lawn), m.no(m.eq(g.pure(ME + "Within", result="Box", At=p["At"]), 1))))


# the save ----------------------------------------------------------------------------------------------------------------

HOLE_ROW, WORM_ROW = ("t", "x", "y", "z", "nx", "ny", "yaw"), ("used", "grass")


def saving(bp):
    g, _ = pp.function(bp, "SaveDigging")
    g.branch(g.get("Loaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(TEXT + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    row = g.get("KitchenValues", SAVE, saved)

    def keep(g, kind, n, **values):
        for field, value in values.items():
            g.run(MAP + "Map_Add", TargetMap=row, Key=key(g, kind, n, field), Value=value)
    n, done = g.count(0, last(g, "Holes"))
    m, at, up = M(g), g.item(g.get("HoleAt"), n), g.item(g.get("HoleUp"), n)
    keep(g, "hole", n, t=g.item(g.get("HoleT"), n), x=m.x(at), y=m.y(at), z=g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=at),
         nx=m.x(up), ny=m.y(up), yaw=g.item(g.get("HoleYaw"), n))
    g = g.fork(done, 700)
    n, done = g.count(0, last(g, "Worms"))
    m = M(g)
    keep(g, "worm", n, used=m.pick(1.0, 0.0, g.item(g.get("WormUsed"), n)), grass=m.pick(1.0, 0.0, g.item(g.get("WormGrass"), n)))
    g = g.fork(done, 1400)
    g.run(LIBRARY + ":WriteSave", Save=saved)


def restore(bp, spec):
    """Restore: once the hand has put its things where they lay (HomeReady): the holes and the worms of this player."""
    g, _ = pp.function(bp, "Restore")
    g.branch(g.get("HomeReady", HAND, hand(g)))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    row = g.get("KitchenValues", SAVE, saved)
    g.run(ME + "Clock")

    def kept(g, kind, n, field): return pp.out(g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, kind, n, field)), "Value")
    n, done = g.count(0, last(g, "Holes"))
    m = M(g)
    g.branch(pp.out(g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, "hole", n, "t")), "ReturnValue"))
    t = kept(g, "hole", n, "t")
    g.branch(m.both(m.gt(t, 0.0), m.ge(g.get("Now"), m.sub(t, 60.0))))
    put(g, "HoleT", n, t)
    put(g, "HoleAt", n, m.vec(*(kept(g, "hole", n, f) for f in ("x", "y", "z"))))
    nx, ny = kept(g, "hole", n, "nx"), kept(g, "hole", n, "ny")
    put(g, "HoleUp", n, m.vec(nx, ny, g.op("Sqrt", A=g.op("FMax", A=m.sub(1.0, m.add(m.mul(nx, nx), m.mul(ny, ny))), B=0.0))))
    put(g, "HoleYaw", n, kept(g, "hole", n, "yaw"))
    g.run(ME + "ShowHole", Index=n)
    g = g.fork(done, 900)
    n, done = g.count(0, last(g, "Worms"))
    m = M(g)
    g.branch(pp.out(g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, "worm", n, "used")), "ReturnValue"))
    g.branch(m.gt(kept(g, "worm", n, "used"), 0.5))
    worm = g.item(g.get("Worms"), n)
    # (a worm the hand no longer knows a place for is still at its level start, deep down: it is free)
    g.branch(m.either(g.pure(ME + "InHand", result="Yes", Thing=worm), m.gt(g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=where(g, worm)), -DEPTH / 2)))
    put(g, "WormUsed", n, True)
    put(g, "WormGrass", n, m.gt(kept(g, "worm", n, "grass"), 0.5))
    put(g, "WormStay", n, g.op("RandomFloatInRange", Min=float(spec["stay"] - spec["spread"]), Max=float(spec["stay"] + spec["spread"])))
    put(g, "WormAt", n, where(g, worm))
    put(g, "WormYaw", n, g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=g.pure("Actor:K2_GetActorRotation", target=worm)))
    g.branch(m.no(g.pure(ME + "InHand", result="Yes", Thing=worm)))
    g.run("Actor:SetActorHiddenInGame", worm, bNewHidden=False)
    g.run("Actor:SetActorEnableCollision", g.item(g.get("WormBoxes"), n), bNewActorEnableCollision=True)
    g = g.fork(done, 1800)
    g.set("Loaded", True)


# the holes and the worms -------------------------------------------------------------------------------------------------

def holes(bp, spec):
    """ShowHole(Index): Digging.draw for one: along the slope, sinking and flattening over the last `fade` seconds, gone after `regrow`."""
    g, p = pp.function(bp, "ShowHole", [("Index", I)])
    n, m = p["Index"], M(g)
    g.set("Left", m.sub(float(spec["regrow"]), m.sub(g.get("Now"), g.item(g.get("HoleT"), n))))
    closed = g.branch(m.both(m.gt(g.item(g.get("HoleT"), n), 0.0), m.gt(g.get("Left"), 0.0)))
    k = g.op("FClamp", Value=m.div(g.get("Left"), float(spec["fade"])), Min=0.01, Max=1.0)
    yaw = g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.item(g.get("HoleYaw"), n))
    turf = g.item(g.get("Holes"), n)
    g.run("Actor:K2_SetActorTransform", turf, bSweep=False, bTeleport=True, NewTransform=g.op(
        "MakeTransform", Location=m.vadd(g.item(g.get("HoleAt"), n), m.vec(0.0, 0.0, m.mul(m.sub(1.0, k), -3.0))), Scale=m.vec(1.0, 1.0, k),
        Rotation=g.op("MakeRotFromZX", Z=g.item(g.get("HoleUp"), n), X=g.op("GetForwardVector", InRot=yaw))))
    g.run("Actor:SetActorHiddenInGame", turf, bNewHidden=False)
    e = g.fork(closed, 500)
    put(e, "HoleT", n, 0.0)
    e.run("Actor:SetActorHiddenInGame", e.item(e.get("Holes"), n), bNewHidden=True)


def worms(bp, spec):
    """WormGone(Index), LayWorm(At, Yaw) -> Ok, EatWorm(Thing), ClaimWorm(Thing)."""
    g, p = pp.function(bp, "WormGone", [("Index", I)])
    n = p["Index"]
    worm, box = g.item(g.get("Worms"), n), g.item(g.get("WormBoxes"), n)
    for name, value in (("WormUsed", False), ("WormGrass", False), ("WormDown", 0.0), ("WormIn", False)):
        put(g, name, n, value)
    g.run(A + "Array_RemoveItem", TargetArray=g.get("Lying"), Item=worm)
    g.run("Actor:SetActorHiddenInGame", worm, bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", box, bNewActorEnableCollision=False)
    g.set("Found", g.pure(ME + "HandIndex", result="Index", Box=box))
    unknown = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    g.run(HAND + ":RememberHome", target=hand(g), Placed=True, Index=g.get("Found"), Thing=worm, Returned=True)  # (no place to come back to)
    join(g, unknown)
    g.run(ME + "SaveDigging")

    g, p = pp.function(bp, "LayWorm", [("At", V), ("Yaw", R)], [("Ok", B)])
    g.set("Worm", g.pure(A + "Array_Find", TargetArray=g.get("WormUsed"), ItemToFind=False))
    none = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Worm"), B=0))
    n = g.get("Worm")
    worm, box = g.item(g.get("Worms"), n), g.item(g.get("WormBoxes"), n)
    for name, value in (("WormUsed", True), ("WormIn", False), ("WormGrass", True), ("WormT", 0.0), ("WormDown", 0.0), ("WormClaim", 0.0), ("WormAt", p["At"]), ("WormYaw", p["Yaw"]),
                        ("WormStay", g.op("RandomFloatInRange", Min=float(spec["stay"] - spec["spread"]), Max=float(spec["stay"] + spec["spread"])))):
        put(g, name, n, value)
    g.run("Actor:K2_SetActorLocationAndRotation", worm, NewLocation=p["At"], NewRotation=g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=p["Yaw"]), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", worm, bNewHidden=False)
    g.run("Actor:SetActorEnableCollision", box, bNewActorEnableCollision=True)
    g.set("Found", g.pure(ME + "HandIndex", result="Index", Box=box))
    unknown = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    g.run(HAND + ":RememberHome", target=hand(g), Placed=True, Index=g.get("Found"), Thing=worm, Returned=False)
    join(g, unknown)
    g.ret(Ok=True)
    g.fork(none, 700).ret(Ok=False)

    for name, then in (("EatWorm", lambda g, n: g.run(ME + "WormGone", Index=n)), ("ClaimWorm", lambda g, n: put(g, "WormClaim", n, 1.0))):
        g, p = pp.function(bp, name, [("Thing", ACTOR)])
        n = g.pure(A + "Array_Find", TargetArray=g.get("Worms"), ItemToFind=p["Thing"])
        g.branch(g.op("GreaterEqual_IntInt", A=n, B=0))
        g.branch(g.item(g.get("WormUsed"), n))
        then(g, n)


def turn(bp, spec):
    """Turn: Digging.turn: the turf at DigAt is turned, and there may be a worm on the edge of the hole toward the one who dug."""
    say = spec["say"]
    g, _ = pp.function(bp, "Turn")
    m = M(g)
    g.set("Hole", 0)
    g.set("Oldest", 1e12)
    n, done = g.count(0, last(g, "Holes"))  # a free turf (its time is 0), else the oldest hole's
    g.branch(M(g).lt(g.item(g.get("HoleT"), n), g.get("Oldest")))
    g.set("Oldest", g.item(g.get("HoleT"), n))
    g.set("Hole", n)
    g = g.fork(done, 400)
    m, n = M(g), g.get("Hole")
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    off = m.vsub(eye, g.get("DigAt"))
    g.set("Side", g.op("Normal", A=m.vec(m.x(off), m.y(off), 0.0)))
    yaw = m.sub(0.0, g.op("DegAtan2", Y=m.x(g.get("Side")), X=m.y(g.get("Side"))))  # (the model's +Y, the web's +z, toward the digger)
    for name, value in (("HoleT", g.op("FMax", A=g.get("Now"), B=1.0)), ("HoleAt", g.get("DigAt")), ("HoleUp", g.get("DigUp")), ("HoleYaw", yaw)):
        put(g, name, n, value)
    g.run(ME + "ShowHole", Index=n)
    g.set("Digs", m.iadd(g.get("Digs"), 1))
    full = m.no(g.pure(A + "Array_Contains", TargetArray=g.get("WormUsed"), ItemToFind=False))
    g.set("Odds", m.pick(0.0, m.pick(g.get("Wet"), g.get("Chance"), m.lt(g.get("Now"), g.get("WetUntil"))), full))
    g.set("Roll", g.op("RandomFloat"))
    nothing = g.branch(m.lt(g.get("Roll"), g.get("Odds")))
    beside = m.times(g.get("Side"), float(spec["besideCm"]))
    up = g.get("DigUp")
    drop = m.sub(0.0, m.div(m.add(m.mul(m.x(up), m.x(beside)), m.mul(m.y(up), m.y(beside))),
                            g.op("FMax", A=g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=up), B=0.2)))
    g.set("Point", m.vadd(m.vadd(g.get("DigAt"), beside), m.vec(0.0, 0.0, m.add(drop, 0.3))))
    g.run(ME + "LayWorm", At=g.get("Point"), Yaw=m.sub(g.item(g.get("HoleYaw"), n), float(spec["wormTurn"])))
    g.run(ME + "Say", Words=say["found"])
    g.run(ME + "CountStat", Key="wormsDug", Amount=1)
    g.run(ME + "SaveDigging")
    e = g.fork(nothing, 1100)
    e.run(ME + "Say", Words=e.op("SelectString", A=say["many"], B=say["none"], bPickA=e.op("LessEqual_DoubleDouble", A=e.get("Odds"), B=0.0)))
    e.run(ME + "SaveDigging")


# the spade ---------------------------------------------------------------------------------------------------------------

def digging(bp, spec):
    say = spec["say"]
    g, _ = pp.function(bp, "Rest")  # the spade as it is held
    g.set("DigT", -1.0)
    g.set("DigOffset", M(g).vec(0.0, 0.0, 0.0))
    g.branch(valid(g, g.get("Spade")))
    h = hand(g)
    g.branch(M(g).both(g.op("GreaterEqual_IntInt", A=g.get("Held", HAND, h), B=0), g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, h), B=g.get("Spade"))))
    g.run("Actor:K2_SetActorRelativeLocation", g.get("Spade"), NewRelativeLocation=g.get("DigLoc"), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", g.get("Spade"), NewRelativeRotation=g.get("DigRot"), bSweep=False, bTeleport=True)

    g, p = pp.function(bp, "Dig", [("Held", ACTOR), ("Location", V), ("Normal", V), ("Lawn", B)], [("Used", B)])
    m = M(g)
    toy = g.pure(A + "Array_Find", TargetArray=g.get("Toys"), ItemToFind=p["Held"])
    outs = [g.branch(m.both(p["Lawn"], m.both(g.op("GreaterEqual_IntInt", A=toy, B=0), g.item(g.get("ToySpade"), g.op("Max", A=toy, B=0)))))]
    busy = g.branch(m.lt(g.get("DigT"), 0.0))
    outs.append(g.branch(m.no(g.pure("NavMovementComponent:IsCrouching", target=g.pure("Pawn:GetMovementComponent", target=pawn(g))))))  # (crouching: put it down)
    why = g.pure(ME + "DigRefusal", result="Why", At=p["Location"])
    lawn = g.branch(g.pure(TEXT + "NotEqual_StrStr", A=why, B=""))
    g.run(ME + "Say", Words=why)
    outs.append(g.exec)
    g = g.fork(lawn, 500)
    n, clear = g.count(0, last(g, "Holes"))
    m = M(g)
    g.branch(m.both(m.gt(g.item(g.get("HoleT"), n), 0.0), m.lt(m.apart(g.item(g.get("HoleAt"), n), p["Location"]), float(spec["spaceCm"]))))
    g.run(ME + "Say", Words=say["near"])
    g.ret(Used=True)
    g = g.fork(clear, 900)
    h = hand(g)
    flat = g.op("Less_DoubleDouble", A=g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=p["Normal"]), B=0.5)
    for name, value in (("Spade", p["Held"]), ("DigAt", p["Location"]), ("DigUp", g.op("SelectVector", A=M(g).vec(0.0, 0.0, 1.0), B=p["Normal"], bPickA=flat)),
                        ("DigFrom", where(g, pawn(g))), ("DigStab", -1), ("DigLoc", g.item(g.get("HeldLocation", HAND, h), g.get("Held", HAND, h))),
                        ("DigRot", g.item(g.get("HeldRotation", HAND, h), g.get("Held", HAND, h))), ("DigT", 0.0)):
        g.set(name, value)
    g.ret(Used=True)
    g.fork(busy, 1300).ret(Used=True)
    for i, pin in enumerate(outs):
        g.fork(pin, 1500 + 200 * i).ret(Used=False)

    g, p = pp.function(bp, "TickDig", [("Dt", R)])  # Digging.stab: the spade goes down `stabs` times, and the earth is heard at the turn of each
    m = M(g)
    g.branch(m.ge(g.get("DigT"), 0.0))
    h = hand(g)
    there = m.both(g.op("GreaterEqual_IntInt", A=g.get("Held", HAND, h), B=0), g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, h), B=g.get("Spade")))
    away = g.branch(m.both(there, m.le(g.op("Vector_Distance", V1=where(g, pawn(g)), V2=g.get("DigFrom")), WALK_CM)))
    g.fork(away, 500).run(ME + "Rest")
    g.set("DigT", m.add(g.get("DigT"), p["Dt"]))
    g.set("K", m.div(g.get("DigT"), float(spec["seconds"])))
    going = g.branch(m.ge(g.get("K"), 1.0))
    g.run(ME + "Rest")
    g.run(ME + "Turn")
    g = g.fork(going, 800)
    m = M(g)
    beat = m.mul(g.get("K"), float(spec["stabs"]))
    nth = m.floor(beat)
    u_ = m.sub(beat, m.real(nth))
    wave = g.op("Sin", A=m.mul(math.pi, g.op("FMin", A=1.0, B=m.mul(u_, 1.35))))
    g.set("Down", m.mul(wave, wave))
    g.set("DigOffset", m.vec(m.mul(g.get("Down"), float(spec["aheadCm"])), m.mul(m.y(g.get("DigLoc")), m.mul(g.get("Down"), -float(spec["inward"]))), m.mul(g.get("Down"), -float(spec["liftCm"]))))  # (the arm goes along: digging_hand.py)
    g.run("Actor:K2_SetActorRelativeLocation", g.get("Spade"), NewRelativeLocation=m.vadd(g.get("DigLoc"), g.get("DigOffset")), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", g.get("Spade"), bSweep=False, bTeleport=True, NewRelativeRotation=g.op(
        "ComposeRotators", A=g.get("DigRot"), B=g.op("MakeRotator", Roll=0.0, Pitch=m.mul(g.get("Down"), float(spec["dipDeg"])), Yaw=0.0)))
    g.branch(m.both(m.gt(u_, 0.35), g.op("NotEqual_IntInt", A=g.get("DigStab"), B=nth)))
    g.set("DigStab", nth)
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.item(g.get("DigSounds"), g.op("Percent_IntInt", A=nth, B=m.count("DigSounds"))), Location=g.get("DigAt"))


# every frame -------------------------------------------------------------------------------------------------------------

def frames(bp, spec):
    g, _ = pp.function(bp, "TickToys")  # a bucket hangs in its handle; the spade's hint; furniture off takes the loose toys away
    n, _ = g.count(0, last(g, "Toys"))
    m = M(g)
    toy = g.item(g.get("Toys"), n)
    held = g.pure(ME + "InHand", result="Yes", Thing=toy)
    same = g.branch(g.op("NotEqual_BoolBool", A=held, B=g.item(g.get("ToyIn"), n)))
    put(g, "ToyIn", n, held)
    part = actor_part(g, "Toys", n)
    lying = g.branch(g.item(g.get("ToyIn"), n))
    mesh(g, part, g.item(g.get("ToyUp"), n))
    told = g.branch(m.both(g.item(g.get("ToySpade"), n), m.no(g.get("Hinted"))))
    g.set("Hinted", True)
    g.run(ME + "Say", Words=HINT)
    e = g.fork(lying, 500)
    mesh(e, part, e.item(e.get("ToyDown"), n))
    join(g, same, told, e.exec)
    g.branch(m.both(g.op("NotEqual_BoolBool", A=g.get("Off"), B=g.get("WasOff")), m.no(g.item(g.get("ToyIn"), n))))
    g.run("Actor:SetActorHiddenInGame", toy, bNewHidden=g.get("Off"))
    g.run("Actor:SetActorEnableCollision", g.item(g.get("ToyBoxes"), n), bNewActorEnableCollision=m.no(g.get("Off")))

    g, p = pp.function(bp, "TickWorms", [("Dt", R)])  # Digging.update's worms
    n, _ = g.count(0, last(g, "Worms"))
    m = M(g)
    g.branch(g.item(g.get("WormUsed"), n))
    worm = g.item(g.get("Worms"), n)
    masked = g.branch(m.both(g.op("NotEqual_BoolBool", A=g.get("Off"), B=g.get("WasOff")), m.no(g.item(g.get("WormIn"), n))))
    g.run("Actor:SetActorHiddenInGame", worm, bNewHidden=g.get("Off"))
    g.run("Actor:SetActorEnableCollision", g.item(g.get("WormBoxes"), n), bNewActorEnableCollision=m.no(g.get("Off")))
    join(g, masked)
    held = g.pure(ME + "InHand", result="Yes", Thing=worm)
    same = g.branch(g.op("NotEqual_BoolBool", A=held, B=g.item(g.get("WormIn"), n)))
    put(g, "WormIn", n, held)
    put(g, "WormT", n, 0.0)
    put(g, "WormDown", n, 0.0)
    part = actor_part(g, "Worms", n)
    laid = g.branch(g.item(g.get("WormIn"), n))
    mesh(g, part, g.get("WormHeldMesh"))
    put(g, "WormGrass", n, False)
    g.run(A + "Array_RemoveItem", TargetArray=g.get("Lying"), Item=worm)
    e = g.fork(laid, 500)
    mesh(e, part, e.get("WormMesh"))
    put(e, "WormAt", n, where(e, worm))
    put(e, "WormYaw", n, e.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=e.pure("Actor:K2_GetActorRotation", target=worm)))
    put(e, "WormGrass", n, e.pure(ME + "OnGrass", result="Yes", At=where(e, worm)))
    join(g, e.exec)
    g.run(ME + "SaveDigging")
    join(g, same)
    g.branch(g.item(g.get("WormGrass"), n))
    up = g.branch(m.gt(g.item(g.get("WormDown"), n), 0.0))
    # it goes down nose first (Foundry's Burrow): along the grass to where its nose is, and then down after it
    put(g, "WormDown", n, m.add(g.item(g.get("WormDown"), n), p["Dt"]))
    g.set("K", m.div(g.item(g.get("WormDown"), n), float(spec["burrow"])))
    deep = g.branch(m.lt(g.get("K"), 1.0))
    dip = m.mul(75.0, smooth(m, m.div(m.sub(g.get("K"), 0.3), 0.5)))
    ahead = m.sub(6.0, m.mul(12.0, smooth(m, g.get("K"))))  # cm its middle still has to the hole (*guess*, after the clip)
    turned = g.op("MakeRotator", Roll=dip, Pitch=0.0, Yaw=g.item(g.get("WormYaw"), n))
    level = g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.item(g.get("WormYaw"), n))
    nose = m.vadd(g.item(g.get("WormAt"), n), m.times(g.op("GetRightVector", InRot=level), 6.0))
    g.run("Actor:K2_SetActorLocationAndRotation", worm, NewLocation=m.vsub(nose, m.times(g.op("GetRightVector", InRot=turned), ahead)), NewRotation=turned, bSweep=False, bTeleport=True)
    g.fork(deep, 1300).run(ME + "WormGone", Index=n)
    g = g.fork(up, 1600)
    m = M(g)
    g.run(A + "Array_AddUnique", TargetArray=g.get("Lying"), NewItem=worm)
    free = g.branch(m.gt(g.item(g.get("WormClaim"), n), 0.0))  # a hedgehog is on its way
    put(g, "WormClaim", n, m.sub(g.item(g.get("WormClaim"), n), p["Dt"]))
    g = g.fork(free, 1900)
    m = M(g)
    put(g, "WormT", n, m.add(g.item(g.get("WormT"), n), p["Dt"]))
    g.branch(m.gt(g.item(g.get("WormT"), n), g.item(g.get("WormStay"), n)))
    put(g, "WormDown", n, 0.001)
    g.run(A + "Array_RemoveItem", TargetArray=g.get("Lying"), Item=worm)


def weather(bp, spec, sky_class):
    """Weather: twice a second: the clock, rain (not snow) wets the lawn for `rainMemory`, and the holes close."""
    g, _ = pp.function(bp, "Weather")
    m = M(g)
    g.run(ME + "Clock")
    n, done = g.count(0, last(g, "Holes"))
    g.branch(M(g).gt(g.item(g.get("HoleT"), n), 0.0))
    g.run(ME + "ShowHole", Index=n)
    g = g.fork(done, 500)
    m = M(g)
    g.branch(valid(g, g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    g.branch(m.gt(g.get("Rain", SKY, sky), 0.05))
    g.set("WetUntil", m.add(g.get("Now"), float(spec["rainMemory"])))


def step(bp):
    g, p = pp.function(bp, "Step", [("Dt", R)])
    m = M(g)
    g.branch(valid(g, pawn(g)))
    ready = g.branch(m.no(g.get("Loaded")))
    g.run(ME + "Restore")
    g = g.fork(ready, 300)
    m = M(g)
    g.set("WasOff", g.get("Off"))
    g.set("Off", g.pure("Actor:ActorHasTag", controller(g), Tag="lunden:furniture-off"))
    g.set("Slow", m.sub(g.get("Slow"), p["Dt"]))
    wait = g.branch(m.le(g.get("Slow"), 0.0))
    g.set("Slow", 0.5)
    g.run(ME + "Weather")
    join(g, wait)
    g.run(ME + "TickDig", Dt=p["Dt"])
    g.run(ME + "TickToys")
    g.run(ME + "TickWorms", Dt=p["Dt"])


def install(bp, spec, sky_class, count=count_function):
    """Every function, each after those it calls (tests/digging_test.py has a `count` of its own)."""
    small(bp, spec)
    ground(bp, spec)
    saving(bp)
    holes(bp, spec)
    worms(bp, spec)
    count(bp)
    turn(bp, spec)
    digging(bp, spec)
    frames(bp, spec)
    weather(bp, spec, sky_class)
    restore(bp, spec)
    step(bp)


# assets ------------------------------------------------------------------------------------------------------------------

def sounds():
    """SW_LundenDig<n>: sfx.dig through out(pos, 0.9), three takes (the triangle voice as a sine)."""
    import baked_sound
    from lift_audio import Mix
    text = (PROJECT.parents[1] / "src/audio.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index("  dig(pos) {")
    if hashlib.sha256(text[start:text.index("\n  },", start)].encode()).hexdigest() != TRANSCRIBED:
        raise RuntimeError("src/audio.js sfx.dig changed: transcribe it again in build_digging.py (#3581)")
    takes = {}
    for n in range(3):
        mix = Mix(0.55, 3572 + n)
        rnd = mix.rng.random
        mix.noise(0, 0.16, "bandpass", 520 + rnd() * 160, 0.8, 0.4, 0.01)
        mix.tone(0, 0.09, 120, 70, 0.16)
        for _ in range(9):
            mix.noise(0.22 + rnd() * 0.25, 0.03, "bandpass", 700 + rnd() * 1300, 1.2, 0.05 + 0.08 * rnd(), 0.003)
        takes[f"SW_LundenDig{n}"] = [v * 0.9 for v in mix.out]
    return baked_sound.place(PROJECT, FOLDER, takes, hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest())


# Foundry's Wriggle as a wave through the worm (local Y along it, cm): a slow bend sideways and a small one up.
WRIGGLE = """float along = P.y * 0.7;
float beat = Time * 1.96;
return float3(0.45 * sin(along + beat), 0.0, 0.12 * (1.0 + sin(along * 1.6 - beat * 1.3)));"""


def worm_material(source):
    """`source` (the imported worm's instance) on M_LundenWorm: the glTF vertex-colour master with WRIGGLE as its world position offset."""
    edit = u.MaterialEditingLibrary
    if ASSETS.does_asset_exist(WORM_MASTER) and not ASSETS.delete_asset(WORM_MASTER):
        raise RuntimeError("Could not replace " + WORM_MASTER)
    master = ASSETS.duplicate_asset(MASTER, WORM_MASTER)
    if not master:
        raise RuntimeError("Could not copy " + MASTER)
    local = edit.create_material_expression(master, u.MaterialExpressionLocalPosition, -1000, 900)
    clock = edit.create_material_expression(master, u.MaterialExpressionTime, -1000, 1000)
    bend = edit.create_material_expression(master, u.MaterialExpressionCustom, -700, 900)
    inputs = []
    for name in ("P", "Time"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        inputs.append(pin)
    bend.set_editor_property("inputs", inputs)
    bend.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    bend.set_editor_property("description", "The worm's wriggle (#3581)")
    bend.set_editor_property("code", WRIGGLE)
    world = edit.create_material_expression(master, u.MaterialExpressionTransform, -400, 900)
    world.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    world.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    wired = [edit.connect_material_expressions(a, "", bend, name) for a, name in ((local, "P"), (clock, "Time"))]
    if not (all(wired) and edit.connect_material_expressions(bend, "", world, "")
            and edit.connect_material_property(world, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)):
        raise RuntimeError("Could not wire the worm's wriggle")
    edit.recompile_material(master)
    path = FOLDER + "/MI_LundenWorm"
    if ASSETS.does_asset_exist(path) and not ASSETS.delete_asset(path):
        raise RuntimeError("Could not replace " + path)
    copy = ASSETS.duplicate_asset(source.get_path_name().split(".")[0], path)
    edit.set_material_instance_parent(copy, master)
    edit.update_material_instance(copy)
    for asset in (master, copy):
        if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
            raise RuntimeError("Could not save the worm's material")
    return copy


def imported(spec):
    """The zone's meshes by node id, each with the web's colours in its vertices."""
    zone = spec["zone"]
    if not LEVELS.load_map(f"/Game/Lunden/Generated/{zone}/Level_{zone}"):
        raise RuntimeError(f"Import the {zone} GLB first")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    named = {a.get_name(): a.static_mesh_component.static_mesh for a in actors if isinstance(a, u.StaticMeshActor)}
    wanted = {*spec["nodes"].values(), *(t[k] for t in spec["toys"] for k in ("node", "heldNode"))}
    for node in sorted(wanted):
        slots = named[node].static_materials if node in named else []
        if len(slots) != 1 or slots[0].material_interface.get_base_material().get_path_name().split(".")[0] != MASTER:
            raise RuntimeError(f"{zone}'s {node} is missing or lost its vertex colours")
    return {node: named[node] for node in wanted}


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def thing(spawner, label, tag, asset, at, turned=None, hidden=True):
    actor = spawner.spawn_actor_from_class(u.StaticMeshActor, at, turned or u.Rotator())
    actor.set_actor_label(label)
    actor.tags = [u.Name(tag)]
    part = actor.static_mesh_component
    part.set_mobility(u.ComponentMobility.MOVABLE)
    part.set_static_mesh(asset)
    part.set_collision_profile_name("NoCollision")
    actor.set_actor_hidden_in_game(hidden)
    return actor


def grab_box(spawner, actor, id_, grab, on):
    """What the hand aims at: a visibility-only box tagged carry:<id>, attached in the thing's own frame."""
    at, turned = actor.get_actor_location(), actor.get_actor_rotation()
    box = spawner.spawn_actor_from_class(u.TriggerBox, at + turned.quaternion().rotate_vector(u.Vector(*grab["centre"])), turned)
    box.set_actor_label(f"{actor.get_actor_label()} grab")
    box.tags = [u.Name("carry:" + id_)]
    shape = box.get_component_by_class(u.BoxComponent)
    shape.set_mobility(u.ComponentMobility.MOVABLE)
    shape.set_box_extent(u.Vector(*grab["half"]))
    shape.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    shape.set_editor_property("generate_overlap_events", False)
    shape.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    shape.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
    keep = u.AttachmentRule.KEEP_WORLD
    box.attach_to_actor(actor, u.Name(), keep, keep, keep, False)
    box.set_actor_enable_collision(on)
    return box


def control_class(spec):
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenDigging needs BP_LundenSky (build_lighting.py)")
    from build_pilot_doors import blueprint
    bp, fresh = blueprint(CONTROL, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    pp.variables(bp, VARS)
    for prop in VARS:
        pp.BP.set_blueprint_variable_instance_editable(bp, prop, True)
    install(bp, spec, sky_class)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.set("Sky", g.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    g.run(ME + "Step", Dt=g.pure("GameplayStatics:GetWorldDeltaSeconds"))
    pp.compiled(bp)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + CONTROL)
    return bp.generated_class()


def defaults(spec):
    """The station's numbers and its arrays' first values (tests/digging_test.py uses them too)."""
    n, k, t = len(spec["worm"]["ids"]), spec["maxHoles"], len(spec["toys"])
    zero, up = u.Vector(0.0, 0.0, 0.0), u.Vector(0.0, 0.0, 1.0)
    return {"DigT": -1.0, "DigStab": -1, "Chance": float(spec["chance"]), "Wet": float(spec["wet"]), "ToyIn": [False] * t, "ToySpade": [bool(r["spade"]) for r in spec["toys"]],
            "HoleT": [0.0] * k, "HoleAt": [zero] * k, "HoleUp": [up] * k, "HoleYaw": [0.0] * k, "WormUsed": [False] * n, "WormIn": [False] * n, "WormGrass": [False] * n,
            "WormT": [0.0] * n, "WormStay": [float(spec["stay"])] * n, "WormDown": [0.0] * n, "WormClaim": [0.0] * n, "WormAt": [zero] * n, "WormYaw": [0.0] * n}


def build_level(spec):
    meshes = imported(spec)
    control, dig = control_class(spec), sounds()
    worm, held = (meshes[spec["nodes"][k]] for k in ("worm", "wormHeld"))
    wriggle = worm_material(worm.get_material(0))
    spawner = u.get_editor_subsystem(u.EditorActorSubsystem)
    if ASSETS.does_asset_exist(LEVEL):
        world = LEVELS.load_map(LEVEL)
        ours = (TAG, TOY, WORM, HOLE, *("carry:" + i for i in (*spec["worm"]["ids"], *(t["id"] for t in spec["toys"]))))
        for old in spawner.get_all_level_actors():
            if any(old.actor_has_tag(tag) for tag in ours) and not spawner.destroy_actor(old):
                raise RuntimeError("Could not replace the previous digging actors")
    else:
        world = LEVELS.new_blank_map(False)
    toys = [thing(spawner, t["id"], TOY, meshes[t["node"]], u.Vector(*t["homeCm"]), rotator(t["home"]), False) for t in spec["toys"]]
    deep = u.Vector(*spec["toys"][0]["homeCm"]) - u.Vector(0, 0, DEPTH)
    worms_ = [thing(spawner, i, WORM, worm, deep) for i in spec["worm"]["ids"]]
    for actor in worms_:
        actor.static_mesh_component.set_material(0, wriggle)  # (kept when the mesh is swapped for the hanging one)
    turfs = [thing(spawner, f"Dug turf {n}", HOLE, meshes[spec["nodes"]["turf"]], deep) for n in range(spec["maxHoles"])]
    station = spawner.spawn_actor_from_class(control, u.Vector(*spec["toys"][0]["homeCm"]))
    station.set_actor_label("Digging")
    station.tags = [u.Name(TAG)]
    station.set_editor_properties({
        **defaults(spec), "Toys": toys, "ToyBoxes": [grab_box(spawner, a, t["id"], t["grab"], True) for a, t in zip(toys, spec["toys"])],
        "ToyDown": [meshes[t["node"]] for t in spec["toys"]], "ToyUp": [meshes[t["heldNode"]] for t in spec["toys"]], "DigSounds": dig, "Holes": turfs,
        "Worms": worms_, "WormBoxes": [grab_box(spawner, a, i, spec["worm"]["grab"], False) for a, i in zip(worms_, spec["worm"]["ids"])],
        "WormMesh": worm, "WormHeldMesh": held})
    if not world or not LEVELS.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def packages():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(DISK.iterdir()) if p.suffix in (".uasset", ".umap")} if DISK.is_dir() else {}


def check(spec):
    if not LEVELS.load_map(LEVEL):
        raise RuntimeError("Could not open " + LEVEL)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    for tag, n in ((TAG, 1), (TOY, len(spec["toys"])), (WORM, len(spec["worm"]["ids"])), (HOLE, spec["maxHoles"])):
        found = sum(a.actor_has_tag(tag) for a in actors)
        if found != n:
            raise RuntimeError(f"{LEVEL} has {found} actors tagged {tag}, not {n}")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    spec = json.loads(path.read_text(encoding="utf-8"))["interaction"].get("digging")
    if not spec or spec["version"] != 1:
        raise RuntimeError("measurements.json interaction.digging is missing: export again (export-digging.js, #3581)")
    made = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    made.update(path.with_name(spec["zone"] + ".glb").read_bytes())
    for name in ("build_digging.py", "hedgehogs.py", "player_parts.py", "baked_sound.py"):
        made.update(Path(__file__).with_name(name).read_text(encoding="utf-8").encode())
    signature = made.hexdigest()
    state = json.loads(STAMP.read_text(encoding="utf-8")) if STAMP.is_file() else {}
    current = state.get("signature") == signature and state.get("files") == packages()
    if "--check" in argv:
        if not current:
            raise RuntimeError("The digging's assets are missing or stale: run build_digging.py")
        check(spec)
    elif "--force" in argv or not current:
        build_level(spec)
        STAMP.write_text(json.dumps({"signature": signature, "files": packages()}, indent=2) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_DIGGING_OK {signature[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
