"""Preview and confirm the exported textile choices of the L1007 rugs (#2648) and upholstery surfaces (#2860).

One receiver holds every surface in parallel arrays (FabricMeshes, FabricIds, FabricSurfaces, FabricCatalogues,
FabricLow/High, FabricChoices, FabricRevisions) and every material slot a surface owns in a second set (FabricSlotMeshes,
FabricSlotElements, FabricSlotOf, FabricSlotKeys; a rug has one slot, a sofa cushion one, the gaming chair two, a curtain
one per panel and moving alternate). FabricAimActors/FabricAimOf name extra actors the aim may hit for a surface (a
curtain's pick boxes). The patio's surfaces (#2860) live in another sub-level, which the receiver may not reference: their
slots wait in FabricLateTags/Materials/Of/Keys (the node's actor tag and its imported material) until ResolveFabricLate,
at the start of SyncFabric, finds them in the world and appends them to the slot arrays.
FabricMaterials is keyed `<slot key>/<choice>`. FabricIndex, FabricActor, FabricId and FabricSurface name the surface the
player last aimed at; FabricChoice and FabricRevision mirror that surface's accepted state. Like src/rearrange.js, each
surface keeps its own revision, so a choice on one surface never touches another surface or any furniture pose."""

import unreal as u

import build_network as network
from build_network_peers import local_value, split, string_eq
from furniture_edit_graph import K, ME, S, T, connection, remote
import player_parts as pp

MATERIAL = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
MESH = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
I64 = pp.BP.get_basic_type_by_name("int64")
FUNCTIONS = ("RaiseOne", "RaisePiece", "LiftRugThings", "LiftRugTop", "ReliftRug", "RenderPile", "PileOf", "SetFabricOn", "SetFabric", "CancelFabric", "FabricAt", "FabricRow", "SelectFabric", "ConfirmFabric",
             "ApplyFabricPacket", "RestoreFabricCache", "ResolveFabricLate", "SyncFabric")
# #2885: the last accepted material packet, kept like the web's lunden.furniture.layout (src/rearrange.js CACHE) in the
# save's shared settings (BFL_LundenSave GetSetting/SetSetting); the hub writes it (furniture_layout.py CacheFabricPacket)
SAVE_LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave") + ":"
CACHE_KEY = "FurnitureMaterialsCache"
VARIABLES = {
    "FabricActor": ACTOR, "FabricId": pp.STRING, "FabricSurface": pp.STRING, "FabricLabels": pp.STRING,
    "FabricMaterials": pp.BP.get_map_type(pp.STRING, MATERIAL),
    "FabricAliases": pp.BP.get_map_type(pp.STRING, pp.STRING),
    "FabricLabelSets": pp.BP.get_map_type(pp.STRING, pp.STRING),
    "FabricMeshes": pp.array(MESH), "FabricIds": pp.array(pp.STRING), "FabricSurfaces": pp.array(pp.STRING),
    "FabricCatalogues": pp.array(pp.STRING),
    "FabricLow": pp.array(pp.VEC), "FabricHigh": pp.array(pp.VEC),
    "FabricChoices": pp.array(pp.STRING), "FabricRevisions": pp.array(I64), "FabricIndex": pp.INT,
    "FabricSlotMeshes": pp.array(MESH), "FabricSlotElements": pp.array(pp.INT), "FabricSlotOf": pp.array(pp.INT),
    "FabricSlotKeys": pp.array(pp.STRING), "FabricAimActors": pp.array(ACTOR), "FabricAimOf": pp.array(pp.INT),
    "FabricLateTags": pp.array(pp.NAME), "FabricLateMaterials": pp.array(MATERIAL), "FabricLateOf": pp.array(pp.INT),
    "FabricLateKeys": pp.array(pp.STRING), "FabricLateDone": pp.BOOL,
    "FabricKnown": pp.BOOL, "FabricChoice": pp.STRING, "FabricPreview": pp.STRING,
    "FabricRevision": I64, "FabricBase": I64, "FabricCacheRead": pp.BOOL,
    # #2860: the shown choice of every surface (the preview included), and per rug its long pile (bind_piles)
    "FabricShown": pp.array(pp.STRING), "PileTextile": pp.array(pp.INT), "PileRow": pp.array(pp.INT),
    "PileFlat": pp.array(MESH), "PileShag": pp.array(MESH), "PileTall": pp.array(MESH), "PileShagKeys": pp.array(pp.STRING),
    "PileTallChoice": pp.array(pp.STRING), "PileTallLift": pp.array(pp.REAL), "PileLift": pp.array(pp.REAL), "PileHeight": pp.REAL, "PileOld": pp.array(pp.REAL),
}
INSTANCE_FIELDS = ("FabricActor", "FabricId", "FabricSurface", "FabricLabels", "FabricMaterials", "FabricAliases",
                   "FabricLabelSets", "FabricMeshes", "FabricIds", "FabricSurfaces", "FabricCatalogues", "FabricLow",
                   "FabricHigh", "FabricChoices", "FabricRevisions", "FabricIndex", "FabricSlotMeshes",
                   "FabricSlotElements", "FabricSlotOf", "FabricSlotKeys", "FabricAimActors", "FabricAimOf",
                   "FabricLateTags", "FabricLateMaterials", "FabricLateOf", "FabricLateKeys", "FabricShown", "PileTextile",
                   "PileRow", "PileFlat", "PileShag", "PileTall", "PileTallChoice", "PileTallLift", "PileShagKeys", "PileLift", "PileHeight")
# src/rearrange.js aims with a mesh raycast; the rugs have no simple collision, so the floor hit is tested against each
# rug's own mesh box, a little above and below its top. An upholstery surface is found by the part it hits (its box is
# empty: low above high).
SLACK_CM = 5.0
# #3259: a loose thing of the hand rests on a rug's top when its base (location less RestLift) is this close to the top's
# height; a put-down puts it exactly there (hand_place.py PlaceLocation). Smaller than the pile (LONG_PILE.fiberHeight
# 4.5 cm), so a thing restored already lifted is not lifted again from the flat top (assumption)
RUG_THING_GAP = 2.0
# src/furniture.js bindRugMaterials: the Lugg choice that lays the shag over the flat mesh and lifts the rug's top by
# LONG_PILE.fiberHeight (PileHeight). A textile with a mesh of its own (PileTallChoice) has its own lift: the living-room
# rug's plush, or the thinner rug with flowers (#3525)
LONG_CHOICE = "pile-long"


def rejoin(g, skipped):
    """Continue the chain after an optional part: `skipped` (the exec that bypassed it) joins here."""
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(skipped, pp.inp(merge, "execute"))


def build_pile(bp):
    """#2860: the long pile (src/furniture.js bindRugMaterials render, src/rearrange.js applyMaterialSurface). A rug shows its
    flat mesh, the shag (Lång lugg, in the chosen textile) or the plush (Blågrå långlugg); while either shows, its top is
    PileHeight higher for what stands on it: the hand's place on the rug (its layout receiver's RugAt and RugCentre) and
    every floor piece that stood on the rug, with what stands on that piece (reconcileRugSupport). Like the web this is
    local: the shared layout keeps the poses it had."""
    from furniture_preview import both, either, negate, inside, vector
    me = pp.BP.get_object_reference_type(bp.generated_class())
    pp.variables(bp, {"PileReceiver": pp.array(me)})
    pp.BP.set_blueprint_variable_instance_editable(bp, "PileReceiver", True)
    follow = ("FollowCat", "FollowTops", "FollowLamps", "FollowSeats")

    # RaiseOne(Rise): this piece Rise higher and what follows it (ApplyLayoutRow's Follow steps)
    g, p = pp.function(bp, "RaiseOne", [("Rise", pp.REAL)])
    g.run("Actor:K2_AddActorWorldOffset", target=g.get("FurnitureActor"), DeltaLocation=g.op("MakeVector", X=0, Y=0, Z=p["Rise"]),
          bSweep=False, bTeleport=True)
    for name in follow:
        g.run(ME + name)

    # RaisePiece(Rise): first the receivers standing on this piece's top (furniture_preview AddRugRows' test, before the
    # move), then the piece itself
    g, p = pp.function(bp, "RaisePiece", [("Rise", pp.REAL)])
    carrier = g.pure("Actor:GetTransform", target=g.get("FurnitureActor"))
    member, _, done = g.loop(g.get("Receivers"))
    piece = remote(g, member, "FurnitureActor")
    g.branch(both(g, g.pure(K + "IsValid", Object=piece), g.op("NotEqual_IntInt", A=remote(g, member, "Anchor"), B=1),
                  negate(g, g.pure(S + "EqualEqual_StrStr", A=remote(g, member, "FurnitureId"), B=g.get("FurnitureId")))))
    base = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=piece),
                B=g.op("MakeVector", X=0, Y=0, Z=remote(g, member, "BaseDrop")))
    lx, ly, lz = vector(g, g.op("InverseTransformLocation", T=carrier, Location=base))
    nx, ny, nz = vector(g, g.get("SupportMin"))
    xx, xy, xz = vector(g, g.get("SupportMax"))
    g.branch(both(g, inside(g, lx, nx, xx), inside(g, ly, ny, xy), inside(g, lz, nz, xz)))
    g.run(ME + "RaiseOne", target=member, Rise=p["Rise"])
    g = g.fork(done, 700)
    g.run(ME + "RaiseOne", Rise=p["Rise"])

    # LiftRugThings(Spot, Delta), #3259: the hand's loose things (not held, not in a slot) lying on the hand's rug Spot, at
    # its top before the lift, rise with it (src/rearrange.js snapshotRugSupport/reconcileRugSupport `loose`); their new
    # pose is saved as a placed thing (RememberHome), like FollowTops' carry, so a restart finds them on the pile. Things
    # on a piece standing on the rug are higher than the gap and follow their piece (RaisePiece) instead.
    from furniture_preview import HAND
    g, p = pp.function(bp, "LiftRugThings", [("Spot", pp.INT), ("Delta", pp.REAL)])
    H = pp.class_path(HAND)
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=H), HAND)
    cx, cy, cz = vector(g, g.item(g.get("RugCentre", H, hand), p["Spot"]))
    hx, hy, _ = vector(g, g.item(g.get("RugHalf", H, hand), p["Spot"]))
    turn = g.item(g.get("RugYaw", H, hand), p["Spot"])
    item, index, _ = g.loop(g.get("ItemTags", H, hand))
    g.branch(g.op("NotEqual_IntInt", A=g.get("Held", H, hand), B=index))
    g.branch(negate(g, g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("SlotItems", H, hand), ItemToFind=index)))
    tag = g.pure("KismetStringLibrary:Conv_StringToName", InString=g.pure("KismetStringLibrary:Concat_StrStr", A="carry:",
                 B=g.pure("KismetStringLibrary:Conv_NameToString", InName=item)))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=boxes), B=0))
    thing = g.pure("Actor:GetAttachParentActor", target=g.item(boxes, 0))
    g.branch(g.pure(K + "IsValid", Object=thing))
    x, y, z = vector(g, g.pure("Actor:K2_GetActorLocation", target=thing))
    dx, dy = g.op("Subtract_DoubleDouble", A=x, B=cx), g.op("Subtract_DoubleDouble", A=y, B=cy)
    # (build_hand.py FindSpot's test: a rug turned by its yaw, a round one inside its radius)
    c, s_ = g.op("DegCos", A=turn), g.op("DegSin", A=turn)
    rx = g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=c, B=dx), B=g.op("Multiply_DoubleDouble", A=s_, B=dy))
    ry = g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=s_, B=dx), B=g.op("Multiply_DoubleDouble", A=c, B=dy))
    base = g.op("Subtract_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=z, B=g.item(g.get("RestLift", H, hand), index)), B=cz)
    ring = either(g, negate(g, g.item(g.get("RugRound", H, hand), p["Spot"])),
                  g.op("Less_DoubleDouble", A=g.op("VSizeXY", A=g.op("MakeVector", X=dx, Y=dy, Z=0)), B=hx))
    g.branch(both(g, inside(g, rx, g.op("Multiply_DoubleDouble", A=hx, B=-1), hx),
                  inside(g, ry, g.op("Multiply_DoubleDouble", A=hy, B=-1), hy),
                  inside(g, base, -RUG_THING_GAP, RUG_THING_GAP), ring))
    g.run("Actor:K2_AddActorWorldOffset", target=thing, DeltaLocation=g.op("MakeVector", X=0, Y=0, Z=p["Delta"]),
          bSweep=False, bTeleport=True)
    g.run(H + ":RememberHome", target=hand, Placed=True, Index=index, Thing=thing, Returned=False)

    # LiftRugTop(Delta), on a rug's own receiver: its places for the hand Delta higher, both in the rug's frame (RugAt, which
    # FollowTops writes out after a move) and the hand's own (BPC_LundenHand RugCentre), where RugLift and a put-down find
    # the rug's top (written here too: FollowTops waits for the hand's saved things)
    from furniture_preview import HAND
    g, p = pp.function(bp, "LiftRugTop", [("Delta", pp.REAL)])
    up = g.op("MakeVector", X=0, Y=0, Z=p["Delta"])
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND)), HAND)
    spot, n, _ = g.loop(g.get("RugIndex"))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("RugAt"), Index=n, bSizeToFit=False,
          Item=g.op("Add_VectorVector", A=g.item(g.get("RugAt"), n), B=up))
    g.run(ME + "LiftRugThings", Spot=spot, Delta=p["Delta"])
    centres = g.get("RugCentre", pp.class_path(HAND), hand)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=centres, Index=spot, bSizeToFit=False,
          Item=g.op("Add_VectorVector", A=g.item(g.get("RugCentre", pp.class_path(HAND), hand), spot), B=up))

    # ReliftRug(Rug, Delta): every floor piece's rug lift before and after the rug's top moved; one that stood on the
    # floor plus its lift (src/rearrange.js snapshotRugSupport) rises by the difference
    g, p = pp.function(bp, "ReliftRug", [("Rug", pp.INT), ("Delta", pp.REAL)])
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("PileOld"))

    def lift_of(c, other):
        model = remote(c, other, "FurnitureActor")
        return pp.out(c.run(ME + "RugLift", target=other, At=c.pure("Actor:K2_GetActorLocation", target=model),
                            Angle=c.pure("Actor:K2_GetActorRotation", target=model)), "Lift")

    other, _, done = g.loop(g.get("Receivers"))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("PileOld"), NewItem=lift_of(g, other))
    g = g.fork(done, 400)
    g.run(ME + "LiftRugTop", target=g.item(g.get("PileReceiver"), p["Rug"]), Delta=p["Delta"])
    other, i, _ = g.loop(g.get("Receivers"))
    model = remote(g, other, "FurnitureActor")
    old = g.item(g.get("PileOld"), i)
    _, _, z = vector(g, g.pure("Actor:K2_GetActorLocation", target=model))
    rest = g.op("Add_DoubleDouble", A=g.op("Add_DoubleDouble", A=remote(g, other, "FloorZ"), B=remote(g, other, "FloorRest")), B=old)
    standing = g.op("Less_DoubleDouble", A=g.pure("KismetMathLibrary:Abs", A=g.op("Subtract_DoubleDouble", A=z, B=rest)), B=1.0)
    g.branch(both(g, remote(g, other, "OnRugs"), g.op("EqualEqual_IntInt", A=remote(g, other, "Anchor"), B=0), standing))
    rise = local_value(g, "Rise", pp.REAL, g.op("Subtract_DoubleDouble", A=lift_of(g, other), B=old))
    g.branch(g.op("Greater_DoubleDouble", A=g.pure("KismetMathLibrary:Abs", A=rise), B=0.01))
    g.run(ME + "RaisePiece", target=other, Rise=rise)

    render_pile(bp)


def render_pile(bp):
    """RenderPile(Row): every rug whose textile or Lugg row is Row shows the mesh its shown choices make. And PileOf."""
    from furniture_preview import both, either, negate
    g, p = pp.function(bp, "RenderPile", [("Row", pp.INT)])
    textile_row, k, _ = g.loop(g.get("PileTextile"))
    pile_row = g.item(g.get("PileRow"), k)
    g.branch(either(g, g.op("EqualEqual_IntInt", A=textile_row, B=p["Row"]), g.op("EqualEqual_IntInt", A=pile_row, B=p["Row"])))
    textile = g.item(g.get("FabricShown"), textile_row)
    tall_mesh = g.item(g.get("PileTall"), k)
    tall = local_value(g, "Tall", pp.BOOL, both(g, g.pure(K + "IsValid", Object=tall_mesh),
                                                    g.pure(S + "EqualEqual_StrStr", A=textile, B=g.item(g.get("PileTallChoice"), k))))
    long = local_value(g, "Long", pp.BOOL, both(g, negate(g, tall), g.pure(
        S + "EqualEqual_StrStr", A=g.item(g.get("FabricShown"), pile_row), B=LONG_CHOICE)))
    raised = either(g, tall, long)
    g.run("SceneComponent:SetVisibility", target=g.item(g.get("PileFlat"), k), bNewVisibility=negate(g, raised),
          bPropagateToChildren=False)
    shag = g.item(g.get("PileShag"), k)
    g.run("SceneComponent:SetVisibility", target=shag, bNewVisibility=long, bPropagateToChildren=False)
    worn = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("FabricMaterials"),
                     Key=network.join(g, [g.item(g.get("PileShagKeys"), k), "/", textile]))
    skipped = g.branch(pp.out(worn, "ReturnValue"))
    g.run("PrimitiveComponent:SetMaterial", target=shag, ElementIndex=0, Material=pp.out(worn, "Value"))
    rejoin(g, skipped)
    lift = g.op("SelectFloat", A=g.item(g.get("PileTallLift"), k), B=g.op("SelectFloat", A=g.get("PileHeight"), B=0.0, bPickA=long), bPickA=tall)
    delta = local_value(g, "Delta", pp.REAL, g.op("Subtract_DoubleDouble", A=lift, B=g.item(g.get("PileLift"), k)))
    skipped = g.branch(g.op("Greater_DoubleDouble", A=g.pure("KismetMathLibrary:Abs", A=delta), B=0.01))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("PileLift"), Index=k, Item=lift, bSizeToFit=False)
    g.run(ME + "ReliftRug", Rug=k, Delta=delta)
    rejoin(g, skipped)
    g.branch(g.pure(K + "IsValid", Object=tall_mesh))
    g.run("SceneComponent:SetVisibility", target=tall_mesh, bNewVisibility=tall, bPropagateToChildren=False)

    # PileOf(Row) -> the Lugg row of the rug whose textile row is Row, or -1
    g, p = pp.function(bp, "PileOf", [("Row", pp.INT)], [("Index", pp.INT)])
    found = local_value(g, "Found", pp.INT, -1)
    textile_row, k, done = g.loop(g.get("PileTextile"))
    g.branch(g.op("EqualEqual_IntInt", A=textile_row, B=p["Row"]))
    setter = g.at(g.g.add_set_local_variable_node("Found"))
    g.step(setter)
    pp.feed(setter, "Found", g.item(g.get("PileRow"), k))
    g.fork(done, 500).ret(Index=found)


def build(bp):
    build_pile(bp)
    g, p = pp.function(bp, "SetFabricOn", [("Index", pp.INT), ("Choice", pp.STRING)])
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FabricShown"), Index=p["Index"], Item=p["Choice"], bSizeToFit=True)
    g.run(ME + "RenderPile", Row=p["Index"])
    g.run(ME + "ShowLoftRow", Row=p["Index"], Choice=p["Choice"])
    g.run(ME + "ShowShapeRow", Row=p["Index"], Choice=p["Choice"])  # #3496
    owners = g.get("FabricSlotOf")
    owner, slot, _ = g.loop(owners)
    g.branch(g.op("EqualEqual_IntInt", A=owner, B=p["Index"]))
    visible = g.item(g.get("FabricSlotMeshes"), slot)
    g.branch(g.pure(K + "IsValid", Object=visible))
    key = network.join(g, [g.item(g.get("FabricSlotKeys"), slot), "/", p["Choice"]])
    matches = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("FabricMaterials"), Key=key)
    g.branch(pp.out(matches, "ReturnValue"))
    g.run("PrimitiveComponent:SetMaterial", target=visible, ElementIndex=g.item(g.get("FabricSlotElements"), slot),
          Material=pp.out(matches, "Value"))

    import furniture_configure
    furniture_configure.accepted(bp)  # #3496

    g, p = pp.function(bp, "SetFabric", [("Choice", pp.STRING)])
    g.run(ME + "SetFabricOn", Index=g.get("FabricIndex"), Choice=p["Choice"])

    g, _ = pp.function(bp, "CancelFabric")
    g.branch(g.op("Not_PreBool", A=network.empty(g, g.get("FabricPreview"))))
    g.set("FabricPreview", "")
    saved = g.get("FabricChoice")
    original = g.op("SelectString", A="original", B=saved, bPickA=network.empty(g, saved))
    g.run(ME + "SetFabric", Choice=original)

    g, _ = pp.function(bp, "ConfirmFabric")
    choice = g.get("FabricPreview")
    g.branch(g.op("Not_PreBool", A=network.empty(g, choice)))
    g.branch(pp.out(g.node_of(ME + "PermitLoft", Row=g.get("FabricIndex"), Choice=choice), "Allowed"))
    base = g.pure(S + "Conv_Int64ToString", InInt=g.get("FabricBase"))
    command = network.join(g, [g.get("FabricId"), g.get("FabricSurface"), choice, base], "\t")
    g.run(ME + "SendEdit", Verb="material", Argument=command)

    # The surface whose own part the furniture ray hit, else the first rug whose mesh box holds the aimed floor point,
    # else -1.
    g, p = pp.function(bp, "FabricAt", [("Point", pp.VEC), ("Actor", ACTOR)], [("Index", pp.INT)])
    found = local_value(g, "Found", pp.INT, -1)
    hit = g.branch(g.pure(K + "IsValid", Object=p["Actor"]))
    part, slot, parts_done = g.loop(g.get("FabricSlotMeshes"))
    g.branch(g.op("Less_IntInt", A=found, B=0))
    g.branch(g.pure(K + "IsValid", Object=part))
    g.branch(g.op("EqualEqual_ObjectObject", A=g.pure("ActorComponent:GetOwner", target=part), B=p["Actor"]))
    setter = g.at(g.g.add_set_local_variable_node("Found"))
    g.step(setter)
    pp.feed(setter, "Found", g.item(g.get("FabricSlotOf"), slot))
    # #2860: a curtain's cloth has no collision; the ray hits the pick box its window covering's E uses
    picks = g.fork(parts_done, 500)
    pick, row, picks_done = picks.loop(picks.get("FabricAimActors"))
    picks.branch(picks.op("Less_IntInt", A=found, B=0))
    picks.branch(picks.op("EqualEqual_ObjectObject", A=pick, B=p["Actor"]))
    setter = picks.at(picks.g.add_set_local_variable_node("Found"))
    picks.step(setter)
    pp.feed(setter, "Found", picks.item(picks.get("FabricAimOf"), row))
    rugs = picks.fork(picks_done, 700)
    matched = rugs.branch(rugs.op("Less_IntInt", A=found, B=0))
    rugs.fork(matched, 900).ret(Index=found)
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    rugs.step(merge)
    pp.link(hit, pp.inp(merge, "execute"))
    g = rugs
    mesh, index, done = g.loop(g.get("FabricMeshes"))
    g.branch(g.op("Less_IntInt", A=found, B=0))
    g.branch(g.pure(K + "IsValid", Object=mesh))
    frame = g.pure("SceneComponent:K2_GetComponentToWorld", target=mesh)
    local = g.op("InverseTransformLocation", T=frame, Location=p["Point"])
    low = g.op("Subtract_VectorVector", A=g.item(g.get("FabricLow"), index), B=f"0,0,{SLACK_CM}")
    high = g.op("Add_VectorVector", A=g.item(g.get("FabricHigh"), index), B=f"0,0,{SLACK_CM}")
    # The mesh box is in the component's unscaled space; the slack is a guess that covers the floor under the rug.
    point, lo, hi = (g.call("KismetMathLibrary:BreakVector") for _ in range(3))
    for node, source in ((point, local), (lo, low), (hi, high)):
        pp.feed(node, "InVec", source)
    inside = None
    for axis in "XYZ":
        within = g.op("InRange_FloatFloat", Value=pp.out(point, axis), Min=pp.out(lo, axis), Max=pp.out(hi, axis))
        inside = within if inside is None else g.op("BooleanAND", A=inside, B=within)
    g.branch(inside)
    setter = g.at(g.g.add_set_local_variable_node("Found"))
    g.step(setter)
    pp.feed(setter, "Found", index)
    g.fork(done, 900).ret(Index=found)

    # The surface row of an id and surface name, or -1 (a piece can own several surfaces: the sofa's cushions).
    g, p = pp.function(bp, "FabricRow", [("Id", pp.STRING), ("Surface", pp.STRING)], [("Index", pp.INT)])
    found = local_value(g, "Found", pp.INT, -1)
    item, index, done = g.loop(g.get("FabricIds"))
    g.branch(g.op("Less_IntInt", A=found, B=0))
    g.branch(string_eq(g, item, p["Id"]))
    g.branch(string_eq(g, g.item(g.get("FabricSurfaces"), index), p["Surface"]))
    setter = g.at(g.g.add_set_local_variable_node("Found"))
    g.step(setter)
    pp.feed(setter, "Found", index)
    g.fork(done, 500).ret(Index=found)

    g, p = pp.function(bp, "SelectFabric", [("Input", pp.STRING)])
    g.branch(network.empty(g, g.get("EditToken")))
    available = g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length",
                                                           TargetArray=g.get("FabricMeshes")), B=0))
    g.fork(available, 360).run(ME + "Notice", Text="Valen är inte tillgängliga.")
    known = g.branch(g.get("FabricKnown"))
    g.fork(known, 580).run(ME + "Notice", Text="Väntar på det gemensamma valet.")
    worn = g.run(ME + "Aim", IgnoreFurniture=False)
    ray = g.run(ME + "Aim", IgnoreFurniture=True)
    hit = g.node_of(ME + "FabricAt", Point=pp.out(ray, "Point"), Actor=pp.out(worn, "HitActor"))
    surface = g.node_of(ME + "LoftTarget", Argument=p["Input"], HitPart=pp.out(worn, "HitActor"), Fallback=pp.out(hit, "Index"))
    target = local_value(g, "Target", pp.INT, pp.out(surface, "Row"))
    in_view = g.op("BooleanAND", A=g.op("BooleanOR", A=pp.out(ray, "Hit"), B=pp.out(worn, "Hit")),
                   B=g.op("GreaterEqual_IntInt", A=target, B=0))
    away = g.branch(in_view)
    g.fork(away, 810).run(ME + "Notice", Text="Sikta på sängen, mattan, gardinen eller möbelns tyg.")
    catalogue = g.item(g.get("FabricCatalogues"), target)
    arg = g.pure(S + "ToLower", SourceString=g.pure(S + "Trim", SourceString=p["Input"]))
    lookup = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("FabricAliases"),
                       Key=network.join(g, [catalogue, "|", arg]))
    # #2860: a Lugg choice named on a rug goes to that rug's own Lugg surface (the web's surface picker)
    pile = g.run(ME + "PileOf", Row=target)
    piled = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("FabricAliases"), Key=network.join(g, ["lugg|", arg]))
    to_pile = local_value(g, "ToPile", pp.BOOL, g.op("BooleanAND", A=g.op("Not_PreBool", A=pp.out(lookup, "ReturnValue")), B=g.op(
        "BooleanAND", A=g.op("GreaterEqual_IntInt", A=pp.out(pile, "Index"), B=0), B=pp.out(piled, "ReturnValue"))))
    picked = local_value(g, "Picked", pp.STRING, g.op("SelectString", A=pp.out(piled, "Value"), B=pp.out(lookup, "Value"),
                                                       bPickA=to_pile))
    found = g.branch(g.op("BooleanOR", A=pp.out(lookup, "ReturnValue"), B=to_pile))
    choices = g.fork(found, 1060)
    labels = choices.node_of("BlueprintMapLibrary:Map_Find", TargetMap=choices.get("FabricLabelSets"), Key=catalogue)
    caption = choices.op("SelectString", A="Sängval", B="Tygval", bPickA=string_eq(choices, catalogue, "säng"))
    choices.run(ME + "Notice", Text=network.join(choices, [caption, pp.out(labels, "Value")], " · "))
    # (switched before the test below, so a textile preview on the same rug is cancelled as another surface's)
    skipped = g.branch(to_pile)
    setter = g.at(g.g.add_set_local_variable_node("Target"))
    g.step(setter)
    pp.feed(setter, "Target", pp.out(pile, "Index"))
    rejoin(g, skipped)
    # Another surface's unsaved preview goes back to its accepted choice first (src/rearrange.js beginMaterial cancels).
    other = g.op("NotEqual_IntInt", A=target, B=g.get("FabricIndex"))
    switch = g.op("BooleanAND", A=other, B=g.op("Not_PreBool", A=network.empty(g, g.get("FabricPreview"))))
    leave = g.branch(g.op("Not_PreBool", A=switch))
    restore = g.fork(leave, 1300)
    restore.run(ME + "CancelFabric")
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(restore.exec, pp.inp(merge, "execute"))
    g.branch(pp.out(g.node_of(ME + "PermitLoft", Row=target, Choice=picked), "Allowed"))
    g.set("FabricIndex", target)
    g.set("FabricId", g.item(g.get("FabricIds"), target))
    g.set("FabricSurface", g.item(g.get("FabricSurfaces"), target))
    g.set("FabricActor", g.pure("ActorComponent:GetOwner", target=g.item(g.get("FabricMeshes"), target)))
    g.set("FabricChoice", g.item(g.get("FabricChoices"), target))
    g.set("FabricRevision", g.item(g.get("FabricRevisions"), target))
    already = g.branch(network.empty(g, g.get("FabricPreview")))
    g.run(ME + "CancelPreview")
    g.set("FabricBase", g.get("FabricRevision"))
    # Keep the surface revision while switching between swatches in one preview.
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(already, pp.inp(merge, "execute"))
    g.set("FabricPreview", picked)
    g.run(ME + "SetFabric", Choice=g.get("FabricPreview"))
    g.run(ME + "Notice", Text="Valet visas lokalt. E sparar det.")

    g, p = pp.function(bp, "ApplyFabricPacket", [("Packet", pp.STRING)])
    lines = local_value(g, "Lines", pp.array(pp.STRING), split(g, p["Packet"], "\n"))
    g.branch(string_eq(g, g.item(lines, 0), "1"))
    g.set("FabricKnown", True)
    line, _, _ = g.loop(lines)
    entries = local_value(g, "Entries", pp.array(pp.STRING), split(g, line, "\t"))
    # #3496: a form of a piece, before the choice that shows it (furniture_shape.py)
    other = g.branch(string_eq(g, g.item(entries, 0), "shape"))
    g.run(ME + "KeepShape", Line=line)
    g = g.fork(other, 300)
    g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=entries), B=4))
    lookup = g.node_of(ME + "FabricRow", Id=g.item(entries, 0), Surface=g.item(entries, 1))
    row = local_value(g, "Row", pp.INT, pp.out(lookup, "Index"))
    g.branch(g.op("GreaterEqual_IntInt", A=row, B=0))
    rev = local_value(g, "Edited", I64, g.pure(S + "Conv_StringToInt64", InString=g.item(entries, 3)))
    # An older surface revision never replaces a newer one (cloudflare/layout.js keeps one revision per surface).
    g.branch(g.op("Greater_Int64Int64", A=rev, B=g.item(g.get("FabricRevisions"), row)))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FabricChoices"), Index=row, Item=g.item(entries, 2),
          bSizeToFit=False)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FabricRevisions"), Index=row, Item=rev, bSizeToFit=False)
    active = g.branch(g.op("EqualEqual_IntInt", A=row, B=g.get("FabricIndex")))
    g.set("FabricChoice", g.item(entries, 2))
    g.set("FabricRevision", rev)
    g.branch(network.empty(g, g.get("FabricPreview")))
    g.run(ME + "ShowAccepted", Index=row, Choice=g.item(entries, 2))
    g.fork(active, 1500).run(ME + "ShowAccepted", Index=row, Choice=g.item(entries, 2))

    # #2885: a game started without the launcher's snapshot shows the last accepted choices first (src/rearrange.js
    # applies its cache before the first /furniture answer); a newer surface revision from the bridge replaces them.
    g, _ = pp.function(bp, "RestoreFabricCache")
    g.branch(g.op("Not_PreBool", A=g.get("FabricCacheRead")))
    g.set("FabricCacheRead", True)
    cached = g.node_of(SAVE_LIBRARY + "GetSetting", Key=CACHE_KEY)
    g.branch(pp.out(cached, "Found"))
    g.run(ME + "ApplyFabricPacket", Packet=pp.out(cached, "Value"))

    # #2860: once, the patio's slots: every element of the tagged node's meshes that shows the slot's imported material;
    # each found surface then shows its accepted choice (the cache or the bridge may have come first)
    g, _ = pp.function(bp, "ResolveFabricLate")
    g.branch(g.op("Not_PreBool", A=g.get("FabricLateDone")))
    g.set("FabricLateDone", True)
    tag, late, done = g.loop(g.get("FabricLateTags"))
    actor, _, _ = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag))
    found, _, _ = g.loop(g.pure("Actor:K2_GetComponentsByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent"))
    mesh = g.cast(found, ["CastToStaticMeshComponent", "CastToActorComponent"], u.ActorComponent.static_class(),
                  u.StaticMeshComponent.static_class())
    element, _ = g.count(0, g.op("Subtract_IntInt", A=g.pure("PrimitiveComponent:GetNumMaterials", target=mesh), B=1))
    g.branch(g.op("EqualEqual_ObjectObject", A=g.pure("PrimitiveComponent:GetMaterial", target=mesh, ElementIndex=element),
                  B=g.item(g.get("FabricLateMaterials"), late)))
    of = g.item(g.get("FabricLateOf"), late)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FabricSlotMeshes"), NewItem=mesh)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FabricSlotElements"), NewItem=element)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FabricSlotOf"), NewItem=of)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FabricSlotKeys"), NewItem=g.item(g.get("FabricLateKeys"), late))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FabricMeshes"), Index=of, Item=mesh, bSizeToFit=False)
    g = g.fork(done, 900)
    of, _, _ = g.loop(g.get("FabricLateOf"))
    g.run(ME + "SetFabricOn", Index=of, Choice=g.item(g.get("FabricChoices"), of))

    g, _ = pp.function(bp, "SyncFabric")
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("FabricMeshes")), B=0))
    g.branch(g.get("LayoutCacheRead"))
    i, _, done = g.loop(g.get("LoftPieces"))
    g.run(ME + "RetryLoft", target=g.item(g.get("Receivers"), i))
    g = g.fork(done, 400)
    i, _, done = g.loop(g.get("ShapePieces"))
    g.run(ME + "RetryShape", target=g.item(g.get("Receivers"), i))
    g = g.fork(done, 560)
    g.run(ME + "ResolveFabricLate")
    g.run(ME + "RestoreFabricCache")
    transport = connection(g)
    g.branch(g.pure(K + "IsValid", Object=transport))
    session = g.get("SessionPath", pp.class_path(network.COMPONENT), transport)
    g.branch(g.op("Not_PreBool", A=network.empty(g, session)))
    path = network.join(g, [session, "/furniture-materials.csv"])
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    table = g.get("LayoutTable")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=path))
    g.run(ME + "ApplyFabricPacket", Packet=g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet"))
