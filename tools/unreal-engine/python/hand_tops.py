"""#3352: gated put-down tops for BPC_LundenHand (src/furniture.js surfaces `gate`, #447; src/main.js `shown`).

The web shows some tops only in one state of a door: the secretary's and the Berdi desk's flap is a desk only while it
rests open (`desk.visible = isOpen && t >= 1`), and such a door does not leave that state while something stands on the
top (the flap's `blocked`: "Ta bort det som står på skivan först"). measurements.json interaction.carry.surfaces gives
such a top its storage front (`front`), the state it is there in (`open`) and the refusal (`blockedText`).

TopShown(Top) -> Shown: FindSpot takes a top only while it is shown: no front (an ordinary top), or the front's interactable
(tag interact:<front>, found once) rests in that state: TargetOpen as wanted and its root at the matching rotation (no
put-down onto a flap still swinging). TopOccupied(Top) -> Occupied: one of the hand's things (neither held nor in a pocket)
stands on the top. TopRefuse() -> Refused (TryUse after Look, empty hand): E aimed at such a front while it is in that
state and its top is occupied says the refusal and uses the press, so the door does not move (the HUD's prompt still
names the door: BP_LundenSwingDoor's Blocked() knows only its Blockers).
"""
import unreal as u

import player_parts as pp
import hand_inventory as inventory

DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"
REST = 0.02  # rad: the front rests in its state within this angle of its stop (MoveComponentTo ends on it exactly)
BELOW, ABOVE = 3.0, 40.0  # cm under / over a top a thing's origin may lie and still stand on it (*assumption*)
ACTOR = inventory.ACTOR
VARIABLES = {"LooseTops": pp.array(pp.BOOL), "TopFronts": pp.array(pp.NAME), "TopOpen": pp.array(pp.BOOL), "TopBlockedTexts": pp.array(pp.STRING),
             "TopFrontActors": pp.array(ACTOR), "TopThings": pp.array(ACTOR), "TopsReady": pp.BOOL,
             "TopSaid": pp.STRING, "TopRefusals": pp.INT}  # (the last refusal and their count, for tests/test_secretary.py)
FUNCTIONS = ("CacheTops", "TopFront", "TopShown", "TopThing", "TopOccupied", "TopRefuse")


def defaults(d, carry):
    tops = carry["surfaces"]
    d.set_editor_property("LooseTops", carry["looseTops"])
    for name, v in {"TopFronts": [u.Name("interact:" + s["front"]) if s.get("front") else u.Name("None") for s in tops],
                    "TopOpen": [bool(s.get("open")) for s in tops], "TopBlockedTexts": [s.get("blockedText", "") for s in tops],
                    "TopsReady": False, "TopSaid": "", "TopRefusals": 0}.items():
        d.set_editor_property(name, v)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def valid(g, thing):
    return g.pure("KismetSystemLibrary:IsValid", Object=thing)


def put(g, array, index, source):
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(array), Index=index, Item=source, bSizeToFit=False)


def build(bp, me):
    door = u.load_class(None, pp.class_path(DOOR))
    if not door:
        raise RuntimeError("Build BP_LundenSwingDoor (build_interaction.py) before the hand")
    dp = pp.class_path(DOOR)

    # CacheTops(): the arrays of fronts and things, once (filled lazily: the interaction level may stream in later)
    g, _ = pp.function(bp, "CacheTops")
    g.branch(g.op("Not_PreBool", A=g.get("TopsReady")))
    g.run("KismetArrayLibrary:Array_Resize", TargetArray=g.get("TopFrontActors"),
          Size=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("TopFronts")))
    g.run("KismetArrayLibrary:Array_Resize", TargetArray=g.get("TopThings"),
          Size=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("ItemTags")))
    g.set("TopsReady", True)

    # TopFront(Top) -> Front: the top's front interactable (None: an ordinary top, or its front is not in the world)
    g, p = pp.function(bp, "TopFront", [("Top", pp.INT)], [("Front", ACTOR)])
    g.run(me + ":CacheTops")
    tag = g.item(g.get("TopFronts"), p["Top"])
    g.branch(g.op("NotEqual_NameName", A=tag, B="None"))
    known = g.branch(g.op("Not_PreBool", A=valid(g, g.item(g.get("TopFrontActors"), p["Top"]))))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    put(g, "TopFrontActors", p["Top"], g.item(found, 0))
    g.ret(Front=g.item(g.get("TopFrontActors"), p["Top"]))
    k = g.fork(known, 500)
    k.ret(Front=k.item(k.get("TopFrontActors"), p["Top"]))

    # TopShown(Top) -> Shown: no front, or the front rests in the top's state
    g, p = pp.function(bp, "TopShown", [("Top", pp.INT)], [("Shown", pp.BOOL)])
    # Like PickSpot, geometric placement must also ignore a hidden parent (#3409, #3412).
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    off = g.pure("Actor:ActorHasTag", pc, Tag="lunden:furniture-off")
    g.branch(g.op("Not_PreBool", A=both(g, off, g.item(g.get("LooseTops"), p["Top"]))))
    front = g.pure(me + ":TopFront", result="Front", Top=p["Top"])
    plain = g.branch(valid(g, front))
    typed = g.cast(front, ["CastToActor"], u.Actor.static_class(), door)
    want = g.item(g.get("TopOpen"), p["Top"])
    stop = g.op("SelectRotator", A=g.get("OpenRotation", dp, typed), B=g.get("ClosedRotation", dp, typed), bPickA=want)
    rel = g.pure("SceneComponent:GetRelativeTransform", target=g.pure("Actor:K2_GetRootComponent", target=typed))
    now = g.pure("KismetMathLibrary:BreakTransform", result="Rotation", InTransform=rel)
    apart = g.op("Quat_AngularDistance", A=g.op("Conv_RotatorToQuaternion", InRot=now), B=g.op("Conv_RotatorToQuaternion", InRot=stop))
    g.ret(Shown=both(g, g.op("EqualEqual_BoolBool", A=g.get("TargetOpen", dp, typed), B=want), g.op("Less_DoubleDouble", A=apart, B=REST)))
    g.fork(plain, 500).ret(Shown=True)

    # TopThing(Index) -> Thing: the carry thing's actor (its grab box's parent), found once
    g, p = pp.function(bp, "TopThing", [("Index", pp.INT)], [("Thing", ACTOR)])
    g.run(me + ":CacheTops")
    i = p["Index"]
    known = g.branch(g.op("Not_PreBool", A=valid(g, g.item(g.get("TopThings"), i))))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=inventory.item_tag(g, g.item(g.get("ItemTags"), i)))
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=boxes), B=0))
    put(g, "TopThings", i, g.pure("Actor:GetAttachParentActor", target=g.item(boxes, 0)))
    g.ret(Thing=g.item(g.get("TopThings"), i))
    k = g.fork(known, 500)
    k.ret(Thing=k.item(k.get("TopThings"), i))

    # TopOccupied(Top) -> Occupied: a thing of the hand, neither held nor in a pocket, stands on the top
    g, p = pp.function(bp, "TopOccupied", [("Top", pp.INT)], [("Occupied", pp.BOOL)])
    _, i, done = g.loop(g.get("ItemTags"))
    g.branch(both(g, g.op("NotEqual_IntInt", A=i, B=g.get("Held")),
                  g.op("Not_PreBool", A=g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("SlotItems"), ItemToFind=i))))
    thing = g.pure(me + ":TopThing", result="Thing", Index=i)
    g.branch(valid(g, thing))
    low = g.node_of("KismetMathLibrary:BreakVector", InVec=g.item(g.get("TopMin"), p["Top"]))
    high = g.node_of("KismetMathLibrary:BreakVector", InVec=g.item(g.get("TopMax"), p["Top"]))
    at = g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:K2_GetActorLocation", target=thing))

    def inside(v, a, b):
        return g.op("InRange_FloatFloat", Value=v, Min=a, Max=b, InclusiveMin=True, InclusiveMax=True)
    z = pp.out(low, "Z")
    g.branch(both(g, inside(pp.out(at, "X"), pp.out(low, "X"), pp.out(high, "X")), inside(pp.out(at, "Y"), pp.out(low, "Y"), pp.out(high, "Y")),
                  inside(pp.out(at, "Z"), g.op("Subtract_DoubleDouble", A=z, B=BELOW), g.op("Add_DoubleDouble", A=z, B=ABOVE))))
    g.ret(Occupied=True)
    g.fork(done, 700).ret(Occupied=False)

    # TopRefuse() -> Refused: after Look with an empty hand: E aimed at a gated top's front in the top's state with
    # something on the top says the door's refusal and uses the press
    g, _ = pp.function(bp, "TopRefuse", [], [("Refused", pp.BOOL)])
    g.branch(both(g, g.op("Less_IntInt", A=g.get("Held"), B=0), valid(g, g.get("HitActor"))))
    parent = g.pure("Actor:GetAttachParentActor", target=g.get("HitActor"))
    tag, k, done = g.loop(g.get("TopFronts"))
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=g.item(g.get("TopBlockedTexts"), k), B=""))
    front = g.pure(me + ":TopFront", result="Front", Top=k)
    g.branch(both(g, valid(g, front), g.op("EqualEqual_ObjectObject", A=front, B=parent)))
    typed = g.cast(front, ["CastToActor"], u.Actor.static_class(), door)
    g.branch(g.op("EqualEqual_BoolBool", A=g.get("TargetOpen", dp, typed), B=g.item(g.get("TopOpen"), k)))
    g.branch(g.pure(me + ":TopOccupied", result="Occupied", Top=k))
    g.set("TopSaid", g.item(g.get("TopBlockedTexts"), k))
    g.set("TopRefusals", g.op("Add_IntInt", A=g.get("TopRefusals"), B=1))
    g.run(me + ":Say", Text=g.get("TopSaid"))
    g.ret(Refused=True)
    g.fork(done, 900).ret(Refused=False)


def try_use(h, me, acted):
    """Chain on `h` (TryUse after Look): a refused press ends there; otherwise `h` continues (returned)."""
    free = h.branch(h.pure(me + ":TopRefuse", result="Refused"))
    acted(h)
    return h.fork(free, h.y + 250)
