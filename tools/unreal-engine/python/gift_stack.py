"""#3097: Santa's wrapped parcels stand on each other (src/santagifts.js stackHit, removeSupport, putBack), in BPC_LundenHand.

StackSpot() -> Found: with a wrapped parcel in the hand and another one's top under the view, its place on that top (PlaceLocation,
    PlaceRotation: the middle and the turn of the one below). hand_place.py PlaceSpot asks it first, so the ghost stands there, and
    use() puts the parcel there before TryTake would take the lower one instead.
AimGift(), SettleGifts(): around TryUse's TryTake. A parcel taken from under others lets them down by one parcel, and saves where they now
    stand. The homes of parcels being carried follow.
GiftHome(): the held parcel's own place is on top of whatever parcel stands there now, never inside it.
A pile is read from where the parcels stand (one above the other within `tolerance`), not stored, so it survives a restart.
GiftOpened is BP_LundenSanta's (build_santa.py HandTick): an opened toy carries no parcel and is not piled.
"""
import json
from pathlib import Path

import player_parts as pp
import hand_inventory as inventory
import santa_hand

VARIABLES = {"GiftFirst": pp.INT, "GiftOpened": pp.array(pp.BOOL), "StackOn": inventory.ACTOR, "StackAlong": pp.REAL, "GiftAt": pp.VEC,
             "GiftCarried": pp.BOOL}
FUNCTIONS = ("StackSpot", "AimGift", "SettleGifts", "GiftHome")
REACH_SLACK = 5.0  # cm past the first hit (hand_place.py REACH_SLACK)


def measures():
    return json.loads(santa_hand.CONTRACT.read_text(encoding="utf-8"))["carry"]


def defaults(items):
    """BPC_LundenHand's defaults: the first parcel's carry index (they follow each other)."""
    return {"GiftFirst": next((i for i, item in enumerate(items) if item["id"] == santa_hand.ITEM + "0"), -1), "GiftOpened": [False] * santa_hand.SLOTS}


def both(g, *values):
    first = values[0]
    for other in values[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def no(g, value):
    return g.op("Not_PreBool", A=value)


def split(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return [pp.out(node, k) for k in "XYZ"]


def is_parcel(g, index):
    """The carry item is a parcel, still wrapped."""
    slot = g.op("Subtract_IntInt", A=index, B=g.get("GiftFirst"))
    last = santa_hand.SLOTS - 1
    return both(g, g.op("GreaterEqual_IntInt", A=g.get("GiftFirst"), B=0), g.op("GreaterEqual_IntInt", A=slot, B=0), g.op("LessEqual_IntInt", A=slot, B=last),
                no(g, g.item(g.get("GiftOpened"), g.op("Max", A=0, B=g.op("Min", A=slot, B=last)))))


def carried(g, index):
    return g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("SlotItems"), ItemToFind=index)


def others(g, me, index):
    """Loop over the wrapped parcels but `index`: (the parcel's carry index, its actor, the loop's end)."""
    k, done = g.count(0, santa_hand.SLOTS - 1)
    i = g.op("Add_IntInt", A=g.get("GiftFirst"), B=k)
    g.branch(both(g, g.op("NotEqual_IntInt", A=i, B=index), is_parcel(g, i)))
    thing = g.pure(me + ":TopThing", result="Thing", Index=i)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=thing))
    return i, thing, done


def above(g, place, base, low, high, tolerance):
    """`place` is over `base` in one pile, between `low` and `high` cm up."""
    (x, y, z), (bx, by, bz) = split(g, place), split(g, base)
    near = [g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=a, B=b)), B=tolerance) for a, b in ((x, bx), (y, by))]
    return both(g, *near, g.op("InRange_FloatFloat", Value=g.op("Subtract_DoubleDouble", A=z, B=bz), Min=low, Max=high, InclusiveMin=True, InclusiveMax=True))


def lifted(g, place, by):
    return g.op("Add_VectorVector", A=place, B=g.op("MakeVector", X=0.0, Y=0.0, Z=by))


def put(g, array, index, item):
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def build(bp, me):
    c = measures()
    step, tolerance = float(c["stack"]["step"]), float(c["stack"]["tolerance"])
    half, top = c["grab"]["half"], float(c["grab"]["centre"][2]) + float(c["grab"]["half"][2])

    g, _ = pp.function(bp, "StackSpot", [], [("Found", pp.BOOL)])
    held = g.get("Held")
    fall = split(g, g.get("Ahead"))[2]
    nope = [g.branch(both(g, g.op("GreaterEqual_IntInt", A=held, B=0), is_parcel(g, held), g.op("Less_DoubleDouble", A=fall, B=-0.001)))]
    nope.append(g.branch(no(g, both(g, g.item(g.get("HomeKnown"), held), g.pure(me + ":AimsHome", result="Aims")))))  # (its own place first)
    g.set("StackOn", None)
    g.set("StackAlong", g.op("FMin", A=g.get("Reach"), B=g.op("Add_DoubleDouble", A=g.get("HitDistance"), B=REACH_SLACK)))
    i, thing, done = others(g, me, held)
    g.branch(both(g, no(g, carried(g, i)), no(g, inventory.masked(g, thing))))
    z = split(g, g.pure("Actor:K2_GetActorLocation", target=thing))[2]
    along = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.op("Add_DoubleDouble", A=z, B=top), B=split(g, g.get("Eye"))[2]), B=fall)
    point = g.op("Add_VectorVector", A=g.get("Eye"), B=g.op("Multiply_VectorFloat", A=g.get("Ahead"), B=along))
    x, y, _ = split(g, g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform", target=thing), Location=point))
    g.branch(both(g, g.op("Greater_DoubleDouble", A=along, B=0.0), g.op("Less_DoubleDouble", A=along, B=g.get("StackAlong")),
                  *(g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=v), B=float(h)) for v, h in ((x, half[0]), (y, half[1])))))
    g.set("StackOn", thing)
    g.set("StackAlong", along)
    f = g.fork(done, g.y + 500)
    nope.append(f.branch(f.pure("KismetSystemLibrary:IsValid", Object=f.get("StackOn"))))
    f.set("PlaceLocation", lifted(f, f.pure("Actor:K2_GetActorLocation", target=f.get("StackOn")), step))
    f.set("PlaceRotation", f.pure("Actor:K2_GetActorRotation", target=f.get("StackOn")))
    f.ret(Found=True)
    for n, pin in enumerate(nope):
        g.fork(pin, 1500 + 250 * n).ret(Found=False)

    # AimGift(): what is under the view, and where it stands before it is taken
    g, _ = pp.function(bp, "AimGift")
    g.set("StackOn", None)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("HitActor")))
    g.set("StackOn", g.pure("Actor:GetAttachParentActor", target=g.get("HitActor")))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("StackOn")))
    g.set("GiftAt", g.pure("Actor:K2_GetActorLocation", target=g.get("StackOn")))

    g, _ = pp.function(bp, "SettleGifts")
    held = g.get("Held")
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=held, B=0), is_parcel(g, held), g.op("EqualEqual_ObjectObject", A=g.get("HeldActor"), B=g.get("StackOn"))))
    i, thing, _ = others(g, me, held)
    g.set("GiftCarried", carried(g, i))
    home = g.item(g.get("HomeLocation"), i)
    place = g.op("SelectVector", A=home, B=g.pure("Actor:K2_GetActorLocation", target=thing), bPickA=g.get("GiftCarried"))
    g.branch(above(g, place, g.get("GiftAt"), step / 2, step * santa_hand.SLOTS, tolerance))
    put(g, "HomeLocation", i, lifted(g, home, -step))
    g.branch(no(g, g.get("GiftCarried")))
    g.run("Actor:K2_SetActorLocation", target=thing, NewLocation=lifted(g, g.pure("Actor:K2_GetActorLocation", target=thing), -step), bSweep=False, bTeleport=True)
    g.run(me + ":RememberHome", Placed=True, Index=i, Thing=thing, Returned=False)

    g, _ = pp.function(bp, "GiftHome")
    held = g.get("Held")
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=held, B=0), is_parcel(g, held)))
    g.branch(g.item(g.get("HomeKnown"), held))
    g.count(1, santa_hand.SLOTS - 1)  # (each round may lift it onto the next parcel up)
    i, thing, _ = others(g, me, held)
    g.branch(no(g, carried(g, i)))
    at = g.pure("Actor:K2_GetActorLocation", target=thing)
    g.branch(above(g, at, g.item(g.get("HomeLocation"), held), -step / 2, step / 2, tolerance))
    put(g, "HomeLocation", held, lifted(g, at, step))
    put(g, "HomeRotation", held, g.pure("Actor:K2_GetActorRotation", target=thing))


def place(g, me):
    """Chain on PlaceSpot `g` once something is held: the place on a parcel's top, else `g` continues."""
    other = g.branch(pp.out(g.run(me + ":StackSpot"), "Found"))
    g.set("PlaceValid", True)
    return g.fork(other, g.y + 300)


def use(h, me, acted):
    """Chain on TryUse `h` before TryTake: the parcel in the hand goes on the top under the view."""
    other = h.branch(pp.out(h.run(me + ":StackSpot"), "Found"))
    h.run(me + ":Release", Location=h.get("PlaceLocation"), Rotation=h.get("PlaceRotation"), Returned=False)
    acted(h)
    return h.fork(other, h.y + 250)
