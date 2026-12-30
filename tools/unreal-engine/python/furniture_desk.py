"""#3452: the two bunk receivers publish separate local tops to BPC_LundenHand.

The held thing keeps its own home. As on the web only the loose placement
travels with a live move. Offline reload already restored it in world space.
"""
import unreal as u

import build_network as network
import furniture_seats as seats
import player_parts as pp

ME = pp.class_path("/Game/Lunden/Furniture/BP_LundenFurnitureLayout") + ":"
H = pp.class_path(seats.HAND)
ARRAY = "KismetArrayLibrary:"
BUNKS = ("f-bunk-1-0.7-1.52-0-0", "f-bunk-1-5.05-11.1-0-0")
FUNCTIONS = ("SetLoftDesk", "DeskContents", "DeskFree", "FollowLoftDesk")
VARIABLES = {
    "HasLoftDesk": pp.BOOL, "SecondDesk": pp.BOOL,
    "DeskChoices": pp.array(pp.STRING), "DeskMin": pp.array(pp.VEC), "DeskMax": pp.array(pp.VEC),
}
INSTANCE_FIELDS = tuple(VARIABLES)
VARIABLES.update({"DeskFrame": seats.TRANSFORM, "DeskOn": pp.BOOL,
                  "ActiveDeskLow": pp.array(pp.VEC), "ActiveDeskHigh": pp.array(pp.VEC)})


def props(web_id, model, measurements):
    if web_id not in BUNKS:
        return {}
    # Even the bare desk has several free surfaces (the rear post).
    # Element zero spans the *whole* desktop, including blocked regions.
    empty = next(c["surfaces"] for c in model["choices"] if c["key"] == "loft-none-0")
    top = {"z": empty[0]["z"]}
    for axis in ("x", "y"):
        for edge, fn in (("0", min), ("1", max)):
            k = axis + edge
            top[k] = fn(r[k] for r in empty)
    rows = [("", top)] + [(c["key"], r) for c in model["choices"] for r in c["surfaces"]]
    return {"HasLoftDesk": True, "SecondDesk": web_id == BUNKS[1],
            "DeskChoices": [key for key, _ in rows],
            "DeskMin": [u.Vector(r["x0"], r["y0"], r["z"]) for _, r in rows],
            "DeskMax": [u.Vector(r["x1"], r["y1"], r["z"]) for _, r in rows]}


def hand_of(g):
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    return network.component(g, pawn, seats.HAND)


def build(bp):
    g, _ = pp.function(bp, "SetLoftDesk")
    g.branch(g.get("HasLoftDesk"))
    hand = hand_of(g)
    piece = g.get("FurnitureActor")
    g.set("DeskFrame", g.pure("Actor:GetTransform", target=piece))
    g.set("DeskOn", g.pure("KismetStringLibrary:NotEqual_StrStr", A=g.get("LoftChoice"), B="original"))
    for name in ("ActiveDeskLow", "ActiveDeskHigh"):
        g.run(ARRAY + "Array_Clear", TargetArray=g.get(name))
    choice, i, done = g.loop(g.get("DeskChoices"))
    match = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=choice, B=g.get("LoftChoice"))
    g.branch(g.op("BooleanAND", A=g.get("DeskOn"), B=g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=i, B=0), B=match)))
    for dest, src in (("ActiveDeskLow", "DeskMin"), ("ActiveDeskHigh", "DeskMax")):
        g.run(ARRAY + "Array_Add", TargetArray=g.get(dest), NewItem=g.item(g.get(src), i))
    g = g.fork(done, 600)
    first = g.branch(g.get("SecondDesk"))
    for stage, suffix in ((g, "B"), (g.fork(first, 1200), "A")):
        stage.set("DeskRoot" + suffix, piece, H, hand)
        for side in ("Low", "High"):
            stage.set("Desk" + side + suffix, stage.get("ActiveDesk" + side), H, hand)

    g, p = pp.function(bp, "DeskContents", [("Move", pp.BOOL)], [("Free", pp.BOOL)])
    inactive = g.branch(g.get("DeskOn"))
    g.fork(inactive, 400).ret(Free=True)
    hand = hand_of(g)
    _, index, done = g.loop(g.get("ItemTags", H, hand))
    g.branch(g.op("NotEqual_IntInt", A=index, B=g.get("Held", H, hand)))
    g.branch(g.op("Not_PreBool", A=g.pure(ARRAY + "Array_Contains", TargetArray=g.get("SlotItems", H, hand), ItemToFind=index)))
    g.branch(g.op("Less_IntInt", A=g.item(g.get("ItemPlaces", H, hand), index), B=0))
    thing = g.pure(H + ":TopThing", target=hand, result="Thing", Index=index)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=thing))
    # A peer's hand hides the local replica. Never rewrite its stale pose.
    g.branch(g.op("Not_PreBool", A=g.get("bHidden", "/Script/Engine.Actor", thing)))
    rel = g.op("MakeRelativeTransform", A=g.pure("Actor:GetTransform", target=thing), RelativeTo=g.get("DeskFrame"))
    point = pp.out(g.node_of("KismetMathLibrary:BreakTransform", InTransform=rel), "Location")
    v, lo, hi = (g.node_of("KismetMathLibrary:BreakVector", InVec=value)
                 for value in (point, g.item(g.get("DeskMin"), 0), g.item(g.get("DeskMax"), 0)))
    for axis in "XYZ":
        low, high = pp.out(lo, axis), pp.out(hi, axis)
        if axis == "Z":
            low = g.op("Subtract_DoubleDouble", A=low, B=2.0)
            high = g.op("Add_DoubleDouble", A=high, B=seats.THING_ABOVE)
        g.branch(g.op("InRange_FloatFloat", Value=pp.out(v, axis), Min=low, Max=high, InclusiveMin=True, InclusiveMax=True))
    check = g.branch(p["Move"])
    g.fork(check, 800).ret(Free=False)
    frame = g.pure("Actor:GetTransform", target=g.get("FurnitureActor"))
    g.run("Actor:K2_SetActorTransform", target=thing, NewTransform=g.op("ComposeTransforms", A=rel, B=frame), bSweep=False, bTeleport=True)
    g.run(H + ":RememberHome", target=hand, Placed=True, Index=index, Thing=thing, Returned=False)
    g.fork(done, 1400).ret(Free=True)

    g, _ = pp.function(bp, "DeskFree", outputs=[("Free", pp.BOOL)])
    g.ret(Free=g.pure(ME + "DeskContents", result="Free", Move=False))

    g, _ = pp.function(bp, "FollowLoftDesk")
    g.branch(g.get("DeskOn"))
    replay = g.branch(g.op("Not_PreBool", A=g.get("RestoringLayout")))
    g.run(ME + "DeskContents", Move=True)
    for stage in (g, g.fork(replay, 600)):
        stage.set("DeskFrame", stage.pure("Actor:GetTransform", target=stage.get("FurnitureActor")))
