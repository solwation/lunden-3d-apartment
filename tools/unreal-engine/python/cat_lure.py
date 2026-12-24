"""#2344 (src/cat.js findFish / updateFish, #1766): a raw caught fish, lying loose or held out in the hand, lures the indoor
cat as the fish finger does (build_indoor_cats.py FishStep). BP_LundenRiverFishing (generated; build_hand_classes.py builds it
first) says which catches are food and takes an eaten one (river_fishing_keep.py CatFood / CatEaten). One held out counts
within HELD_UP_CM of the cat's feet up or down, is followed as the hand moves and shrinks in the hand as it is eaten; a wall
or a piece of furniture in the way stops the cat. The catch carries the outdoor cats' claim tag while the cat goes for it."""

import player_parts as pp
import river_fishing_input as fishing_input

FO = pp.class_path(fishing_input.CONTROL)
TAG = "outdoor-cat-food"  # build_outdoor_cats.py FOOD_TAG
HELD_UP_CM, LAID_CM = 200.0, 10.0  # src/cat.js findFish: 2 m for a held fish; lying: the catch's own rest lift (*guess*)
LIFT = 12.0  # cm: the traces' height over the cat's feet (as the fish finger's)
AHEAD = 8.0  # cm: src/cat.js updateFish gives up this close to a wall or a piece of furniture
FUNCTIONS = ("CatchFish", "FishTarget", "CatchScan", "CatchFollow", "CatchRelease")


def variables(actor, vec):
    return {"Fishing": actor, "FishCatch": pp.INT, "CatchHeld": pp.BOOL, "CatchSpot": vec, "CatchScale": vec,
            "CatchBest": pp.REAL, "CatchesEaten": pp.INT}


def fishing_class():
    cls = pp.u.load_class(None, FO)
    if not cls:
        raise RuntimeError("Build the river fishing (build_river_fishing.py) before the indoor cat: it eats its catches (#2344)")
    return cls


def fishing(g, me):
    """CatchFish finds BP_LundenRiverFishing; the chain goes on only with it there, returned cast."""
    g.run(me + "CatchFish")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Fishing")))
    return g.cast(g.get("Fishing"), ["CastToActor"], pp.u.Actor.static_class(), fishing_class())


def body_of(g, actor):
    body = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent")
    return body, g.get("ComponentTags", "/Script/Engine.ActorComponent", body)


def clear(g, start, end):
    """Nothing but the player between two points (or only something right at the end)."""
    ignored = g.named("Utilities|Array|MakeArray")
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery1",
                  bTraceComplex=False, ActorsToIgnore=pp.out(ignored, "Array"), bIgnoreSelf=True)
    pp.link(g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), pp.inp(ignored, "[0]"))
    return trace


def lifted(g, at, here):
    """`at`'s ground point at the trace's height over the cat's feet."""
    x, y, _ = g_split(g, at)
    _, _, z = g_split(g, here)
    return g.op("MakeVector", X=x, Y=y, Z=g.op("Add_DoubleDouble", A=z, B=LIFT))


def g_split(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return [pp.out(node, k) for k in "XYZ"]


def functions(bp, me, figure_location, figure_actor):
    op = lambda g, name, **args: g.op(name, **args)  # noqa: E731
    g, _ = pp.function(bp, "CatchFish")
    g.branch(op(g, "Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Fishing"))))
    g.set("Fishing", g.pure("GameplayStatics:GetActorOfClass", ActorClass=fishing_class().get_path_name()))

    # FishTarget -> Lying, Middle: what the cat is after is still food, and where it is now
    g, _ = pp.function(bp, "FishTarget", outputs=[("Lying", pp.BOOL), ("Middle", pp.VEC)])
    finger = g.branch(op(g, "GreaterEqual_IntInt", A=g.get("FishCatch"), B=0))
    fish = fishing(g, me)
    food = g.node_of(FO + ":CatFood", target=fish, Index=g.get("FishCatch"))
    g.set("CatchHeld", pp.out(food, "Held"))
    g.set("CatchSpot", pp.out(food, "Spot"))
    g.ret(Lying=pp.out(food, "Ok"), Middle=g.get("CatchSpot"))
    f = g.fork(finger, 500)
    state = f.node_of(me + "FishLying")
    f.ret(Lying=pp.out(state, "Lying"), Middle=pp.out(state, "Middle"))

    # CatchScan -> Found: the nearest catch the cat sees (cat.js findFish): FishCatch and FishAt set, the catch claimed
    g, _ = pp.function(bp, "CatchScan", outputs=[("Found", pp.BOOL)])
    g.set("FishCatch", -1)
    g.set("CatchBest", g.get("FishReachCm"))
    fish = fishing(g, me)
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Kept", FO, fish))
    n, done = g.count(0, op(g, "Subtract_IntInt", A=count, B=1))
    food = g.node_of(FO + ":CatFood", target=fish, Index=n)
    g.branch(pp.out(food, "Ok"))
    g.set("CatchHeld", pp.out(food, "Held"))
    g.set("CatchSpot", pp.out(food, "Spot"))
    body, _ = body_of(g, g.item(g.get("Kept", FO, fish), n))
    g.branch(op(g, "Not_PreBool", A=g.pure("ActorComponent:ComponentHasTag", target=body, Tag=TAG)))
    up = op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=g_split(g, g.get("CatchSpot"))[2], B=g_split(g, figure_location(g))[2]))
    g.branch(op(g, "LessEqual_DoubleDouble", A=up, B=op(g, "SelectFloat", A=HELD_UP_CM, B=LAID_CM, bPickA=g.get("CatchHeld"))))
    away = op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("CatchSpot"), B=figure_location(g)))
    g.branch(op(g, "Less_DoubleDouble", A=away, B=g.get("CatchBest")))
    start = op(g, "Add_VectorVector", A=figure_location(g), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=LIFT))
    trace = clear(g, start, lifted(g, g.get("CatchSpot"), figure_location(g)))
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    away = op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("CatchSpot"), B=figure_location(g)))
    g.branch(op(g, "BooleanOR", A=op(g, "Not_PreBool", A=pp.out(trace, "ReturnValue")),
                B=op(g, "GreaterEqual_DoubleDouble", A=pp.out(hit, "Distance"), B=op(g, "Subtract_DoubleDouble", A=away, B=25.0))))
    g.set("FishCatch", n)
    g.set("FishAt", g.get("CatchSpot"))
    g.set("CatchBest", away)
    e = g.fork(done, 500)
    none = e.branch(op(e, "GreaterEqual_IntInt", A=e.get("FishCatch"), B=0))
    fish = fishing(e, me)
    actor = e.item(e.get("Kept", FO, fish), e.get("FishCatch"))
    e.set("CatchScale", e.pure("Actor:GetActorScale3D", target=actor))
    _, tags = body_of(e, e.item(e.get("Kept", FO, fish), e.get("FishCatch")))
    e.run("KismetArrayLibrary:Array_AddUnique", TargetArray=tags, NewItem=TAG)
    e.ret(Found=True)
    e.fork(none, 800).ret(Found=False)

    # CatchFollow -> Blocked: walking to a catch held out, FishAt is where the hand has it now; Blocked: a wall or a piece of
    # furniture AHEAD cm on the way (cat.js updateFish)
    g, _ = pp.function(bp, "CatchFollow", outputs=[("Blocked", pp.BOOL)])
    free = g.branch(op(g, "BooleanAND", A=op(g, "GreaterEqual_IntInt", A=g.get("FishCatch"), B=0), B=g.get("CatchHeld")))
    g.set("FishAt", g.get("CatchSpot"))
    start = op(g, "Add_VectorVector", A=figure_location(g), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=LIFT))
    flat = op(g, "Subtract_VectorVector", A=lifted(g, g.get("FishAt"), figure_location(g)), B=start)
    near = op(g, "FMin", A=AHEAD, B=op(g, "VSize", A=flat))
    ahead = op(g, "Multiply_VectorFloat", A=g.pure("KismetMathLibrary:Normal", A=flat, Tolerance=0.0001), B=near)
    trace = clear(g, start, op(g, "Add_VectorVector", A=start, B=ahead))
    g.ret(Blocked=pp.out(trace, "ReturnValue"))
    g.fork(free, 600).ret(Blocked=False)

    # CatchRelease: no longer after its catch (given up, patted, gone behind a door ...): whole again, free for another cat
    g, _ = pp.function(bp, "CatchRelease")
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("FishCatch"), B=0))
    g.branch(op(g, "BooleanOR", A=op(g, "EqualEqual_IntInt", A=g.get("FishPhase"), B=0),
                B=op(g, "EqualEqual_IntInt", A=g.get("FishPhase"), B=4)))
    fish = fishing(g, me)
    g.run("Actor:SetActorScale3D", g.item(g.get("Kept", FO, fish), g.get("FishCatch")), NewScale3D=g.get("CatchScale"))
    _, tags = body_of(g, g.item(g.get("Kept", FO, fish), g.get("FishCatch")))
    g.run("KismetArrayLibrary:Array_RemoveItem", TargetArray=tags, Item=TAG)
    g.set("FishCatch", -1)
