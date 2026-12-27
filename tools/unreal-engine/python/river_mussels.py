"""#2969: the blue mussels a swimmer takes off the bed of Höje å, puts down, puts back and cracks (the web's #1945 and #1950:
src/mussels.js Mussels / Mussel, src/musselfield.js MusselField, bedSpot, strike), part of BP_LundenRiverFishing
(build_river_fishing.py). The numbers come from tools/unreal-engine/mussel-contract.json (mussel-contract.mjs).

The bed is river_habitat.py's foliage instances of `river-habitat-mussel` on SiteWorld (the web's musselSpots, one instance per
spot). MusselFind finds that instanced component once a swimmer needs it and keeps each instance's transform (`SpotXform`).

- MusselState: the local player swims (not on the ground, the eye over the river and at most a little over its water line:
  RiverProject) and dives (the eye SWIM.dive.under under the water line: swim.js isDiving), as main.js's player.swim / diving.
- E while swimming (UseCatch -> MusselUse): a bed mussel within MUSSELS.reach on the look ray (`pick` ball, Mussels.aimed) is
  taken: its instance is hidden (scaled to nothing) until it regrows, a pooled mussel (MUSSELS.loose actors on the fishing
  level, each a carry item of the hand: fishing_hand.py) appears at the spot's place, size and turn and goes into the hand
  (BPC_LundenHand.TryTake); with all of them out the one put down longest ago goes back to the river (Mussels.take). The first
  take says the hint (MUSSELS.crack.hint).
- E with a mussel in the hand while swimming: aimed at its own spot (closed and the spot still empty) it goes back into the bed;
  a closed one held by a diver aimed at the bed within crack.reach is knocked (strike: `gap` s apart, the `hits`th cracks it,
  which loses its spot); otherwise it is put down where the look ray meets the bed (bedSpot). On land the hand puts it down as
  any thing.
- TickMussels: unused pool mussels wait hidden and out of reach; a held one keeps the web's held pose (the cracked one its own
  turn) and plays the knock's strike (Mussel.tick: down, forward and tipped, the blow at `at`, where the shell shows cracked and
  the knock or crack sounds: sfx.musselKnock baked by bake_knock); a taken spot counts down MUSSELS.regrow s and grows back once
  the swimmer is `regrowFar` away or out of the water (MusselField.update), and a loose mussel of that spot can no longer go back.
- Save: the active player's KitchenValues keep river.mussel.<n>.{used, cracked, size}; the hand keeps where each lies.
Deviations: the bed is the same for everybody (seeded) and who took what is not shared, as on the web; the web draws the bed only
for a swimmer (the water is opaque from above, so nothing changes); the knock is heard in 2D at once with the blow.
"""

import json
from pathlib import Path

import unreal as u

import player_parts as pp
from river_fishing_input import ACTOR, HAND, ME, add, eye, forward, game_time, pawn, typed_component, valid, view
from river_fishing_keep import LIBRARY, SAVE

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "mussel-contract.json"
ARRAY = "KismetArrayLibrary:"
MAP = "/Script/Engine.BlueprintMapLibrary:"
TEXT = "KismetStringLibrary:"
TAG = "river-mussel"
MESH = "/Game/Lunden/Generated/river-habitat"  # (river_habitat.py imports the closed and the cracked shell there)
AUDIO = "/Game/Lunden/Generated/RiverFishing/Audio"
HOME_SLACK = 10.0  # cm added to the pick ball when aiming at a mussel's own spot to put it back (*guess*: build_hand.py HOME_RADIUS)
HIDDEN = "0.0001,0.0001,0.0001"  # a taken spot's instance scale: drawn as nothing
FIELDS = ("used", "cracked", "size")
ISM = pp.BP.get_object_reference_type(u.InstancedStaticMeshComponent.static_class())
SMC = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
MESH_REF = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())
XFORM = pp.BP.get_struct_type(u.Transform.static_struct())
METHODS = ("MusselInHand", "MusselState", "MusselFind", "MusselAim", "MusselShow", "BedSpot", "MusselVanish", "MusselTake",
           "MusselUse", "SaveMussel", "RestoreMussel", "TickMussels")
VARIABLES = {
    "Mussels": pp.array(ACTOR), "MusselBoxes": pp.array(ACTOR), "MusselParts": pp.array(SMC),
    "MusselUsed": pp.array(pp.BOOL), "MusselSpot": pp.array(pp.INT), "MusselCracked": pp.array(pp.BOOL), "MusselHits": pp.array(pp.INT),
    "MusselWait": pp.array(pp.REAL), "MusselPutT": pp.array(pp.REAL), "MusselSwing": pp.array(pp.REAL), "MusselTaken": pp.array(pp.REAL),
    "MusselWasHeld": pp.array(pp.BOOL), "MusselBack": pp.array(pp.BOOL),
    "MusselMesh": MESH_REF, "MusselOpenMesh": MESH_REF, "MusselKnockSound": SOUND, "MusselCrackSound": SOUND,
    "MusselBed": ISM, "SpotXform": pp.array(XFORM), "SpotGone": pp.array(pp.BOOL), "SpotLeft": pp.array(pp.REAL),
    "OutSpots": pp.array(pp.INT), "OutCopy": pp.array(pp.INT),
    "MusselReach": pp.REAL, "MusselPick": pp.REAL, "RegrowMin": pp.REAL, "RegrowMax": pp.REAL, "RegrowFar": pp.REAL,
    "CrackHits": pp.INT, "CrackReach": pp.REAL, "CrackGap": pp.REAL, "SwingTime": pp.REAL, "SwingDown": pp.REAL,
    "SwingForward": pp.REAL, "SwingTilt": pp.REAL, "SwingAt": pp.REAL, "MusselThickHalf": pp.REAL, "MusselSink": pp.REAL,
    "DiveUnder": pp.REAL, "SwimEyeCm": pp.REAL, "MusselSettle": pp.REAL, "MusselHint": pp.STRING, "MusselHinted": pp.BOOL,
    "MusselHeldLoc": pp.VEC, "MusselHeldRot": pp.ROT, "MusselCrackRot": pp.ROT,
    "MusselSwim": pp.BOOL, "MusselDive": pp.BOOL, "MusselEye": pp.VEC, "MusselAhead": pp.VEC, "MusselIndex": pp.INT,
    "MusselAimSpot": pp.INT, "MusselBest": pp.REAL, "MusselOldest": pp.REAL, "BedPoint": pp.VEC, "MusselK": pp.REAL,
    "MusselLoaded": pp.BOOL, "MusselProfile": pp.STRING,
    "MusselsTaken": pp.INT, "MusselKnocks": pp.INT, "MusselCracks": pp.INT, "MusselBacks": pp.INT, "MusselRegrown": pp.INT,
    "MusselBlows": pp.INT,
}
EDITABLE = tuple(VARIABLES)  # (the builder sets their defaults on the placed station; the tests read and shorten them)


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


# ---- small graph helpers ----------------------------------------------------------------------------------------------------
def item(g, name, index):
    return g.item(g.get(name), index)


def put(g, name, index, value):
    g.run(ARRAY + "Array_Set", TargetArray=g.get(name), Index=index, Item=value, bSizeToFit=True)


def both(g, *values):
    out = values[0]
    for v in values[1:]:
        out = g.op("BooleanAND", A=out, B=v)
    return out


def either(g, a, b):
    return g.op("BooleanOR", A=a, B=b)


def not_(g, v):
    return g.op("Not_PreBool", A=v)


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def plus(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def minus(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def less(g, a, b):
    return g.op("Less_DoubleDouble", A=a, B=b)


def z_of(g, v):
    return g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=v)


def x_of(g, v):
    return g.pure("KismetMathLibrary:BreakVector", result="X", InVec=v)


def where(g, transform):
    return g.pure("KismetMathLibrary:BreakTransform", result="Location", InTransform=transform)


def turn_of(g, transform):
    return g.pure("KismetMathLibrary:BreakTransform", result="Rotation", InTransform=transform)


def smooth(g, t):
    """three's smoothstep(0, 1, t) as Mussel.tick's `smooth`: t clamped, t t (3 - 2 t)."""
    c = g.op("FClamp", Value=t, Min=0.0, Max=1.0)
    return mul(g, mul(g, c, c), minus(g, 3.0, mul(g, c, 2.0)))


def join(g, *pins):
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_0")
    for pin in pins:
        pp.link(pin, pp.inp(node, "execute"))
    return g


def pick_run(g, condition, call, **args):
    """`call` with each (if, else) argument picked by `condition`: SelectObject gives a plain Object, which a typed pin (a
    static mesh, a sound) does not take, so the two calls are branched instead."""
    plain = {k: v for k, v in args.items() if not isinstance(v, tuple)}
    other = g.branch(condition)
    g.run(call, **plain, **{k: v[0] for k, v in args.items() if isinstance(v, tuple)})
    f = g.fork(other, g.y + 180)
    f.run(call, **plain, **{k: v[1] for k, v in args.items() if isinstance(v, tuple)})
    return join(g, f.exec)


def hand(g):
    return typed_component(g, pawn(g), HAND)


def last(g):
    return g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Mussels")), B=1)


def box_on(g, index, on):
    g.run("Actor:SetActorEnableCollision", item(g, "MusselBoxes", index), bNewActorEnableCollision=on)


def key(g, index, field):
    return g.pure(TEXT + "Concat_StrStr", A=g.pure(TEXT + "Concat_StrStr", A="river.mussel.", B=g.pure(TEXT + "Conv_IntToString", InInt=index)),
                  B="." + field)


def ray_at(g, centre, radius, reach):
    """Mussels.aimed for one ball: the distance along MusselAhead from MusselEye to where the ray enters the ball of `radius`
    round `centre`, or a large number when it misses or the ball lies behind; `reach` is not applied here."""
    c = g.op("Subtract_VectorVector", A=centre, B=g.get("MusselEye"))
    t = g.op("Dot_VectorVector", A=c, B=g.get("MusselAhead"))
    off2 = minus(g, g.op("Dot_VectorVector", A=c, B=c), mul(g, t, t))
    r2 = mul(g, radius, radius)
    inside = both(g, g.op("GreaterEqual_DoubleDouble", A=t, B=0.0), g.op("LessEqual_DoubleDouble", A=off2, B=r2))
    at = minus(g, t, g.op("Sqrt", A=g.op("FMax", A=minus(g, r2, off2), B=0.0)))
    return g.op("SelectFloat", A=at, B=1e9, bPickA=inside)


# ---- functions --------------------------------------------------------------------------------------------------------------
def in_hand(bp):
    """MusselInHand(Index) -> Yes: in the hand or in one of its places (river_fishing_fin.py FinInHand)."""
    g, p = pp.function(bp, "MusselInHand", [("Index", pp.INT)], [("Yes", pp.BOOL)])
    h = hand(g)
    slot = g.pure(ARRAY + "Array_Find", TargetArray=g.get("SlotActors", HAND, h), ItemToFind=item(g, "Mussels", p["Index"]))
    found = g.op("GreaterEqual_IntInt", A=slot, B=0)
    filled = g.op("GreaterEqual_IntInt", A=g.item(g.get("SlotItems", HAND, h), g.op("Max", A=slot, B=0)), B=0)
    g.ret(Yes=both(g, found, filled))


def state(bp):
    """MusselState: MusselEye / MusselAhead (the view), MusselSwim and MusselDive (main.js player.swim / diving)."""
    g, _ = pp.function(bp, "MusselState")
    g.set("MusselEye", eye(g))
    g.set("MusselAhead", forward(g))
    g.set("MusselSwim", False)
    g.set("MusselDive", False)
    who = pawn(g)
    g.branch(valid(g, who))
    movement = g.get("CharacterMovement", "/Script/Engine.Character", target=who)
    g.branch(not_(g, g.pure("NavMovementComponent:IsMovingOnGround", target=movement)))
    river = g.node_of(ME + "RiverProject", Point=g.get("MusselEye"))
    water = pp.out(river, "Water")
    eye_z = z_of(g, g.get("MusselEye"))
    over = g.op("LessEqual_DoubleDouble", A=pp.out(river, "Abs"), B=plus(g, pp.out(river, "Half"), 50.0))
    g.branch(both(g, over, less(g, eye_z, plus(g, water, plus(g, g.get("SwimEyeCm"), 40.0)))))
    g.set("MusselSwim", True)
    g.set("MusselDive", less(g, eye_z, minus(g, water, g.get("DiveUnder"))))


def find(bp):
    """MusselFind: the foliage component drawing the bed's mussels (its mesh is MusselMesh) and each instance's transform."""
    g, _ = pp.function(bp, "MusselFind")
    g.branch(not_(g, valid(g, g.get("MusselBed"))))
    actors = g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass="/Script/Foliage.InstancedFoliageActor")
    actor, _, done = g.loop(actors)
    comps = g.pure("Actor:K2_GetComponentsByClass", target=actor, ComponentClass="/Script/Engine.InstancedStaticMeshComponent")
    comp, _, _ = g.loop(comps)
    ism = g.cast(comp, ["CastToActor"], u.Actor.static_class(), u.InstancedStaticMeshComponent.static_class())
    g.branch(g.op("EqualEqual_ObjectObject", A=g.get("StaticMesh", "/Script/Engine.StaticMeshComponent", target=ism), B=g.get("MusselMesh")))
    g.set("MusselBed", ism)
    f = g.fork(done, 700)
    f.branch(valid(f, f.get("MusselBed")))
    for name in ("SpotXform", "SpotGone", "SpotLeft", "OutSpots"):
        f.run(ARRAY + "Array_Clear", TargetArray=f.get(name))
    count = f.pure("InstancedStaticMeshComponent:GetInstanceCount", target=f.get("MusselBed"))
    i, _ = f.count(0, f.op("Subtract_IntInt", A=count, B=1))
    one = f.node_of("InstancedStaticMeshComponent:GetInstanceTransform", target=f.get("MusselBed"), InstanceIndex=i, bWorldSpace=True)
    f.run(ARRAY + "Array_Add", TargetArray=f.get("SpotXform"), NewItem=pp.out(one, "OutInstanceTransform"))
    f.run(ARRAY + "Array_Add", TargetArray=f.get("SpotGone"), NewItem=False)
    f.run(ARRAY + "Array_Add", TargetArray=f.get("SpotLeft"), NewItem=0.0)


def aim(bp):
    """MusselAim -> Spot: the bed's mussel nearest along the look ray within MusselReach (Mussels.aimed), or -1."""
    g, _ = pp.function(bp, "MusselAim", [], [("Spot", pp.INT)])
    g.set("MusselAimSpot", -1)
    g.set("MusselBest", g.get("MusselReach"))
    x, i, done = g.loop(g.get("SpotXform"))
    g.branch(not_(g, item(g, "SpotGone", i)))
    at = ray_at(g, where(g, x), g.get("MusselPick"), g.get("MusselReach"))
    g.branch(less(g, at, g.get("MusselBest")))
    g.set("MusselBest", at)
    g.set("MusselAimSpot", i)
    g.fork(done, 600).ret(Spot=g.get("MusselAimSpot"))


def show(bp):
    """MusselShow(Spot, Show): the spot's instance drawn as it lies (Show) or as nothing (taken); SpotGone follows."""
    g, p = pp.function(bp, "MusselShow", [("Spot", pp.INT), ("Show", pp.BOOL)])
    put(g, "SpotGone", p["Spot"], not_(g, p["Show"]))
    g.branch(valid(g, g.get("MusselBed")))
    x = item(g, "SpotXform", p["Spot"])
    hidden = g.op("MakeTransform", Location=where(g, x), Rotation=turn_of(g, x), Scale=HIDDEN)
    g.run("InstancedStaticMeshComponent:UpdateInstanceTransform", target=g.get("MusselBed"), InstanceIndex=p["Spot"],
          NewInstanceTransform=g.op("SelectTransform", A=x, B=hidden, bPickA=p["Show"]), bWorldSpace=True,
          bMarkRenderStateDirty=True, bTeleport=True)


def bed_spot(bp):
    """BedSpot(Reach) -> Found, Point, Distance (musselfield.js bedSpot): where the look ray meets the bed within Reach, else the
    bed under the ray at min(0.6 Reach, 1 m); not further than Reach from the eye."""
    g, p = pp.function(bp, "BedSpot", [("Reach", pp.REAL)], [("Found", pp.BOOL), ("Point", pp.VEC), ("Distance", pp.REAL)])
    if not g.g.add_local_variable("Ignore", pp.array(ACTOR), ""):
        raise RuntimeError("Could not add the bed trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run(ARRAY + "Array_Add", TargetArray=ignored, NewItem=pawn(g))
    g.run(ARRAY + "Array_Append", TargetArray=ignored, SourceArray=g.get("Mussels"))
    g.run(ARRAY + "Array_Append", TargetArray=ignored, SourceArray=g.get("MusselBoxes"))
    e, a = g.get("MusselEye"), g.get("MusselAhead")
    end = add(g, e, g.op("Multiply_VectorFloat", A=a, B=p["Reach"]))
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=e, End=end, TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                      ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    missed = g.branch(pp.out(trace, "ReturnValue"))
    g.set("BedPoint", g.pure("GameplayStatics:BreakHitResult", result="ImpactPoint", Hit=pp.out(trace, "OutHit")))
    m = g.fork(missed, 400)
    h = m.op("FMin", A=mul(m, p["Reach"], 0.6), B=100.0)
    under = add(m, m.get("MusselEye"), m.op("Multiply_VectorFloat", A=m.get("MusselAhead"), B=h))
    down = m.node_of("KismetSystemLibrary:LineTraceSingle", Start=under, End=add(m, under, "0,0,-400"), TraceChannel="TraceTypeQuery1",
                     bTraceComplex=False, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    m.fork(m.branch(pp.out(down, "ReturnValue")), 800).ret(Found=False, Point="0,0,0", Distance=1e9)
    m.set("BedPoint", m.pure("GameplayStatics:BreakHitResult", result="ImpactPoint", Hit=pp.out(down, "OutHit")))
    j = join(g, m.exec)
    distance = j.op("Vector_Distance", V1=j.get("BedPoint"), V2=j.get("MusselEye"))
    j.ret(Found=j.op("LessEqual_DoubleDouble", A=distance, B=p["Reach"]), Point=j.get("BedPoint"), Distance=distance)


def vanish(bp):
    """MusselVanish(Index): back to the river (Mussel.vanish): no target, hidden, free for the next take."""
    g, p = pp.function(bp, "MusselVanish", [("Index", pp.INT)])
    i = p["Index"]
    for name, value in (("MusselUsed", False), ("MusselSpot", -1), ("MusselSwing", -1.0), ("MusselBack", False), ("MusselWasHeld", False)):
        put(g, name, i, value)
    g.run("Actor:SetActorHiddenInGame", item(g, "Mussels", i), bNewHidden=True)
    box_on(g, i, False)


def take(bp):
    """MusselTake(Spot) -> Taken (Mussels.take): a pooled mussel at the spot, into the hand; the spot's instance hidden."""
    g, p = pp.function(bp, "MusselTake", [("Spot", pp.INT)], [("Taken", pp.BOOL)])
    spot = p["Spot"]
    g.set("MusselIndex", g.pure(ARRAY + "Array_Find", TargetArray=g.get("MusselUsed"), ItemToFind=False))
    free = g.branch(g.op("Less_IntInt", A=g.get("MusselIndex"), B=0))
    # every one is out: the one put down longest ago (neither in the hand nor in a place) goes back to the river
    g.set("MusselOldest", 1e12)
    n, done = g.count(0, last(g))
    g.branch(g.op("Not_PreBool", A=g.pure(ME + "MusselInHand", result="Yes", Index=n)))
    g.branch(less(g, item(g, "MusselPutT", n), g.get("MusselOldest")))
    g.set("MusselOldest", item(g, "MusselPutT", n))
    g.set("MusselIndex", n)
    g = g.fork(done, 500)
    none = g.branch(g.op("GreaterEqual_IntInt", A=g.get("MusselIndex"), B=0))
    g.run(ME + "MusselVanish", Index=g.get("MusselIndex"))
    join(g, free, none)
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("MusselIndex"), B=0)), 800).ret(Taken=False)
    i = g.get("MusselIndex")
    g.run(ME + "MusselShow", Spot=spot, Show=False)
    put(g, "SpotLeft", spot, g.op("RandomFloatInRange", Min=g.get("RegrowMin"), Max=g.get("RegrowMax")))
    g.run(ARRAY + "Array_AddUnique", TargetArray=g.get("OutSpots"), NewItem=spot)
    for name, value in (("MusselUsed", True), ("MusselSpot", spot), ("MusselCracked", False), ("MusselHits", 0), ("MusselWait", 0.0),
                        ("MusselSwing", -1.0), ("MusselBack", False), ("MusselWasHeld", False)):
        put(g, name, i, value)
    put(g, "MusselTaken", i, game_time(g))
    actor = item(g, "Mussels", i)
    g.run("StaticMeshComponent:SetStaticMesh", target=item(g, "MusselParts", i), NewMesh=g.get("MusselMesh"))
    g.run("Actor:K2_SetActorTransform", actor, NewTransform=item(g, "SpotXform", spot), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=False)
    box_on(g, i, True)
    h = hand(g)
    g.set("HitActor", item(g, "MusselBoxes", i), HAND, h)
    g.node_of(HAND + ":TryTake", target=h)
    g.set("LastUse", game_time(g), HAND, h)
    held = both(g, g.op("GreaterEqual_IntInt", A=g.get("Held", HAND, h), B=0),
                g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, h), B=actor))
    refused = g.branch(held)
    hinted = g.branch(not_(g, g.get("MusselHinted")))
    g.set("MusselHinted", True)
    g.run(HAND + ":Say", target=h, Text=g.get("MusselHint"))  # (the hand's badge line, as the web's say())
    join(g, hinted)
    g.set("MusselsTaken", g.op("Add_IntInt", A=g.get("MusselsTaken"), B=1))
    g.run(ME + "SaveMussel")
    g.ret(Taken=True)
    r = g.fork(refused, 1100)  # (the hand was busy after all: the mussel is back in the bed)
    r.run(ME + "MusselShow", Spot=spot, Show=True)
    r.run(ARRAY + "Array_RemoveItem", TargetArray=r.get("OutSpots"), Item=spot)
    r.run(ME + "MusselVanish", Index=r.get("MusselIndex"))
    r.ret(Taken=False)


def use(bp):
    """MusselUse(Hit, Held, HasHeld) -> Handled, Used, Place, PlaceLocation, PlaceRotation: E while swimming (UseCatch first)."""
    g, p = pp.function(bp, "MusselUse", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)],
                       [("Handled", pp.BOOL), ("Used", pp.BOOL), ("Place", pp.BOOL), ("PlaceLocation", pp.VEC), ("PlaceRotation", pp.ROT)])
    rows = iter(range(300, 9000, 220))

    def nope(pin):
        g.fork(pin, next(rows)).ret(Handled=False, Used=False, Place=False)

    def used(pin):
        g.fork(pin, next(rows)).ret(Handled=True, Used=True, Place=False)

    g.run(ME + "MusselState")
    g.set("MusselIndex", g.op("SelectInt", A=g.pure(ARRAY + "Array_Find", TargetArray=g.get("Mussels"), ItemToFind=p["Held"]), B=-1,
                              bPickA=p["HasHeld"]))
    nope(g.branch(g.get("MusselSwim")))  # (on land the hand puts a mussel down as any thing)
    g.run(ME + "MusselFind")
    spot = pp.out(g.node_of(ME + "MusselAim"), "Spot")
    g.set("MusselAimSpot", spot)
    bed = g.branch(g.op("GreaterEqual_IntInt", A=g.get("MusselAimSpot"), B=0))
    # a bed mussel aimed at: into the hand (a pocketable thing held goes to its place, as TryTake does)
    g.run(ME + "MusselTake", Spot=g.get("MusselAimSpot"))
    g.ret(Handled=True, Used=True, Place=False)
    g = g.fork(bed, 600)
    nope(g.branch(g.op("GreaterEqual_IntInt", A=g.get("MusselIndex"), B=0)))
    i = g.get("MusselIndex")
    # a press within `settle` s of the take is not a use of it (as a kept catch's)
    used(g.branch(g.op("GreaterEqual_DoubleDouble", A=minus(g, game_time(g), item(g, "MusselTaken", i)), B=g.get("MusselSettle"))))
    # 1. closed, aimed at its own empty spot: back into the bed (Mussel.goHome -> Mussels.returned)
    own = g.op("Max", A=item(g, "MusselSpot", i), B=0)
    x = item(g, "SpotXform", own)
    at = ray_at(g, where(g, x), plus(g, g.get("MusselPick"), HOME_SLACK), g.get("MusselReach"))
    other = g.branch(both(g, not_(g, item(g, "MusselCracked", i)), g.op("GreaterEqual_IntInt", A=item(g, "MusselSpot", i), B=0),
                          item(g, "SpotGone", own), less(g, at, g.get("MusselReach"))))
    put(g, "MusselBack", i, True)
    g.ret(Handled=True, Used=False, Place=True, PlaceLocation=where(g, x), PlaceRotation=turn_of(g, x))
    g = g.fork(other, 900)
    bed = g.node_of(ME + "BedSpot", Reach=g.get("MusselReach"))
    found, point, distance = pp.out(bed, "Found"), pp.out(bed, "Point"), pp.out(bed, "Distance")
    # 2. closed, held by a diver aimed at the bed within crack.reach: a knock (strike); the hits-th cracks the shell
    knock = both(g, not_(g, item(g, "MusselCracked", i)), g.get("MusselDive"), found,
                 g.op("LessEqual_DoubleDouble", A=distance, B=g.get("CrackReach")))
    lay = g.branch(knock)
    used(g.branch(g.op("LessEqual_DoubleDouble", A=item(g, "MusselWait", i), B=0.0)))  # (too soon after the last knock: none lands)
    put(g, "MusselHits", i, g.op("Add_IntInt", A=item(g, "MusselHits", i), B=1))
    put(g, "MusselWait", i, g.get("CrackGap"))
    put(g, "MusselSwing", i, 0.0)
    g.set("MusselKnocks", g.op("Add_IntInt", A=g.get("MusselKnocks"), B=1))
    closed = g.branch(g.op("GreaterEqual_IntInt", A=item(g, "MusselHits", i), B=g.get("CrackHits")))
    put(g, "MusselCracked", i, True)
    put(g, "MusselSpot", i, -1)  # (Mussel.crack: no spot to go back to)
    g.set("MusselCracks", g.op("Add_IntInt", A=g.get("MusselCracks"), B=1))
    g.run(ME + "SaveMussel")
    join(g, closed)
    g.ret(Handled=True, Used=True, Place=False)
    # 3. put down where the look ray meets the bed (main.js outdoorSpot's answer for a swimmer: Mussels.bedSpot)
    g = g.fork(lay, 1500)
    nope(g.branch(found))
    size = x_of(g, g.pure("Actor:GetActorScale3D", target=item(g, "Mussels", i)))
    lift = minus(g, mul(g, mul(g, size, 100.0), g.get("MusselThickHalf")), g.get("MusselSink"))
    yaw = g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=view(g))
    g.ret(Handled=True, Used=False, Place=True, PlaceLocation=add(g, point, g.op("MakeVector", X=0, Y=0, Z=lift)),
          PlaceRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=plus(g, yaw, 90.0)))


def save_mussel(bp):
    g, _ = pp.function(bp, "SaveMussel")
    g.branch(g.get("MusselLoaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(TEXT + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("MusselProfile")))
    row = g.get("KitchenValues", SAVE, saved)
    n, done = g.count(0, last(g))
    g.run(MAP + "Map_Add", TargetMap=row, Key=key(g, n, "used"), Value=g.op("SelectFloat", A=1, B=0, bPickA=item(g, "MusselUsed", n)))
    g.run(MAP + "Map_Add", TargetMap=row, Key=key(g, n, "cracked"), Value=g.op("SelectFloat", A=1, B=0, bPickA=item(g, "MusselCracked", n)))
    g.run(MAP + "Map_Add", TargetMap=row, Key=key(g, n, "size"),
          Value=x_of(g, g.pure("Actor:GetActorScale3D", target=item(g, "Mussels", n))))
    g = g.fork(done, 700)
    g.run(LIBRARY + ":WriteSave", Save=saved)


def restore_mussel(bp):
    """After the hand has restored where things lie (HomeReady): which mussels are out, shown and in reach, cracked or not."""
    g, _ = pp.function(bp, "RestoreMussel")
    h = hand(g)
    g.branch(g.get("HomeReady", HAND, h))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("MusselProfile", g.get("PlayerId", SAVE, saved))
    row = g.get("KitchenValues", SAVE, saved)
    n, done = g.count(0, last(g))
    used_ = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, n, "used"))
    cracked_ = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, n, "cracked"))
    size_ = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, n, "size"))
    used = g.op("Greater_DoubleDouble", A=pp.out(used_, "Value"), B=.5)
    cracked = g.op("Greater_DoubleDouble", A=pp.out(cracked_, "Value"), B=.5)
    put(g, "MusselUsed", n, used)
    put(g, "MusselCracked", n, cracked)
    put(g, "MusselSpot", n, -1)
    put(g, "MusselTaken", n, -10.0)
    put(g, "MusselWasHeld", n, g.pure(ME + "MusselInHand", result="Yes", Index=n))
    g.branch(used)
    s = g.op("SelectFloat", A=pp.out(size_, "Value"), B=0.12, bPickA=pp.out(size_, "ReturnValue"))
    g.run("Actor:SetActorScale3D", item(g, "Mussels", n), NewScale3D=g.op("MakeVector", X=s, Y=s, Z=s))
    pick_run(g, cracked, "StaticMeshComponent:SetStaticMesh", target=item(g, "MusselParts", n),
             NewMesh=(g.get("MusselOpenMesh"), g.get("MusselMesh")))
    g.branch(g.op("Not_PreBool", A=g.pure(ME + "MusselInHand", result="Yes", Index=n)))
    g.run("Actor:SetActorHiddenInGame", item(g, "Mussels", n), bNewHidden=False)
    box_on(g, n, True)
    finish = g.fork(done, 900)
    finish.set("MusselLoaded", True)


def tick_mussels(bp):
    g, p = pp.function(bp, "TickMussels", [("Delta", pp.REAL)])
    loading = g.fork(g.branch(g.get("MusselLoaded")), 250)
    loading.run(ME + "RestoreMussel")
    g.run(ME + "MusselState")
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    regrow = g.fork(pp.out(seq, "then_1"), 4200)
    dt = p["Delta"]
    n, _ = g.count(0, last(g))
    unused = g.fork(g.branch(item(g, "MusselUsed", n)), g.y + 300)
    unused.run("Actor:SetActorHiddenInGame", item(unused, "Mussels", n), bNewHidden=True)
    box_on(unused, n, False)
    held = g.pure(ME + "MusselInHand", result="Yes", Index=n)
    was = item(g, "MusselWasHeld", n)
    taken = g.branch(both(g, held, not_(g, was)))
    put(g, "MusselTaken", n, game_time(g))
    join(g, taken)
    laid = g.branch(both(g, not_(g, held), was))
    put(g, "MusselPutT", n, game_time(g))
    home = g.branch(item(g, "MusselBack", n))
    # put back on its spot (the hand released it there): one of the bed's mussels again, unless one grew there meanwhile
    spot = item(g, "MusselSpot", n)
    s0 = g.op("Max", A=spot, B=0)
    grown = g.branch(both(g, g.op("GreaterEqual_IntInt", A=spot, B=0), item(g, "SpotGone", s0)))
    g.run(ME + "MusselShow", Spot=s0, Show=True)
    g.run(ARRAY + "Array_RemoveItem", TargetArray=g.get("OutSpots"), Item=s0)
    g.set("MusselBacks", g.op("Add_IntInt", A=g.get("MusselBacks"), B=1))
    join(g, grown)
    g.run(ME + "MusselVanish", Index=n)
    g.run(ME + "SaveMussel")
    join(g, laid, home)
    put(g, "MusselWasHeld", n, held)
    put(g, "MusselWait", n, g.op("FMax", A=minus(g, item(g, "MusselWait", n), dt), B=0.0))
    # in the hand (not in a place): the web's held pose, the cracked shell's own turn, and the knock's strike (Mussel.tick)
    h = hand(g)
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=g.get("Held", HAND, h), B=0),
                  g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, h), B=item(g, "Mussels", n))))
    actor = item(g, "Mussels", n)
    cracked = item(g, "MusselCracked", n)
    rot = g.op("SelectRotator", A=g.get("MusselCrackRot"), B=g.get("MusselHeldRot"), bPickA=cracked)
    still = g.branch(g.op("GreaterEqual_DoubleDouble", A=item(g, "MusselSwing", n), B=0.0))
    s = item(g, "MusselSwing", n)
    before = g.op("Divide_DoubleDouble", A=s, B=g.get("SwingTime"))
    g.set("MusselK", g.op("Divide_DoubleDouble", A=plus(g, s, dt), B=g.get("SwingTime")))
    k = g.get("MusselK")
    blow = g.branch(both(g, less(g, before, g.get("SwingAt")), g.op("GreaterEqual_DoubleDouble", A=k, B=g.get("SwingAt"))))
    pick_run(g, cracked, "GameplayStatics:PlaySound2D", Sound=(g.get("MusselCrackSound"), g.get("MusselKnockSound")))
    g.set("MusselBlows", g.op("Add_IntInt", A=g.get("MusselBlows"), B=1))
    join(g, blow)
    put(g, "MusselSwing", n, g.op("SelectFloat", A=-1.0, B=plus(g, s, dt), bPickA=g.op("GreaterEqual_DoubleDouble", A=k, B=1.0)))
    at = g.get("SwingAt")
    kc = g.op("FMin", A=k, B=1.0)
    rising = smooth(g, g.op("Divide_DoubleDouble", A=kc, B=at))
    falling = minus(g, 1.0, smooth(g, g.op("Divide_DoubleDouble", A=minus(g, kc, at), B=minus(g, 1.0, at))))
    a = g.op("SelectFloat", A=rising, B=falling, bPickA=less(g, kc, at))
    a = g.op("SelectFloat", A=0.0, B=a, bPickA=g.op("GreaterEqual_DoubleDouble", A=k, B=1.0))
    offset = g.op("MakeVector", X=mul(g, g.get("SwingForward"), a), Y=0, Z=mul(g, -1.0, mul(g, g.get("SwingDown"), a)))
    g.run("Actor:K2_SetActorRelativeLocation", actor, NewRelativeLocation=add(g, g.get("MusselHeldLoc"), offset), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", actor, bSweep=False, bTeleport=True,
          NewRelativeRotation=g.op("ComposeRotators", A=rot, B=g.op("MakeRotator", Roll=0, Pitch=mul(g, -1.0, mul(g, g.get("SwingTilt"), a)), Yaw=0)))
    # (the shell shows cracked from the blow on)
    pick_run(g, both(g, cracked, g.op("GreaterEqual_DoubleDouble", A=k, B=at)), "StaticMeshComponent:SetStaticMesh",
             target=item(g, "MusselParts", n), NewMesh=(g.get("MusselOpenMesh"), g.get("MusselMesh")))
    r = g.fork(still, g.y + 450)
    r.run("Actor:K2_SetActorRelativeLocation", actor, NewRelativeLocation=r.get("MusselHeldLoc"), bSweep=False, bTeleport=True)
    r.run("Actor:K2_SetActorRelativeRotation", actor, NewRelativeRotation=rot, bSweep=False, bTeleport=True)
    pick_run(r, cracked, "StaticMeshComponent:SetStaticMesh", target=item(r, "MusselParts", n),
             NewMesh=(r.get("MusselOpenMesh"), r.get("MusselMesh")))
    # the taken spots grow back after their time, once the swimmer is regrowFar away or out of the water (MusselField.update)
    g = regrow
    g.branch(valid(g, g.get("MusselBed")))
    g.set("OutCopy", g.get("OutSpots"))
    s, _, _ = g.loop(g.get("OutCopy"))
    left = minus(g, item(g, "SpotLeft", s), dt)
    put(g, "SpotLeft", s, left)
    g.branch(g.op("LessEqual_DoubleDouble", A=item(g, "SpotLeft", s), B=0.0))
    far = g.op("Greater_DoubleDouble", A=g.op("Vector_Distance2D", V1=where(g, item(g, "SpotXform", s)), V2=g.get("MusselEye")),
               B=g.get("RegrowFar"))
    g.branch(either(g, not_(g, g.get("MusselSwim")), far))
    g.run(ME + "MusselShow", Spot=s, Show=True)
    g.run(ARRAY + "Array_RemoveItem", TargetArray=g.get("OutSpots"), Item=s)
    g.set("MusselRegrown", g.op("Add_IntInt", A=g.get("MusselRegrown"), B=1))
    m, _ = g.count(0, last(g))
    g.branch(g.op("EqualEqual_IntInt", A=item(g, "MusselSpot", m), B=s))
    put(g, "MusselSpot", m, -1)  # (its place is taken: it can only be put down, not back)


def build(bp):
    """After Say, RiverProject and the fins; before the kept catches' UseCatch (MusselUse)."""
    in_hand(bp)
    state(bp)
    find(bp)
    aim(bp)
    show(bp)
    bed_spot(bp)
    vanish(bp)
    save_mussel(bp)
    take(bp)
    use(bp)
    restore_mussel(bp)
    tick_mussels(bp)


# ---- assets -----------------------------------------------------------------------------------------------------------------
def meshes():
    """The closed and the cracked shell river_habitat.py imported (river-habitat-mussel, river-habitat-mussel-open)."""
    found = {}
    for path in u.EditorAssetLibrary.list_assets(MESH, recursive=True):
        asset = u.EditorAssetLibrary.load_asset(path)
        if isinstance(asset, u.StaticMesh):
            name = asset.get_name().lower().replace("_", "-")
            if name.endswith("river-habitat-mussel-open"):
                found["open"] = asset
            elif name.endswith("river-habitat-mussel"):
                found["closed"] = asset
    if set(found) != {"closed", "open"}:
        raise RuntimeError(f"Import the river habitat (with the cracked shell, #2969) first: found {sorted(found)} in {MESH}")
    return found["closed"], found["open"]


def bake_knock(crack):
    """sfx.musselKnock(pos, crack): a dull thud, and with `crack` a hard snap and four splintering ticks (the triangle voice as a
    sine; the web's random tick times and pitches as fixed seeded draws); out(pos, 1)."""
    import random
    from lift_audio import Mix
    m, rng = Mix(0.2, 2969 + int(crack)), random.Random(1950)
    m.noise(0, 0.07, "lowpass", 520, gain=0.55, attack=0.002)
    m.tone(0, 0.09, 190, 95, 0.3)
    if crack:
        m.noise(0, 0.035, "bandpass", 1500, 1.4, gain=0.9, attack=0.001)
        m.tone(0, 0.05, 880, 330, 0.3)
        for i in range(4):
            m.noise(0.04 + i * 0.028 + rng.random() * 0.012, 0.014, "bandpass", 900 + rng.random() * 900, 2, gain=0.5, attack=0.001)
    return m.out


def sounds(project):
    """SW_LundenMusselKnock / SW_LundenMusselCrack (Effects class, 2D), baked when this file changes."""
    import hashlib
    from lift_audio import write
    from tap_audio import EFFECTS as EFFECTS_CLASS
    assets = u.EditorAssetLibrary
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    spec = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    out = []
    for name, crack in (("SW_LundenMusselKnock", False), ("SW_LundenMusselCrack", True)):
        path = AUDIO + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, "Lunden.MusselAudioSpec") != spec:
            staging = project / "Saved" / "LundenMusselAudio"
            staging.mkdir(parents=True, exist_ok=True)
            wav = staging / (name + ".wav")
            write(wav, bake_knock(crack))
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": AUDIO, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
                task.set_editor_property(k, v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("sound_class_object", effects)
            assets.set_metadata_tag(sound, "Lunden.MusselAudioSpec", spec)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        out.append(sound)
    return out


def place(spawner, home, depth):
    """MUSSELS.loose mussel actors, hidden and out of reach until one is taken, each with a grab box (a visibility-only TriggerBox
    tagged carry:<id>, MUSSELS.pick round the shell, attached so it moves with it). Returns (mussels, boxes, parts)."""
    c = contract()["carry"]
    closed, _ = meshes()
    home = home - u.Vector(0, 0, depth)
    s = float(c["size"])
    actors, boxes, parts = [], [], []
    for n, id_ in enumerate(c["ids"]):
        shell = spawner.spawn_actor_from_class(u.StaticMeshActor, home, u.Rotator())
        shell.set_actor_label(f"River mussel {n}")
        shell.tags = [u.Name(TAG), u.Name(f"{TAG}:{n}")]
        comp = shell.static_mesh_component
        comp.set_static_mesh(closed)
        comp.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        comp.set_collision_profile_name("NoCollision")
        shell.set_actor_scale3d(u.Vector(s, s, s))
        shell.set_actor_hidden_in_game(True)
        box = spawner.spawn_actor_from_class(u.TriggerBox, home + u.Vector(*c["grab"]["centre"]))
        box.set_actor_label(f"River mussel {n} grab")
        box.tags = [u.Name("carry:" + id_)]
        shape = box.get_component_by_class(u.BoxComponent)
        shape.set_mobility(u.ComponentMobility.MOVABLE)
        shape.set_box_extent(u.Vector(*c["grab"]["half"]))
        shape.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
        shape.set_editor_property("generate_overlap_events", False)
        shape.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
        shape.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
        box.attach_to_actor(shell, u.Name(), u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        box.set_actor_enable_collision(False)
        actors.append(shell)
        boxes.append(box)
        parts.append(comp)
    return actors, boxes, parts


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def properties(project, actors, boxes, parts):
    c = contract()
    closed, opened = meshes()
    knock, crack = sounds(project)
    n = len(actors)
    w = c["crack"]["swing"]
    return {"Mussels": actors, "MusselBoxes": boxes, "MusselParts": parts, "MusselUsed": [False] * n, "MusselSpot": [-1] * n,
            "MusselCracked": [False] * n, "MusselHits": [0] * n, "MusselWait": [0.0] * n, "MusselPutT": [0.0] * n,
            "MusselSwing": [-1.0] * n, "MusselTaken": [-10.0] * n, "MusselWasHeld": [False] * n, "MusselBack": [False] * n,
            "MusselMesh": closed, "MusselOpenMesh": opened, "MusselKnockSound": knock, "MusselCrackSound": crack,
            "MusselReach": float(c["reachCm"]), "MusselPick": float(c["pickCm"]), "RegrowMin": float(c["regrow"][0]),
            "RegrowMax": float(c["regrow"][1]), "RegrowFar": float(c["regrowFarCm"]), "CrackHits": int(c["crack"]["hits"]),
            "CrackReach": float(c["crack"]["reachCm"]), "CrackGap": float(c["crack"]["gap"]), "SwingTime": float(w["time"]),
            "SwingDown": float(w["downCm"]), "SwingForward": float(w["forwardCm"]), "SwingTilt": float(w["tiltDeg"]),
            "SwingAt": float(w["at"]), "MusselThickHalf": float(c["thickHalf"]), "MusselSink": float(c["sinkCm"]),
            "DiveUnder": float(c["dive"]["underCm"]), "SwimEyeCm": float(c["dive"]["eyeCm"]), "MusselSettle": float(c["settle"]),
            "MusselHint": c["crack"]["hint"], "MusselHeldLoc": u.Vector(*c["carry"]["held"]["location"]),
            "MusselHeldRot": rotator(c["carry"]["held"]["axes"]), "MusselCrackRot": rotator(c["carry"]["crackedHeld"]["axes"])}
