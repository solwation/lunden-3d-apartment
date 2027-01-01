"""#3579: glasses and bottles behind a cabinet's glass doors (src/showcase.js, src/rearrange.js `showcase`), for the receivers of
furniture_layout.py.

When a piece with glasses and bottles (BESTÅ, the wine rack) goes to Förrådet and one of them would land on a cabinet with glass
doors, all of them stand on the shelves behind the glass instead. The web's own rule places them in the export (export-showcase.js,
measurements interaction.carry.showcase), so this is only a table: for each of the piece's things and each such cabinet a place
in the cabinet's frame. FindCase chooses the cabinet, before furniture_seats.py `drop` runs; CasePlace answers for one thing.

What a parked piece drops remembers its place on it (`Dropped`, src/rearrange.js `dropped`) and goes back when the piece is taken
out again, if nobody has touched it meanwhile."""
import unreal as u

from furniture_edit_graph import ME
import player_parts as pp

ARRAY = "KismetArrayLibrary:"
NO_ROOM = -100000.0  # cm: this thing has no place in that cabinet (it falls like everything else)
GAP = 6.0  # cm: src/config.js REARRANGE.supportGap
INSTANCE_FIELDS = ("ShowItems", "ShowHome", "ShowCabinets", "ShowAt")
VARIABLES = {"ShowItems": pp.array(pp.INT), "ShowHome": pp.array(pp.VEC), "ShowAt": pp.array(pp.VEC), "CaseSet": pp.INT, "CaseTop": pp.INT,
             "Dropped": pp.array(pp.INT), "DroppedAt": pp.array(pp.VEC), "DroppedTurn": pp.array(pp.ROT), "AtHome": pp.BOOL}
FUNCTIONS = ("HoldsTop", "ForgetDropped", "FindCase", "CasePlace")


def graphs(bp, hand):
    """Before furniture_seats.build, whose FollowTops calls both. `hand`: the hand's asset path."""
    H = pp.class_path(hand)
    # HoldsTop(Top) -> Yes: is the hand's top `Top` on this piece, and does the piece stand in the home
    g, p = pp.function(bp, "HoldsTop", [("Top", pp.INT)], [("Yes", pp.BOOL)])
    g.ret(Yes=g.op("BooleanAND", A=g.op("Not_PreBool", A=g.get("Stored")), B=g.pure(ARRAY + "Array_Contains", TargetArray=g.get("TopIndex"), ItemToFind=p["Top"])))

    # ForgetDropped(Index): the thing has gone back to the piece it belongs on, so this one does not take it along later
    # (not that piece itself: it is going through its own list just now)
    g, p = pp.function(bp, "ForgetDropped", [("Index", pp.INT)])
    g.branch(g.op("Not_PreBool", A=g.get("Returning")))
    item, k, _ = g.loop(g.get("Dropped"))
    g.branch(g.op("EqualEqual_IntInt", A=item, B=p["Index"]))
    g.run(ARRAY + "Array_Set", TargetArray=g.get("Dropped"), Index=k, Item=-1, bSizeToFit=False)

    # FindCase(): CaseSet = the cabinet of ShowCabinets one of this piece's glasses or bottles would land on, else -1
    g, _ = pp.function(bp, "FindCase")
    g.set("CaseSet", -1)
    for name in ("Dropped", "DroppedAt", "DroppedTurn"):
        g.run(ARRAY + "Array_Clear", TargetArray=g.get(name))
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("ShowCabinets")), B=0))
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    part = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=H), hand)
    home, _, _ = g.loop(g.get("ShowHome"))
    g.branch(g.op("Less_IntInt", A=g.get("CaseSet"), B=0))
    at = g.node_of("KismetMathLibrary:BreakVector", InVec=g.op("TransformLocation", T=g.get("LastFrame"), Location=home))
    g.set("DropTo", g.get("FloorZ"))
    g.set("CaseTop", -1)
    low, t, done = g.loop(g.get("TopMin", H, part))
    lo = g.node_of("KismetMathLibrary:BreakVector", InVec=low)
    hi = g.node_of("KismetMathLibrary:BreakVector", InVec=g.item(g.get("TopMax", H, part), t))
    inside = [g.op("InRange_FloatFloat", Value=pp.out(at, axis), Min=pp.out(lo, axis), Max=pp.out(hi, axis), InclusiveMin=True, InclusiveMax=True) for axis in "XY"]
    own = g.pure(ARRAY + "Array_Contains", TargetArray=g.get("TopIndex"), ItemToFind=t)
    g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=inside[0], B=inside[1]), B=g.op("Not_PreBool", A=own)))
    under = g.op("Less_DoubleDouble", A=pp.out(hi, "Z"), B=g.op("Add_DoubleDouble", A=pp.out(at, "Z"), B=GAP))
    g.branch(g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=pp.out(hi, "Z"), B=g.get("DropTo")), B=under))
    g.set("DropTo", pp.out(hi, "Z"))
    g.set("CaseTop", t)
    g = g.fork(done, g.y + 400)
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("CaseTop"), B=0))
    case, n, _ = g.loop(g.get("ShowCabinets"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=case))
    g.branch(pp.out(g.run(ME + "HoldsTop", target=case, Top=g.get("CaseTop")), "Yes"))
    g.set("CaseSet", n)

    # CasePlace(Index) -> Found, At: the thing's place in that cabinet's frame
    g, p = pp.function(bp, "CasePlace", [("Index", pp.INT)], [("Found", pp.BOOL), ("At", pp.VEC)])
    none = g.branch(g.op("GreaterEqual_IntInt", A=g.get("CaseSet"), B=0))
    item, k, missing = g.loop(g.get("ShowItems"))
    g.branch(g.op("EqualEqual_IntInt", A=item, B=p["Index"]))
    row = g.op("Multiply_IntInt", A=g.get("CaseSet"), B=g.pure(ARRAY + "Array_Length", TargetArray=g.get("ShowItems")))
    at = g.item(g.get("ShowAt"), g.op("Add_IntInt", A=row, B=k))
    z = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=at), "Z")
    g.ret(Found=g.op("Greater_DoubleDouble", A=z, B=NO_ROOM / 2), At=at)
    g.fork(missing, g.y + 300).ret(Found=False)
    g.fork(none, g.y + 600).ret(Found=False)


def bind(receivers, measurements, by_id):
    """Give each piece with glasses or bottles its rows. `receivers`: web id -> its receiver. A cabinet without one is left out."""
    carry = measurements["interaction"]["carry"]
    index = {item["id"]: i for i, item in enumerate(carry["items"])}
    for row in carry.get("showcase", ()):
        piece = receivers.get(row["piece"])
        known = [k for k, item in enumerate(row["items"]) if item in index and item in by_id]
        cabinets = [c for c in row["cabinets"] if c["piece"] in receivers]
        if not piece or not known or not cabinets:
            continue
        local = lambda owner, cm: u.MathLibrary.inverse_transform_location(owner.get_editor_property("FurnitureActor").get_actor_transform(), u.Vector(*cm))  # noqa: E731
        piece.set_editor_property("ShowItems", [index[row["items"][k]] for k in known])
        piece.set_editor_property("ShowHome", [local(piece, tuple(getattr(by_id[row["items"][k]].get_actor_location(), a) for a in "xyz")) for k in known])
        piece.set_editor_property("ShowCabinets", [receivers[c["piece"]] for c in cabinets])
        piece.set_editor_property("ShowAt", [local(receivers[c["piece"]], c["at"][k]) if c["at"][k] else u.Vector(0, 0, NO_ROOM)
                                             for c in cabinets for k in known])
