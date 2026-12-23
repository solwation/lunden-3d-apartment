"""#2898: shared room rubbish bags in BP_LundenWaste (reads launcher waste-bag / waste-move / waste-reply rows,
reserves the hand while awaiting ack, sends shared wm take/put/drop requests with version & tag, and applies
moves and daily task credit once on matching ok). Separate from local bag slots and saves."""
import unreal as u

import player_parts as pp
from build_network import join
from build_network_peers import local_value, split, string_eq

ROOM_PATH = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
ROOM = pp.class_path(ROOM_PATH)
HAND_PATH = "/Game/Lunden/Player/BPC_LundenHand"
HAND = pp.class_path(HAND_PATH)
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
ACTOR = pp.BP.get_object_reference_type(u.Actor)
STATIC_MESH_COMP = pp.BP.get_object_reference_type(u.StaticMeshComponent)
STATIC_MESH = pp.BP.get_object_reference_type(u.StaticMesh)
MATERIAL = pp.BP.get_object_reference_type(u.MaterialInterface)
MOVE_TIMEOUT_SECONDS = 5.0
BAG_BODY_Z = 13.5  # src/lifemodels.js rubbishBag body.position.y = 0.135 m
BAG_NECK_Z = 29.0  # src/lifemodels.js rubbishBag neck.position.y = 0.29 m

VARIABLES = {
    "SharedBagMaterials": pp.array(MATERIAL),
    "SharedBagBodyScale": pp.VEC,
    "SharedBagHeldLocation": pp.VEC,
    "SharedBagHeldRotation": pp.ROT,
    "SharedBagSphereMesh": STATIC_MESH,
    "SharedBagCylinderMesh": STATIC_MESH,
    "SharedBagIds": pp.array(pp.STRING),
    "SharedBagSorts": pp.array(pp.INT),
    "SharedBagAmounts": pp.array(pp.REAL),
    "SharedBagActors": pp.array(ACTOR),
    "SharedBagBodies": pp.array(STATIC_MESH_COMP),
    "SharedBagNecks": pp.array(STATIC_MESH_COMP),
    "SharedBagSeen": pp.array(pp.BOOL),
    "SharedBagMoveVersions": pp.BP.get_map_type(pp.STRING, pp.STRING),
    "SharedBagCount": pp.INT,
    "SharedHeldBagId": pp.STRING,
    "SharedHeldSort": pp.INT,
    "SharedHeldAmount": pp.REAL,
    "SharedHandReserved": pp.BOOL,
    "SharedMoveTag": pp.INT,
    "SharedMovePending": pp.BOOL,
    "SharedMoveAction": pp.STRING,
    "SharedMoveBagId": pp.STRING,
    "SharedMoveDropSort": pp.INT,
    "SharedMoveBin": pp.INT,
    "SharedMoveHeldActor": ACTOR,
    "SharedMoveAmount": pp.REAL,
    "SharedMoveSentAt": pp.REAL,
    "SharedCreditedTag": pp.INT,
    "SharedLastReplyTag": pp.INT,
    "SharedLastReplyStatus": pp.STRING,
    "SharedLastSent": pp.STRING,
}

FUNCTIONS = (
    "EnsureSharedBagSlot",
    "ApplySharedReply",
    "ApplySharedBags",
    "CheckSharedMoveTimeout",
    "WantsSharedUse",
    "SendSharedBagMove",
    "SendSharedBinAction",
    "UseSharedBag",
)


def merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def put(g, array, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def at(g, array, index):
    return g.item(g.get(array), index)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def defaults(d, spec, materials, rotator):
    bag = spec["bag"]
    bx, by, bz = bag["bodyCm"]
    hx, hy, hz = bag["held"]["location"]
    d.set_editor_property("SharedBagMaterials", materials)
    d.set_editor_property("SharedBagBodyScale", u.Vector(bx / 100.0, by / 100.0, bz / 100.0))
    d.set_editor_property("SharedBagHeldLocation", u.Vector(hx, hy, hz - BAG_BODY_Z))
    d.set_editor_property("SharedBagHeldRotation", rotator(bag["held"]["axes"]))
    d.set_editor_property("SharedBagSphereMesh", u.load_asset("/Engine/BasicShapes/Sphere.Sphere"))
    d.set_editor_property("SharedBagCylinderMesh", u.load_asset("/Engine/BasicShapes/Cylinder.Cylinder"))
    d.set_editor_property("SharedHeldSort", -1)
    d.set_editor_property("SharedMoveDropSort", -1)
    d.set_editor_property("SharedMoveBin", -1)


def build_functions(bp, me):
    # EnsureSharedBagSlot(Id) -> Slot: reuse existing slot for Id, else reuse a free slot, else spawn a new visual actor.
    g, p = pp.function(bp, "EnsureSharedBagSlot", [("Id", pp.STRING)], [("Slot", pp.INT)])
    existing = local_value(g, "Existing", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("SharedBagIds"), ItemToFind=p["Id"]))
    not_found = g.branch(g.op("GreaterEqual_IntInt", A=existing, B=0))
    g.ret(Slot=existing)
    g = g.fork(not_found, 350)
    free_slot = local_value(g, "FreeSlot", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("SharedBagIds"), ItemToFind=""))
    no_free = g.branch(g.op("GreaterEqual_IntInt", A=free_slot, B=0))
    put(g, "SharedBagIds", free_slot, p["Id"])
    g.ret(Slot=free_slot)
    g = g.fork(no_free, 700)
    action = next(str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = g.named(action)
    pp.feed(spawn, "Class", "/Script/Engine.Actor")
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    actor = local_value(g, "BagActor", ACTOR, pp.out(spawn, "ReturnValue"))
    # Root SceneComponent at bag base (floor level, matching src/lifemodels.js rubbishBag origin).
    add_root = g.node_of("Actor:AddComponentByClass", target=actor, Class="/Script/Engine.SceneComponent",
                         bManualAttachment=False, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
    root = g.cast(pp.out(add_root, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.SceneComponent.static_class())
    g.run("SceneComponent:SetMobility", target=root, NewMobility="Movable")
    # Body sphere (visual + Visibility ray target).
    add_body = g.node_of("Actor:AddComponentByClass", target=actor, Class="/Script/Engine.StaticMeshComponent",
                         bManualAttachment=False,
                         RelativeTransform=g.op("MakeTransform", Location=f"0,0,{BAG_BODY_Z}", Scale=g.get("SharedBagBodyScale")))
    body = local_value(g, "BodyComp", STATIC_MESH_COMP,
                       g.cast(pp.out(add_body, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class()))
    g.run("SceneComponent:SetMobility", target=body, NewMobility="Movable")
    g.run("StaticMeshComponent:SetStaticMesh", target=body, NewMesh=g.get("SharedBagSphereMesh"))
    g.run("PrimitiveComponent:SetCollisionEnabled", target=body, NewType="QueryOnly")
    g.run("PrimitiveComponent:SetCollisionResponseToAllChannels", target=body, NewResponse="ECR_Ignore")
    g.run("PrimitiveComponent:SetCollisionResponseToChannel", target=body, Channel="ECC_Visibility", NewResponse="ECR_Block")
    # Neck cylinder (visual only).
    add_neck = g.node_of("Actor:AddComponentByClass", target=actor, Class="/Script/Engine.StaticMeshComponent",
                         bManualAttachment=False,
                         RelativeTransform=g.op("MakeTransform", Location=f"0,0,{BAG_NECK_Z}", Scale="0.07,0.07,0.06"))
    neck = local_value(g, "NeckComp", STATIC_MESH_COMP,
                       g.cast(pp.out(add_neck, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class()))
    g.run("SceneComponent:SetMobility", target=neck, NewMobility="Movable")
    g.run("StaticMeshComponent:SetStaticMesh", target=neck, NewMesh=g.get("SharedBagCylinderMesh"))
    g.run("PrimitiveComponent:SetCollisionEnabled", target=neck, NewType="NoCollision")
    g.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", target=actor, bNewActorEnableCollision=False)
    slot = local_value(g, "NewSlot", pp.INT, g.pure(A + "Array_Length", TargetArray=g.get("SharedBagIds")))
    g.run(A + "Array_Add", TargetArray=g.get("SharedBagIds"), NewItem=p["Id"])
    g.run(A + "Array_Add", TargetArray=g.get("SharedBagSorts"), NewItem=0)
    g.run(A + "Array_Add", TargetArray=g.get("SharedBagAmounts"), NewItem=0.0)
    g.run(A + "Array_Add", TargetArray=g.get("SharedBagActors"), NewItem=actor)
    g.run(A + "Array_Add", TargetArray=g.get("SharedBagBodies"), NewItem=body)
    g.run(A + "Array_Add", TargetArray=g.get("SharedBagNecks"), NewItem=neck)
    g.run(A + "Array_Add", TargetArray=g.get("SharedBagSeen"), NewItem=False)
    g.ret(Slot=slot)

    # ApplySharedReply(Tag, Status): resolve a pending shared bag move or bin action once its matching terminal waste-reply arrives.
    g, p = pp.function(bp, "ApplySharedReply", [("Tag", pp.INT), ("Status", pp.STRING)])
    g.set("SharedLastReplyTag", p["Tag"])
    g.set("SharedLastReplyStatus", p["Status"])
    g.branch(both(g, g.get("SharedMovePending"), g.op("EqualEqual_IntInt", A=p["Tag"], B=g.get("SharedMoveTag"))))
    g.branch(g.op("Not_PreBool", A=string_eq(g, p["Status"], "pending")))
    action_done = local_value(g, "DoneAction", pp.STRING, g.get("SharedMoveAction"))
    drop_done = local_value(g, "DoneDropSort", pp.INT, g.get("SharedMoveDropSort"))
    bin_done = local_value(g, "DoneBin", pp.INT, g.get("SharedMoveBin"))
    held_done = local_value(g, "DoneHeld", ACTOR, g.get("SharedMoveHeldActor"))
    g.set("SharedMovePending", False)
    g.set("SharedMoveAction", "")
    g.set("SharedMoveBagId", "")
    g.set("SharedMoveDropSort", -1)
    g.set("SharedMoveBin", -1)
    not_ok = g.branch(string_eq(g, p["Status"], "ok"))
    # Confirmed ok: credit each confirmed tag at most once across drop / tie / newbag / sort.
    already_credited = g.branch(g.op("NotEqual_IntInt", A=g.get("SharedCreditedTag"), B=p["Tag"]))
    del already_credited

    def play_bin_rustle(flow, y_merge):
        flow.set("Rustles", flow.op("Add_IntInt", A=flow.get("Rustles"), B=1))
        bad_bin = flow.branch(both(flow, flow.op("GreaterEqual_IntInt", A=bin_done, B=0),
                                   flow.op("Less_IntInt", A=bin_done, B=3)))
        flow.run(G + "PlaySoundAtLocation", Sound=flow.get("RustleSound"),
                 Location=flow.pure("Actor:K2_GetActorLocation", target=at(flow, "BinBoxes", bin_done)))
        return merge(flow, [flow.exec, bad_bin], y_merge)

    not_drop = g.branch(string_eq(g, action_done, "drop"))
    g.set("SharedCreditedTag", p["Tag"])
    g.set("OutAmount", g.get("SharedMoveAmount"))
    g.set("RubbishOut", g.op("Add_IntInt", A=g.get("RubbishOut"), B=1))
    g.run(me + "CountStat", Key="rubbishOut", Amount=1)
    g.set("Lids", g.op("Add_IntInt", A=g.get("Lids"), B=1))
    bad_sort = g.branch(both(g, g.op("GreaterEqual_IntInt", A=drop_done, B=0), g.op("Less_IntInt", A=drop_done, B=3)))
    put(g, "LidT", drop_done, 1.0)
    g.run(G + "PlaySoundAtLocation", Sound=g.get("LidSound"),
          Location=g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=at(g, "DropBoxes", drop_done)), B="0,0,50"))
    g = merge(g, [g.exec, bad_sort], 260)
    g.run(me + "RubbishGoal")

    # Confirmed tie: increment Ties and play rustle sound at the bin.
    t_ok = g.fork(not_drop, 420)
    not_tie = t_ok.branch(string_eq(t_ok, action_done, "tie"))
    t_ok.set("SharedCreditedTag", p["Tag"])
    t_ok.set("Ties", t_ok.op("Add_IntInt", A=t_ok.get("Ties"), B=1))
    play_bin_rustle(t_ok, 490)

    # Confirmed newbag: increment NewBags and play rustle sound at the bin.
    nb_ok = t_ok.fork(not_tie, 580)
    not_nb = nb_ok.branch(string_eq(nb_ok, action_done, "newbag"))
    nb_ok.set("SharedCreditedTag", p["Tag"])
    nb_ok.set("NewBags", nb_ok.op("Add_IntInt", A=nb_ok.get("NewBags"), B=1))
    play_bin_rustle(nb_ok, 650)

    # Confirmed sort: increment Throws, record LastThrown (for BP_LundenDrinks milk carton), play rustle, and release held item home.
    s_ok = nb_ok.fork(not_nb, 740)
    not_sort = s_ok.branch(string_eq(s_ok, action_done, "sort"))
    del not_sort
    s_ok.set("SharedCreditedTag", p["Tag"])
    s_ok.set("Throws", s_ok.op("Add_IntInt", A=s_ok.get("Throws"), B=1))
    s_ok.set("LastThrown", held_done)
    s_ok = play_bin_rustle(s_ok, 810)
    hand = s_ok.pure("Actor:GetComponentByClass", target=s_ok.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    s_ok.branch(valid(s_ok, hand))
    typed = pp.cast_component(s_ok, hand, HAND_PATH)
    held_idx = local_value(s_ok, "HeldIdx", pp.INT, s_ok.get("Held", HAND, typed))
    s_ok.branch(both(s_ok, s_ok.op("GreaterEqual_IntInt", A=held_idx, B=0),
                     s_ok.op("EqualEqual_ObjectObject", A=s_ok.get("HeldActor", HAND, typed), B=held_done)))
    s_ok.run(HAND + ":Release", typed,
             Location=s_ok.item(s_ok.get("HomeLocation", HAND, typed), held_idx),
             Rotation=s_ok.item(s_ok.get("HomeRotation", HAND, typed), held_idx), Returned=True)

    # Denied or timed out: show refusal notice without crediting drop-off, ties, throws or releasing held items.
    d = g.fork(not_ok, 1020)
    is_bin = local_value(d, "WasBinAction", pp.BOOL,
                         both(d, d.op("GreaterEqual_IntInt", A=bin_done, B=0), d.op("Less_IntInt", A=bin_done, B=3)))
    miss_stale = d.branch(string_eq(d, p["Status"], "stale"))
    d.run(me + "Refuse", Text=d.op("SelectString", A="Kärlet hann ändras", B="Påsen hann flyttas", bPickA=is_bin))
    d = d.fork(miss_stale, 1140)
    miss_held = d.branch(string_eq(d, p["Status"], "held"))
    d.run(me + "Refuse", Text="Någon annan håller redan påsen")
    d = d.fork(miss_held, 1260)
    miss_full = d.branch(string_eq(d, p["Status"], "full"))
    sort_full = miss_full_ok = d.branch(both(d, string_eq(d, action_done, "sort"), is_bin))
    del miss_full_ok
    d.run(me + "Refuse", Text=at(d, "FullTexts", bin_done))
    d.fork(sort_full, 1340).run(me + "Refuse", Text="Lägg ifrån dig det du håller först")
    d = d.fork(miss_full, 1440)
    miss_bad = d.branch(string_eq(d, p["Status"], "bad"))
    d.run(me + "Refuse", Text=d.op("SelectString", A="Det går inte i det här kärlet", B="Fel kärl för den här påsen", bPickA=is_bin))
    d = d.fork(miss_bad, 1560)
    miss_slow = d.branch(string_eq(d, p["Status"], "slow"))
    d.run(me + "Refuse", Text="Vänta ett ögonblick")
    d = d.fork(miss_slow, 1680)
    miss_timeout = d.branch(string_eq(d, p["Status"], "timeout"))
    d.run(me + "Refuse", Text="Inget svar från det delade rummet")
    d = d.fork(miss_timeout, 1800)
    d.run(me + "Refuse", Text=d.op("SelectString", A="Kunde inte ändra det delade kärlet", B="Kunde inte flytta den delade påsen", bPickA=is_bin))

    # ApplySharedBags(Packet): reconcile visual shared bag actors, move versions, pending replies and hand reservation.
    g, p = pp.function(bp, "ApplySharedBags", [("Packet", pp.STRING)])
    g.run(MAP + "Map_Clear", TargetMap=g.get("SharedBagMoveVersions"))
    g.set("SharedHeldBagId", "")
    g.set("SharedHeldSort", -1)
    g.set("SharedHeldAmount", 0.0)
    g.set("SharedBagCount", 0)
    _, clear_i, clear_done = g.loop(g.get("SharedBagSeen"))
    put(g, "SharedBagSeen", clear_i, False)
    g = g.fork(clear_done, 250)
    non_empty = g.branch(string_eq(g, p["Packet"], ""))
    # Offline / session switch / disconnect: clear pending move, hide all shared bags, unreserve hand.
    g.set("SharedMovePending", False)
    g.set("SharedMoveAction", "")
    g.set("SharedMoveBagId", "")
    g.set("SharedMoveDropSort", -1)
    g.set("SharedMoveBin", -1)
    g.set("SharedHandReserved", False)
    actor_off, off_i, _ = g.loop(g.get("SharedBagActors"))
    put(g, "SharedBagIds", off_i, "")
    g.branch(valid(g, actor_off))
    g.run("Actor:K2_DetachFromActor", target=actor_off, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:SetActorHiddenInGame", target=actor_off, bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", target=actor_off, bNewActorEnableCollision=False)

    # Active packet: strip CR (Windows CSV line endings) and parse waste-move, waste-reply, waste-bag rows.
    g = g.fork(non_empty, 650)
    clean_packet = g.pure(S + "Replace", SourceString=p["Packet"], From="\r", To="")
    rows = local_value(g, "BagRows", pp.array(pp.STRING), split(g, clean_packet, "\n"))
    row, _, done = g.loop(rows)
    fields = local_value(g, "BagFields", pp.array(pp.STRING), split(g, row, "\t"))
    count = local_value(g, "BagFieldCount", pp.INT, g.pure(A + "Array_Length", TargetArray=fields))
    g.branch(g.op("GreaterEqual_IntInt", A=count, B=3))
    kind = local_value(g, "RowKind", pp.STRING, g.item(fields, 0))
    # 1) waste-move\t<id>\t<version>
    not_move = g.branch(both(g, string_eq(g, kind, "waste-move"), g.op("EqualEqual_IntInt", A=count, B=3)))
    g.run(MAP + "Map_Add", TargetMap=g.get("SharedBagMoveVersions"), Key=g.item(fields, 1), Value=g.item(fields, 2))
    # 2) waste-reply\t<tag>\t<status>
    r = g.fork(not_move, 950)
    not_reply = r.branch(both(r, string_eq(r, kind, "waste-reply"), r.op("EqualEqual_IntInt", A=count, B=3)))
    r.run(me + "ApplySharedReply", Tag=r.pure(S + "Conv_StringToInt", InString=r.item(fields, 1)), Status=r.item(fields, 2))
    # 3) waste-bag\t<id>\t<sort>\t<amount>\t<food>\t<pkg>\t<rest>\t<loc>[...]
    b = r.fork(not_reply, 1250)
    b.branch(both(b, string_eq(b, kind, "waste-bag"),
                  b.op("BooleanOR", A=b.op("EqualEqual_IntInt", A=count, B=8), B=b.op("EqualEqual_IntInt", A=count, B=12))))
    bag_id = local_value(b, "BagId", pp.STRING, b.item(fields, 1))
    sort = local_value(b, "BagSort", pp.INT, b.pure(S + "Conv_StringToInt", InString=b.item(fields, 2)))
    amount = local_value(b, "BagAmt", pp.REAL, b.pure(S + "Conv_StringToDouble", InString=b.item(fields, 3)))
    b.branch(both(b, b.op("GreaterEqual_IntInt", A=sort, B=0), b.op("Less_IntInt", A=sort, B=3),
                  b.op("Greater_DoubleDouble", A=amount, B=0)))
    slot = local_value(b, "Slot", pp.INT, pp.out(b.run(me + "EnsureSharedBagSlot", Id=bag_id), "Slot"))
    put(b, "SharedBagSeen", slot, True)
    put(b, "SharedBagSorts", slot, sort)
    put(b, "SharedBagAmounts", slot, amount)
    b.set("SharedBagCount", b.op("Add_IntInt", A=b.get("SharedBagCount"), B=1))
    mat = at(b, "SharedBagMaterials", sort)
    b.run("PrimitiveComponent:SetMaterial", target=at(b, "SharedBagBodies", slot), ElementIndex=0, Material=mat)
    b.run("PrimitiveComponent:SetMaterial", target=at(b, "SharedBagNecks", slot), ElementIndex=0, Material=mat)
    actor = local_value(b, "SlotActor", ACTOR, at(b, "SharedBagActors", slot))
    loc = local_value(b, "BagLoc", pp.STRING, b.item(fields, 7))
    # loc == "mine": attach to player camera
    not_mine = b.branch(string_eq(b, loc, "mine"))
    b.set("SharedHeldBagId", bag_id)
    b.set("SharedHeldSort", sort)
    b.set("SharedHeldAmount", amount)
    b.run("Actor:SetActorEnableCollision", target=actor, bNewActorEnableCollision=False)
    b.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=False)
    cam = b.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    b.branch(valid(b, cam))
    b.run("Actor:K2_AttachToActor", target=actor, ParentActor=cam, LocationRule="SnapToTarget",
          RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    b.run("Actor:K2_SetActorRelativeLocation", target=actor, NewRelativeLocation=b.get("SharedBagHeldLocation"),
          bSweep=False, bTeleport=True)
    b.run("Actor:K2_SetActorRelativeRotation", target=actor, NewRelativeRotation=b.get("SharedBagHeldRotation"),
          bSweep=False, bTeleport=True)
    # loc == "world" (12 fields): detach and place at (x, y, z, yaw)
    w = b.fork(not_mine, 1650)
    not_world = w.branch(both(w, string_eq(w, loc, "world"), w.op("EqualEqual_IntInt", A=count, B=12)))
    wx = w.pure(S + "Conv_StringToDouble", InString=w.item(fields, 8))
    wy = w.pure(S + "Conv_StringToDouble", InString=w.item(fields, 9))
    wz = w.pure(S + "Conv_StringToDouble", InString=w.item(fields, 10))
    wyaw = w.pure(S + "Conv_StringToDouble", InString=w.item(fields, 11))
    w.run("Actor:K2_DetachFromActor", target=actor, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    w.run("Actor:K2_SetActorLocationAndRotation", target=actor,
          NewLocation=w.op("MakeVector", X=wx, Y=wy, Z=wz),
          NewRotation=w.op("MakeRotator", Roll=0, Pitch=0, Yaw=wyaw), bSweep=False, bTeleport=True)
    w.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=False)
    w.run("Actor:SetActorEnableCollision", target=actor, bNewActorEnableCollision=True)
    # loc == "other": detach and hide
    o = w.fork(not_world, 2000)
    o.run("Actor:K2_DetachFromActor", target=actor, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    o.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=True)
    o.run("Actor:SetActorEnableCollision", target=actor, bNewActorEnableCollision=False)

    # After loop: hide removed bags and update SharedHandReserved.
    fin = g.fork(done, 2350)
    seen_flag, si, fin_done = fin.loop(fin.get("SharedBagSeen"))
    fin.branch(both(fin, fin.op("Not_PreBool", A=seen_flag),
                    fin.pure(S + "NotEqual_StrStr", A=at(fin, "SharedBagIds", si), B="")))
    put(fin, "SharedBagIds", si, "")
    gone_actor = at(fin, "SharedBagActors", si)
    fin.branch(valid(fin, gone_actor))
    fin.run("Actor:K2_DetachFromActor", target=gone_actor, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    fin.run("Actor:SetActorHiddenInGame", target=gone_actor, bNewHidden=True)
    fin.run("Actor:SetActorEnableCollision", target=gone_actor, bNewActorEnableCollision=False)
    end = fin.fork(fin_done, 2650)
    end.set("SharedHandReserved", end.op("BooleanOR", A=end.get("SharedMovePending"),
                                         B=end.pure(S + "NotEqual_StrStr", A=end.get("SharedHeldBagId"), B="")))

    # CheckSharedMoveTimeout(): local safety timeout (>5s) if launcher reconnects or drops a reply.
    g, _ = pp.function(bp, "CheckSharedMoveTimeout")
    g.branch(g.get("SharedMovePending"))
    elapsed = g.op("Subtract_DoubleDouble", A=g.pure(G + "GetRealTimeSeconds"), B=g.get("SharedMoveSentAt"))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=elapsed, B=MOVE_TIMEOUT_SECONDS))
    g.run(me + "ApplySharedReply", Tag=g.get("SharedMoveTag"), Status="timeout")
    g.set("SharedHandReserved", g.pure(S + "NotEqual_StrStr", A=g.get("SharedHeldBagId"), B=""))

    # WantsSharedUse(Hit) -> Wants: true while hand is reserved/holding a shared bag, or aiming at a shared world bag.
    g, p = pp.function(bp, "WantsSharedUse", [("Hit", ACTOR)], [("Wants", pp.BOOL)])
    not_loaded = g.branch(g.get("Loaded"))
    busy = g.branch(g.op("BooleanOR", A=g.get("SharedMovePending"),
                         B=g.pure(S + "NotEqual_StrStr", A=g.get("SharedHeldBagId"), B="")))
    g.ret(Wants=True)
    g = g.fork(busy, 350)
    no_hit = g.branch(valid(g, p["Hit"]))
    idx = local_value(g, "HitIdx", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("SharedBagActors"), ItemToFind=p["Hit"]))
    miss = g.branch(g.op("GreaterEqual_IntInt", A=idx, B=0))
    g.ret(Wants=g.pure(S + "NotEqual_StrStr", A=at(g, "SharedBagIds", idx), B=""))
    merge(g, [not_loaded, no_hit, miss], 750).ret(Wants=False)

    # SendSharedBagMove(Action, Id, Extra, DropSort, Amount) -> Sent:
    # Reserve the hand BEFORE sending `shared\twm\t<tag>\t<id>\t<version>\t<action><extra>`.
    g, p = pp.function(bp, "SendSharedBagMove",
                       [("Action", pp.STRING), ("Id", pp.STRING), ("Extra", pp.STRING),
                        ("DropSort", pp.INT), ("Amount", pp.REAL)],
                       [("Sent", pp.BOOL)])
    ver_find = g.node_of(MAP + "Map_Find", TargetMap=g.get("SharedBagMoveVersions"), Key=p["Id"])
    version = local_value(g, "Version", pp.STRING, pp.out(ver_find, "Value"))
    no_ver = g.branch(both(g, pp.out(ver_find, "ReturnValue"), g.pure(S + "NotEqual_StrStr", A=version, B="")))
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    no_pawn = g.branch(valid(g, pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=ROOM)
    no_room = g.branch(valid(g, found))
    room = pp.cast_component(g, found, ROOM_PATH)
    # Reserve hand first.
    g.set("SharedMoveTag", g.op("Add_IntInt", A=g.get("SharedMoveTag"), B=1))
    g.set("SharedMovePending", True)
    g.set("SharedMoveAction", p["Action"])
    g.set("SharedMoveBagId", p["Id"])
    g.set("SharedMoveDropSort", p["DropSort"])
    g.set("SharedMoveBin", -1)
    g.set("SharedMoveAmount", p["Amount"])
    g.set("SharedMoveSentAt", g.pure(G + "GetRealTimeSeconds"))
    g.set("SharedHandReserved", True)
    tag_str = g.pure(S + "Conv_IntToString", InInt=g.get("SharedMoveTag"))
    base = join(g, ["shared", "wm", tag_str, p["Id"], version, p["Action"]], "\t")
    command = local_value(g, "MoveCmd", pp.STRING, g.pure(S + "Concat_StrStr", A=base, B=p["Extra"]))
    sent = g.run(ROOM + ":SendShared", target=room, Command=command)
    failed = g.branch(pp.out(sent, "Sent"))
    g.set("SharedLastSent", command)
    g.ret(Sent=True)
    # Failed to write command: release pending reservation.
    f = g.fork(failed, 500)
    f.set("SharedMovePending", False)
    f.set("SharedMoveAction", "")
    f.set("SharedMoveBagId", "")
    f.set("SharedMoveDropSort", -1)
    f.set("SharedHandReserved", f.pure(S + "NotEqual_StrStr", A=f.get("SharedHeldBagId"), B=""))
    f.run(me + "Refuse", Text="Det delade rummet går inte att nå just nu")
    f.ret(Sent=False)
    nr = merge(g, [no_pawn, no_room], 850)
    nr.run(me + "Refuse", Text="Det delade rummet går inte att nå just nu")
    nr.ret(Sent=False)
    nv = g.fork(no_ver, 1100)
    nv.run(me + "Refuse", Text="Den delade påsen går inte att flytta just nu")
    nv.ret(Sent=False)

    # SendSharedBinAction(Action, Verb, BinIndex, Version, Extra, HeldActor) -> Sent:
    # Reserve the hand BEFORE sending `shared\t<verb>\t<tag>\t<bin>\t<version><extra>` (wt / ws / wb).
    g, p = pp.function(bp, "SendSharedBinAction",
                       [("Action", pp.STRING), ("Verb", pp.STRING), ("BinIndex", pp.INT),
                        ("Version", pp.STRING), ("Extra", pp.STRING), ("HeldActor", ACTOR)],
                       [("Sent", pp.BOOL)])
    no_ver = g.branch(g.pure(S + "NotEqual_StrStr", A=p["Version"], B=""))
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    no_pawn = g.branch(valid(g, pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=ROOM)
    no_room = g.branch(valid(g, found))
    room = pp.cast_component(g, found, ROOM_PATH)
    g.set("SharedMoveTag", g.op("Add_IntInt", A=g.get("SharedMoveTag"), B=1))
    g.set("SharedMovePending", True)
    g.set("SharedMoveAction", p["Action"])
    g.set("SharedMoveBagId", "")
    g.set("SharedMoveDropSort", -1)
    g.set("SharedMoveBin", p["BinIndex"])
    g.set("SharedMoveHeldActor", p["HeldActor"])
    g.set("SharedMoveAmount", 0.0)
    g.set("SharedMoveSentAt", g.pure(G + "GetRealTimeSeconds"))
    g.set("SharedHandReserved", True)
    tag_str = g.pure(S + "Conv_IntToString", InInt=g.get("SharedMoveTag"))
    bin_str = g.pure(S + "Conv_IntToString", InInt=p["BinIndex"])
    base = join(g, ["shared", p["Verb"], tag_str, bin_str, p["Version"]], "\t")
    command = local_value(g, "BinCmd", pp.STRING, g.pure(S + "Concat_StrStr", A=base, B=p["Extra"]))
    sent = g.run(ROOM + ":SendShared", target=room, Command=command)
    failed = g.branch(pp.out(sent, "Sent"))
    g.set("SharedLastSent", command)
    g.ret(Sent=True)
    f = g.fork(failed, 500)
    f.set("SharedMovePending", False)
    f.set("SharedMoveAction", "")
    f.set("SharedMoveBin", -1)
    f.set("SharedHandReserved", f.pure(S + "NotEqual_StrStr", A=f.get("SharedHeldBagId"), B=""))
    f.run(me + "Refuse", Text="Det delade kärlet går inte att nå just nu")
    f.ret(Sent=False)
    nr = merge(g, [no_ver, no_pawn, no_room], 850)
    nr.run(me + "Refuse", Text="Det delade kärlet går inte att nå just nu")
    nr.ret(Sent=False)

    # UseSharedBag(Hit, HasHeld, SpotValid, SpotLocation, SpotYaw): handle take, put-down, and drop-off of shared bags.
    g, p = pp.function(bp, "UseSharedBag",
                       [("Hit", ACTOR), ("HasHeld", pp.BOOL), ("SpotValid", pp.BOOL),
                        ("SpotLocation", pp.VEC), ("SpotYaw", pp.REAL)])
    not_pending = g.branch(g.get("SharedMovePending"))
    g.run(me + "Refuse", Text=g.op("SelectString", A="Väntar på det delade kärlet",
                                   B="Väntar på den delade påsen",
                                   bPickA=g.op("GreaterEqual_IntInt", A=g.get("SharedMoveBin"), B=0)))
    g = g.fork(not_pending, 300)
    not_holding = g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("SharedHeldBagId"), B=""))
    # Holding a shared bag: check drop-off container first.
    drop_idx = local_value(g, "DropIdx", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("DropBoxes"), ItemToFind=p["Hit"]))
    not_drop = g.branch(g.op("GreaterEqual_IntInt", A=drop_idx, B=0))
    wrong_sort = g.branch(g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("Strict")),
                               B=g.op("EqualEqual_IntInt", A=g.get("SharedHeldSort"), B=drop_idx)))
    drop_extra = g.pure(S + "Concat_StrStr", A="\t", B=g.pure(S + "Conv_IntToString", InInt=drop_idx))
    g.run(me + "SendSharedBagMove", Action="drop", Id=g.get("SharedHeldBagId"), Extra=drop_extra,
          DropSort=drop_idx, Amount=g.get("SharedHeldAmount"))
    r = g.fork(wrong_sort, 600)
    named = r.pure(S + "Concat_StrStr", A=at(r, "BagNames", r.get("SharedHeldSort")), B=" → ")
    r.run(me + "Refuse", Text=r.pure(S + "Concat_StrStr", A=named, B=at(r, "Labels", r.get("SharedHeldSort"))))
    # Not a drop-off: check sink bins (refuse throwing bag into sink bin).
    nd = g.fork(not_drop, 850)
    bin_idx = nd.pure(A + "Array_Find", TargetArray=nd.get("BinBoxes"), ItemToFind=p["Hit"])
    not_bin = nd.branch(nd.op("GreaterEqual_IntInt", A=bin_idx, B=0))
    nd.run(me + "Refuse", Text=nd.get("TextNotWaste"))
    # Otherwise put down at valid spot.
    nb = nd.fork(not_bin, 1100)
    nb.branch(p["SpotValid"])
    loc = nb.call("KismetMathLibrary:BreakVector")
    pp.feed(loc, "InVec", p["SpotLocation"])
    sx = nb.pure(S + "Conv_DoubleToString", InDouble=pp.out(loc, "X"))
    sy = nb.pure(S + "Conv_DoubleToString", InDouble=pp.out(loc, "Y"))
    sz = nb.pure(S + "Conv_DoubleToString", InDouble=pp.out(loc, "Z"))
    syaw = nb.pure(S + "Conv_DoubleToString", InDouble=p["SpotYaw"])
    put_extra = nb.pure(S + "Concat_StrStr", A="\t", B=join(nb, [sx, sy, sz, syaw], "\t"))
    nb.run(me + "SendSharedBagMove", Action="put", Id=nb.get("SharedHeldBagId"), Extra=put_extra,
           DropSort=-1, Amount=nb.get("SharedHeldAmount"))

    # Not holding a shared bag: aiming at a shared world bag -> take.
    t = g.fork(not_holding, 1450)
    bag_idx = local_value(t, "WorldBagIdx", pp.INT, t.pure(A + "Array_Find", TargetArray=t.get("SharedBagActors"), ItemToFind=p["Hit"]))
    t.branch(t.op("GreaterEqual_IntInt", A=bag_idx, B=0))
    bag_id = local_value(t, "WorldBagId", pp.STRING, at(t, "SharedBagIds", bag_idx))
    t.branch(t.pure(S + "NotEqual_StrStr", A=bag_id, B=""))
    free_hand = t.branch(p["HasHeld"])
    t.run(me + "Refuse", Text="Lägg ifrån dig det du håller först")
    tk = t.fork(free_hand, 1750)
    tk.run(me + "SendSharedBagMove", Action="take", Id=bag_id, Extra="", DropSort=-1, Amount=at(tk, "SharedBagAmounts", bag_idx))
