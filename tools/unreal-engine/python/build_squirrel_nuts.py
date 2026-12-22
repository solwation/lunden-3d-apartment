"""#2947: shared squirrel nuts in Unreal (BP_LundenSharedNuts).

    run-python.ps1 tools/unreal-engine/python/build_squirrel_nuts.py [--check | --force]

Reads the launcher's `sq-nut`, `sq-held`, `sq-reply`, and `sq-fed` rows from BPC_LundenSharedRoom.Previous
(unreal/Launcher/SharedSquirrels.cs), renders visible acorns (kind 0) and hazelnuts (kind 1) with generous 12 cm
Visibility pick spheres, attaches a confirmed held nut to the player camera, reserves the hand while awaiting an ack,
sends `shared sq t slot born` / `shared sq p slot born x y z pitch yaw roll`, reconciles on refusal/timeout/disconnect,
and notices `sq-fed` when a web leader feeds a squirrel from the player's hand.

Spawned automatically by BPC_LundenHand (squirrel_nut_hand.py) on BeginPlay for the local player.
"""
import hashlib
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp  # noqa: E402
from build_network import join  # noqa: E402
from build_network_peers import local_value, split, string_eq  # noqa: E402
import say_hud  # noqa: E402

FOLDER = "/Game/Lunden/Network/Shared"
NAME = "BP_LundenSharedNuts"
PATH = f"{FOLDER}/{NAME}"
ROOM_PATH = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
ROOM = pp.class_path(ROOM_PATH)
STAMP = "Lunden.SpecHash"
K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
ACTOR = pp.BP.get_object_reference_type(u.Actor)
STATIC_MESH_COMP = pp.BP.get_object_reference_type(u.StaticMeshComponent)
STATIC_MESH = pp.BP.get_object_reference_type(u.StaticMesh)
MATERIAL = pp.BP.get_object_reference_type(u.MaterialInterface)

MAX_NUTS = 20  # src/config.js SQUIRRELS.maxNuts / SharedSquirrels.MaxNuts
SYNC_EVERY = 0.15  # s
TIMEOUT_SECONDS = 6.5  # > launcher's 6.0 s timeout
# src/squirrels.js Nut heldPose: Three.js (0.14, -0.15, -0.36) m -> Unreal camera (+X fwd, +Y right, +Z up)
HELD_LOCATION = (36.0, 14.0, -15.0)
HELD_ROTATION = (28.6, -40.1, 17.2)  # pitch, yaw, roll (deg)
# src/squirrels.js nutGeos scaled by SQUIRRELS.nutSize (2.6); Engine Sphere has radius 50 cm (scale = r_m * 2.6 * 2)
ACORN_BODY_LOC, ACORN_BODY_SCALE = (0.0, 0.0, 3.12), (0.0572, 0.0572, 0.0832)
ACORN_CAP_LOC, ACORN_CAP_SCALE = (0.0, 0.0, 6.24), (0.065, 0.065, 0.0416)
ACORN_STEM_LOC, ACORN_STEM_SCALE = (0.0, 0.0, 8.58), (0.0104, 0.0104, 0.0208)
HAZEL_BODY_LOC, HAZEL_BODY_SCALE = (0.0, 0.0, 3.77), (0.0754, 0.0754, 0.0806)
HAZEL_BASE_LOC, HAZEL_BASE_SCALE = (0.0, 0.0, 1.04), (0.0624, 0.0624, 0.0364)
PICK_LOC, PICK_SCALE = (0.0, 0.0, 4.0), (0.24, 0.24, 0.24)  # 12 cm radius aim sphere (src/squirrels.js)
REST_LIFT_CM = 0.4  # src/squirrels.js s.y + 0.004 m
ACORN_REST_ROLL = 68.75  # 1.2 rad

MATERIALS = (
    ("AcornBody", "#b98a4a"),
    ("AcornCap", "#6b5030"),
    ("AcornStem", "#4a3820"),
    ("HazelBody", "#c19a5b"),
    ("HazelBase", "#7d6038"),
)

VARIABLES = {
    "SphereMesh": STATIC_MESH,
    "MatAcornBody": MATERIAL,
    "MatAcornCap": MATERIAL,
    "MatAcornStem": MATERIAL,
    "MatHazelBody": MATERIAL,
    "MatHazelBase": MATERIAL,
    "HeldLocation": pp.VEC,
    "HeldRotation": pp.ROT,
    "SlotActors": pp.array(ACTOR),
    "SlotBodies": pp.array(STATIC_MESH_COMP),
    "SlotCaps": pp.array(STATIC_MESH_COMP),
    "SlotStems": pp.array(STATIC_MESH_COMP),
    "SlotBorns": pp.array(pp.INT),
    "SlotKinds": pp.array(pp.INT),
    "SlotVisible": pp.array(pp.BOOL),
    "SlotSeen": pp.array(pp.BOOL),
    "SlotGroundKey": pp.array(pp.STRING),
    "VisibleNutCount": pp.INT,
    "HeldSlot": pp.INT,
    "HeldBorn": pp.INT,
    "SharedHandReserved": pp.BOOL,
    "Pending": pp.BOOL,
    "PendingAction": pp.STRING,
    "PendingSlot": pp.INT,
    "PendingBorn": pp.INT,
    "PendingBaseSeq": pp.INT,
    "PendingSentAt": pp.REAL,
    "LastReplySeqSeen": pp.INT,
    "LastReplyStatus": pp.STRING,
    "LastSentCommand": pp.STRING,
    "LastPacket": pp.STRING,
    "LastFedKey": pp.STRING,
    "FedCount": pp.INT,
    "LastNotice": pp.STRING,
}

FUNCTIONS = (
    "Say",
    "EnsurePool",
    "EnsureNutSlot",
    "StyleNut",
    "ApplyNutReply",
    "ApplySharedNuts",
    "SyncSharedNuts",
    "CheckNutTimeout",
    "WantsSharedNutUse",
    "SendSharedNutCommand",
    "UseSharedNut",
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


def vec_str(v):
    return f"{v[0]},{v[1]},{v[2]}"


def colour_material(name, hex_colour):
    path = f"{FOLDER}/M_LundenNut{name}"
    if pp.ASSETS.does_asset_exist(path):
        return pp.ASSETS.load_asset(path)
    folder, asset = path.rsplit("/", 1)
    material = u.AssetToolsHelpers.get_asset_tools().create_asset(asset, folder, u.Material, u.MaterialFactoryNew())
    srgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    edit = u.MaterialEditingLibrary
    node = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -320, 0)
    node.set_editor_property("constant", u.LinearColor(*linear, 1))
    edit.connect_material_property(node, "", u.MaterialProperty.MP_BASE_COLOR)
    rough = edit.create_material_expression(material, u.MaterialExpressionConstant, -320, 160)
    rough.set_editor_property("r", 0.6)
    edit.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    edit.recompile_material(material)
    if not pp.ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def build_blueprint(mats, signature):
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp:
        event_graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        event_graph.remove_nodes(list(event_graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not build " + PATH)
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    say_hud.build(bp)

    def notice(g, text):
        g.set("LastNotice", text)
        g.run(me + "Say", Text=text)

    # EnsurePool(): grow the 20-slot actor/component arrays once on BeginPlay or first use.
    g, _ = pp.function(bp, "EnsurePool")
    g.branch(g.op("Less_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("SlotActors")), B=MAX_NUTS))
    g.run(A + "Array_Clear", TargetArray=g.get("SlotActors"))
    g.run(A + "Array_Clear", TargetArray=g.get("SlotBodies"))
    g.run(A + "Array_Clear", TargetArray=g.get("SlotCaps"))
    g.run(A + "Array_Clear", TargetArray=g.get("SlotStems"))
    _, _ = g.count(0, MAX_NUTS - 1)
    g.run(A + "Array_Add", TargetArray=g.get("SlotActors"))
    g.run(A + "Array_Add", TargetArray=g.get("SlotBodies"))
    g.run(A + "Array_Add", TargetArray=g.get("SlotCaps"))
    g.run(A + "Array_Add", TargetArray=g.get("SlotStems"))

    # EnsureNutSlot(Slot): lazily spawn the visual + pick-sphere actor for Slot (0..19).
    g, p = pp.function(bp, "EnsureNutSlot", [("Slot", pp.INT)])
    g.run(me + "EnsurePool")
    g.branch(g.op("Not_PreBool", A=valid(g, at(g, "SlotActors", p["Slot"]))))
    action = next(str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = g.named(action)
    pp.feed(spawn, "Class", "/Script/Engine.Actor")
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    actor = local_value(g, "NutActor", ACTOR, pp.out(spawn, "ReturnValue"))
    add_root = g.node_of("Actor:AddComponentByClass", target=actor, Class="/Script/Engine.SceneComponent",
                         bManualAttachment=False, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
    root = g.cast(pp.out(add_root, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.SceneComponent.static_class())
    g.run("SceneComponent:SetMobility", target=root, NewMobility="Movable")
    # Invisible 12 cm radius Visibility ray target (src/squirrels.js Nut raycast).
    add_pick = g.node_of("Actor:AddComponentByClass", target=actor, Class="/Script/Engine.StaticMeshComponent",
                         bManualAttachment=False,
                         RelativeTransform=g.op("MakeTransform", Location=vec_str(PICK_LOC), Scale=vec_str(PICK_SCALE)))
    pick = local_value(g, "PickComp", STATIC_MESH_COMP,
                       g.cast(pp.out(add_pick, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class()))
    g.run("SceneComponent:SetMobility", target=pick, NewMobility="Movable")
    g.run("StaticMeshComponent:SetStaticMesh", target=pick, NewMesh=g.get("SphereMesh"))
    g.run("SceneComponent:SetHiddenInGame", target=pick, NewHidden=True, bPropagateToChildren=False)
    g.run("PrimitiveComponent:SetCollisionEnabled", target=pick, NewType="QueryOnly")
    g.run("PrimitiveComponent:SetCollisionResponseToAllChannels", target=pick, NewResponse="ECR_Ignore")
    g.run("PrimitiveComponent:SetCollisionResponseToChannel", target=pick, Channel="ECC_Visibility", NewResponse="ECR_Block")

    def add_part(var_name, loc, scale):
        node = g.node_of("Actor:AddComponentByClass", target=actor, Class="/Script/Engine.StaticMeshComponent",
                         bManualAttachment=False,
                         RelativeTransform=g.op("MakeTransform", Location=vec_str(loc), Scale=vec_str(scale)))
        comp = local_value(g, var_name, STATIC_MESH_COMP,
                           g.cast(pp.out(node, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class()))
        g.run("SceneComponent:SetMobility", target=comp, NewMobility="Movable")
        g.run("StaticMeshComponent:SetStaticMesh", target=comp, NewMesh=g.get("SphereMesh"))
        g.run("PrimitiveComponent:SetCollisionEnabled", target=comp, NewType="NoCollision")
        return comp

    body = add_part("BodyComp", ACORN_BODY_LOC, ACORN_BODY_SCALE)
    cap = add_part("CapComp", ACORN_CAP_LOC, ACORN_CAP_SCALE)
    stem = add_part("StemComp", ACORN_STEM_LOC, ACORN_STEM_SCALE)
    g.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", target=actor, bNewActorEnableCollision=False)
    put(g, "SlotActors", p["Slot"], actor)
    put(g, "SlotBodies", p["Slot"], body)
    put(g, "SlotCaps", p["Slot"], cap)
    put(g, "SlotStems", p["Slot"], stem)

    # StyleNut(Slot, Kind): shape & colour acorn (0) or hazelnut (1) matching src/squirrels.js.
    g, p = pp.function(bp, "StyleNut", [("Slot", pp.INT), ("Kind", pp.INT)])
    body = local_value(g, "SB", STATIC_MESH_COMP, at(g, "SlotBodies", p["Slot"]))
    cap = local_value(g, "SC", STATIC_MESH_COMP, at(g, "SlotCaps", p["Slot"]))
    stem = local_value(g, "SS", STATIC_MESH_COMP, at(g, "SlotStems", p["Slot"]))
    g.branch(both(g, valid(g, body), valid(g, cap), valid(g, stem)))
    is_hazel = g.branch(g.op("EqualEqual_IntInt", A=p["Kind"], B=0))
    # Kind 0: Acorn
    g.run("SceneComponent:K2_SetRelativeLocation", target=body, NewLocation=vec_str(ACORN_BODY_LOC), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetRelativeScale3D", target=body, NewScale3D=vec_str(ACORN_BODY_SCALE))
    g.run("PrimitiveComponent:SetMaterial", target=body, ElementIndex=0, Material=g.get("MatAcornBody"))
    g.run("SceneComponent:K2_SetRelativeLocation", target=cap, NewLocation=vec_str(ACORN_CAP_LOC), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetRelativeScale3D", target=cap, NewScale3D=vec_str(ACORN_CAP_SCALE))
    g.run("PrimitiveComponent:SetMaterial", target=cap, ElementIndex=0, Material=g.get("MatAcornCap"))
    g.run("SceneComponent:K2_SetRelativeLocation", target=stem, NewLocation=vec_str(ACORN_STEM_LOC), bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetRelativeScale3D", target=stem, NewScale3D=vec_str(ACORN_STEM_SCALE))
    g.run("PrimitiveComponent:SetMaterial", target=stem, ElementIndex=0, Material=g.get("MatAcornStem"))
    g.run("SceneComponent:SetHiddenInGame", target=stem, NewHidden=False, bPropagateToChildren=False)
    # Kind 1: Hazelnut
    hz = g.fork(is_hazel, 450)
    hz.run("SceneComponent:K2_SetRelativeLocation", target=body, NewLocation=vec_str(HAZEL_BODY_LOC), bSweep=False, bTeleport=True)
    hz.run("SceneComponent:SetRelativeScale3D", target=body, NewScale3D=vec_str(HAZEL_BODY_SCALE))
    hz.run("PrimitiveComponent:SetMaterial", target=body, ElementIndex=0, Material=hz.get("MatHazelBody"))
    hz.run("SceneComponent:K2_SetRelativeLocation", target=cap, NewLocation=vec_str(HAZEL_BASE_LOC), bSweep=False, bTeleport=True)
    hz.run("SceneComponent:SetRelativeScale3D", target=cap, NewScale3D=vec_str(HAZEL_BASE_SCALE))
    hz.run("PrimitiveComponent:SetMaterial", target=cap, ElementIndex=0, Material=hz.get("MatHazelBase"))
    hz.run("SceneComponent:SetHiddenInGame", target=stem, NewHidden=True, bPropagateToChildren=False)

    # ApplyNutReply(Seq, Action, Slot, Born, Status): resolve pending take/put on matching terminal sq-reply.
    g, p = pp.function(bp, "ApplyNutReply",
                       [("Seq", pp.INT), ("Action", pp.STRING), ("Slot", pp.INT),
                        ("Born", pp.INT), ("Status", pp.STRING)])
    g.set("LastReplySeqSeen", p["Seq"])
    g.set("LastReplyStatus", p["Status"])
    g.branch(both(g, g.get("Pending"),
                  g.op("NotEqual_IntInt", A=p["Seq"], B=g.get("PendingBaseSeq")),
                  string_eq(g, p["Action"], g.get("PendingAction")),
                  g.op("EqualEqual_IntInt", A=p["Slot"], B=g.get("PendingSlot")),
                  g.op("EqualEqual_IntInt", A=p["Born"], B=g.get("PendingBorn"))))
    g.branch(g.op("Not_PreBool", A=string_eq(g, p["Status"], "pending")))
    g.set("Pending", False)
    g.set("PendingAction", "")
    g.set("PendingSlot", -1)
    g.set("PendingBorn", -1)
    not_ok = g.branch(string_eq(g, p["Status"], "ok"))
    d = g.fork(not_ok, 420)
    not_to = d.branch(string_eq(d, p["Status"], "timeout"))
    notice(d, "Inget svar från det delade rummet")
    r = d.fork(not_to, 620)
    not_take = r.branch(string_eq(r, p["Action"], "t"))
    notice(r, "Nöten hann tas")
    p_ref = r.fork(not_take, 820)
    notice(p_ref, "Kunde inte lägga ner nöten")

    # ApplySharedNuts(Packet): reconcile visible nuts, held nut, pending replies, and feeding notices.
    g, p = pp.function(bp, "ApplySharedNuts", [("Packet", pp.STRING)])
    g.run(me + "EnsurePool")
    g.set("VisibleNutCount", 0)
    g.set("HeldSlot", -1)
    g.set("HeldBorn", -1)
    _, ci, clear_done = g.loop(g.get("SlotSeen"))
    put(g, "SlotSeen", ci, False)
    g = g.fork(clear_done, 250)
    non_empty = g.branch(string_eq(g, p["Packet"], ""))
    # Offline / disconnect: clear pending & held state, hide all nuts, release hand reservation.
    g.set("Pending", False)
    g.set("PendingAction", "")
    g.set("PendingSlot", -1)
    g.set("PendingBorn", -1)
    g.set("SharedHandReserved", False)
    g.set("LastReplySeqSeen", 0)
    g.set("LastFedKey", "")
    off_actor, oi, _ = g.loop(g.get("SlotActors"))
    put(g, "SlotVisible", oi, False)
    put(g, "SlotBorns", oi, -1)
    put(g, "SlotGroundKey", oi, "")
    g.branch(valid(g, off_actor))
    g.run("Actor:K2_DetachFromActor", target=off_actor, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:SetActorHiddenInGame", target=off_actor, bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", target=off_actor, bNewActorEnableCollision=False)

    # Active packet: strip CR, parse sq-nut, sq-held, sq-reply, sq-fed rows.
    g = g.fork(non_empty, 650)
    clean = g.pure(S + "Replace", SourceString=p["Packet"], From="\r", To="")
    rows = local_value(g, "NutRows", pp.array(pp.STRING), split(g, clean, "\n"))
    row, _, done = g.loop(rows)
    fields = local_value(g, "NutFields", pp.array(pp.STRING), split(g, row, "\t"))
    count = local_value(g, "NutFieldCount", pp.INT, g.pure(A + "Array_Length", TargetArray=fields))
    g.branch(g.op("GreaterEqual_IntInt", A=count, B=3))
    tag = local_value(g, "RowTag", pp.STRING, g.item(fields, 0))

    # 1) sq-reply\t<seq>\t<t|p>\t<slot>\t<born>\t<pending|ok|no|timeout>
    not_reply = g.branch(both(g, string_eq(g, tag, "sq-reply"), g.op("EqualEqual_IntInt", A=count, B=6)))
    g.run(me + "ApplyNutReply",
          Seq=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 1)),
          Action=g.item(fields, 2),
          Slot=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 3)),
          Born=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 4)),
          Status=g.item(fields, 5))

    # 2) sq-fed\t<slot>\t<born>\t<animal>
    f = g.fork(not_reply, 950)
    not_fed = f.branch(both(f, string_eq(f, tag, "sq-fed"), f.op("EqualEqual_IntInt", A=count, B=4)))
    fed_key = local_value(f, "FedKey", pp.STRING, join(f, [f.item(fields, 1), f.item(fields, 2), f.item(fields, 3)], ":"))
    f.branch(f.pure(S + "NotEqual_StrStr", A=fed_key, B=f.get("LastFedKey")))
    f.set("LastFedKey", fed_key)
    f.set("FedCount", f.op("Add_IntInt", A=f.get("FedCount"), B=1))
    notice(f, "Ekorren tog din nöt!")

    # 3) sq-held\t<slot>\t<born>
    hd = f.fork(not_fed, 1250)
    not_held = hd.branch(both(hd, string_eq(hd, tag, "sq-held"), hd.op("EqualEqual_IntInt", A=count, B=3)))
    hslot = local_value(hd, "HSlot", pp.INT, hd.pure(S + "Conv_StringToInt", InString=hd.item(fields, 1)))
    hborn = local_value(hd, "HBorn", pp.INT, hd.pure(S + "Conv_StringToInt", InString=hd.item(fields, 2)))
    hd.branch(both(hd, hd.op("GreaterEqual_IntInt", A=hslot, B=0), hd.op("Less_IntInt", A=hslot, B=MAX_NUTS),
                   hd.op("GreaterEqual_IntInt", A=hborn, B=0)))
    hd.set("HeldSlot", hslot)
    hd.set("HeldBorn", hborn)
    hd.run(me + "EnsureNutSlot", Slot=hslot)
    hd.run(me + "StyleNut", Slot=hslot, Kind=at(hd, "SlotKinds", hslot))
    put(hd, "SlotSeen", hslot, True)
    put(hd, "SlotVisible", hslot, False)
    put(hd, "SlotBorns", hslot, hborn)
    put(hd, "SlotGroundKey", hslot, "")
    hactor = local_value(hd, "HActor", ACTOR, at(hd, "SlotActors", hslot))
    hd.branch(valid(hd, hactor))
    hd.run("Actor:SetActorEnableCollision", target=hactor, bNewActorEnableCollision=False)
    hd.run("Actor:SetActorHiddenInGame", target=hactor, bNewHidden=False)
    cam = hd.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    hd.branch(valid(hd, cam))
    hd.run("Actor:K2_AttachToActor", target=hactor, ParentActor=cam, LocationRule="SnapToTarget",
           RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    hd.run("Actor:K2_SetActorRelativeLocation", target=hactor, NewRelativeLocation=hd.get("HeldLocation"),
           bSweep=False, bTeleport=True)
    hd.run("Actor:K2_SetActorRelativeRotation", target=hactor, NewRelativeRotation=hd.get("HeldRotation"),
           bSweep=False, bTeleport=True)

    # 4) sq-nut\t<slot>\t<born>\t<kind>\t<x>\t<y> (6 fields: ground) OR ...\t<z>\t<pitch>\t<yaw>\t<roll> (10 fields: 3D drop)
    nu = hd.fork(not_held, 1650)
    nu.branch(both(nu, string_eq(nu, tag, "sq-nut"),
                   nu.op("BooleanOR", A=nu.op("EqualEqual_IntInt", A=count, B=6),
                         B=nu.op("EqualEqual_IntInt", A=count, B=10))))
    nslot = local_value(nu, "NSlot", pp.INT, nu.pure(S + "Conv_StringToInt", InString=nu.item(fields, 1)))
    nborn = local_value(nu, "NBorn", pp.INT, nu.pure(S + "Conv_StringToInt", InString=nu.item(fields, 2)))
    nkind = local_value(nu, "NKind", pp.INT, nu.pure(S + "Conv_StringToInt", InString=nu.item(fields, 3)))
    nu.branch(both(nu, nu.op("GreaterEqual_IntInt", A=nslot, B=0), nu.op("Less_IntInt", A=nslot, B=MAX_NUTS),
                   nu.op("GreaterEqual_IntInt", A=nborn, B=0),
                   nu.op("GreaterEqual_IntInt", A=nkind, B=0), nu.op("LessEqual_IntInt", A=nkind, B=1)))
    nu.run(me + "EnsureNutSlot", Slot=nslot)
    nu.run(me + "StyleNut", Slot=nslot, Kind=nkind)
    put(nu, "SlotSeen", nslot, True)
    put(nu, "SlotVisible", nslot, True)
    put(nu, "SlotBorns", nslot, nborn)
    put(nu, "SlotKinds", nslot, nkind)
    nu.set("VisibleNutCount", nu.op("Add_IntInt", A=nu.get("VisibleNutCount"), B=1))
    nactor = local_value(nu, "NActor", ACTOR, at(nu, "SlotActors", nslot))
    nu.branch(valid(nu, nactor))
    nu.run("Actor:K2_DetachFromActor", target=nactor, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    nx = local_value(nu, "NX", pp.REAL, nu.pure(S + "Conv_StringToDouble", InString=nu.item(fields, 4)))
    ny = local_value(nu, "NY", pp.REAL, nu.pure(S + "Conv_StringToDouble", InString=nu.item(fields, 5)))
    ground_branch = nu.branch(nu.op("EqualEqual_IntInt", A=count, B=10))
    # 10 fields: authoritative 3D drop pose (ThingSpace cm and degrees).
    put(nu, "SlotGroundKey", nslot, "")
    nz = nu.pure(S + "Conv_StringToDouble", InString=nu.item(fields, 6))
    npitch = nu.pure(S + "Conv_StringToDouble", InString=nu.item(fields, 7))
    nyaw = nu.pure(S + "Conv_StringToDouble", InString=nu.item(fields, 8))
    nroll = nu.pure(S + "Conv_StringToDouble", InString=nu.item(fields, 9))
    nu.run("Actor:K2_SetActorLocationAndRotation", target=nactor,
           NewLocation=nu.op("MakeVector", X=nx, Y=ny, Z=nz),
           NewRotation=nu.op("MakeRotator", Roll=nroll, Pitch=npitch, Yaw=nyaw), bSweep=False, bTeleport=True)
    nu.run("Actor:SetActorHiddenInGame", target=nactor, bNewHidden=False)
    nu.run("Actor:SetActorEnableCollision", target=nactor, bNewActorEnableCollision=True)

    # 6 fields: ground nut (x, y only) -> trace down for ground Z when key changes.
    gr = nu.fork(ground_branch, 2050)
    gkey = local_value(gr, "GKey", pp.STRING, join(gr, [gr.item(fields, 2), gr.item(fields, 4), gr.item(fields, 5)], ":"))
    same_g = gr.branch(gr.pure(S + "NotEqual_StrStr", A=gkey, B=at(gr, "SlotGroundKey", nslot)))
    gr.run("Actor:SetActorEnableCollision", target=nactor, bNewActorEnableCollision=False)
    trace = gr.node_of(K + "LineTraceSingle",
                       Start=gr.op("MakeVector", X=nx, Y=ny, Z=2500.0),
                       End=gr.op("MakeVector", X=nx, Y=ny, Z=-500.0),
                       TraceChannel="TraceTypeQuery1", bTraceComplex=False, DrawDebugType="None", bIgnoreSelf=True)
    hit = gr.call(G + "BreakHitResult")
    pp.link(pp.out(trace, "OutHit"), pp.inp(hit, "Hit"))
    hit_loc = gr.call("KismetMathLibrary:BreakVector")
    pp.link(pp.out(hit, "Location"), pp.inp(hit_loc, "InVec"))
    gz = gr.op("SelectFloat", A=gr.op("Add_DoubleDouble", A=pp.out(hit_loc, "Z"), B=REST_LIFT_CM), B=0.0,
               bPickA=pp.out(trace, "ReturnValue"))
    gyaw = gr.op("Conv_IntToDouble", InInt=gr.op("Percent_IntInt", A=gr.op("Multiply_IntInt", A=nslot, B=53), B=360))
    groll = gr.op("SelectFloat", A=ACORN_REST_ROLL, B=0.0, bPickA=gr.op("EqualEqual_IntInt", A=nkind, B=0))
    gr.run("Actor:K2_SetActorLocationAndRotation", target=nactor,
           NewLocation=gr.op("MakeVector", X=nx, Y=ny, Z=gz),
           NewRotation=gr.op("MakeRotator", Roll=groll, Pitch=0.0, Yaw=gyaw), bSweep=False, bTeleport=True)
    put(gr, "SlotGroundKey", nslot, gkey)
    gr = merge(gr, [gr.exec, same_g], 2350)
    gr.run("Actor:SetActorHiddenInGame", target=nactor, bNewHidden=False)
    gr.run("Actor:SetActorEnableCollision", target=nactor, bNewActorEnableCollision=True)

    # After loop: hide unseen nut slots and update SharedHandReserved.
    fin = g.fork(done, 2600)
    seen_flag, si, fin_done = fin.loop(fin.get("SlotSeen"))
    fin.branch(fin.op("Not_PreBool", A=seen_flag))
    put(fin, "SlotVisible", si, False)
    put(fin, "SlotGroundKey", si, "")
    gone = at(fin, "SlotActors", si)
    fin.branch(valid(fin, gone))
    fin.run("Actor:K2_DetachFromActor", target=gone, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    fin.run("Actor:SetActorHiddenInGame", target=gone, bNewHidden=True)
    fin.run("Actor:SetActorEnableCollision", target=gone, bNewActorEnableCollision=False)
    end = fin.fork(fin_done, 2900)
    end.set("SharedHandReserved", end.op("BooleanOR", A=end.get("Pending"),
                                         B=end.op("GreaterEqual_IntInt", A=end.get("HeldSlot"), B=0)))

    # CheckNutTimeout(): local safety timeout (>6s) if launcher reconnects or drops a reply.
    g, _ = pp.function(bp, "CheckNutTimeout")
    g.branch(g.get("Pending"))
    elapsed = g.op("Subtract_DoubleDouble", A=g.pure(G + "GetRealTimeSeconds"), B=g.get("PendingSentAt"))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=elapsed, B=TIMEOUT_SECONDS))
    g.set("Pending", False)
    g.set("PendingAction", "")
    g.set("PendingSlot", -1)
    g.set("PendingBorn", -1)
    g.set("SharedHandReserved", g.op("GreaterEqual_IntInt", A=g.get("HeldSlot"), B=0))
    notice(g, "Inget svar från det delade rummet")

    # SyncSharedNuts(): poll BPC_LundenSharedRoom.Previous and reconcile on change or disconnect.
    g, _ = pp.function(bp, "SyncSharedNuts")
    g.run(me + "CheckNutTimeout")
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    no_pawn = g.branch(valid(g, pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=ROOM)
    no_room = g.branch(valid(g, found))
    room = pp.cast_component(g, found, ROOM_PATH)
    not_joined = g.branch(g.get("Joined", ROOM, room))
    packet = local_value(g, "CurPacket", pp.STRING, g.get("Previous", ROOM, room))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastPacket")))
    g.set("LastPacket", packet)
    g.run(me + "ApplySharedNuts", Packet=packet)
    off = merge(g, [no_pawn, no_room, not_joined], 450)
    off.branch(off.pure(S + "NotEqual_StrStr", A=off.get("LastPacket"), B=""))
    off.set("LastPacket", "")
    off.run(me + "ApplySharedNuts", Packet="")

    # WantsSharedNutUse(Hit) -> Wants: true while awaiting ack, holding a nut, or aiming at a visible shared nut.
    g, p = pp.function(bp, "WantsSharedNutUse", [("Hit", ACTOR)], [("Wants", pp.BOOL)])
    busy = g.branch(g.op("BooleanOR", A=g.get("Pending"), B=g.op("GreaterEqual_IntInt", A=g.get("HeldSlot"), B=0)))
    g.ret(Wants=True)
    g = g.fork(busy, 350)
    no_hit = g.branch(valid(g, p["Hit"]))
    idx = local_value(g, "HitIdx", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("SlotActors"), ItemToFind=p["Hit"]))
    miss = g.branch(g.op("GreaterEqual_IntInt", A=idx, B=0))
    g.ret(Wants=at(g, "SlotVisible", idx))
    merge(g, [no_hit, miss], 700).ret(Wants=False)

    # SendSharedNutCommand(Action, Slot, Born, Extra) -> Sent: reserve hand before sending `shared\tsq\t<Action>\t<Slot>\t<Born><Extra>`.
    g, p = pp.function(bp, "SendSharedNutCommand",
                       [("Action", pp.STRING), ("Slot", pp.INT), ("Born", pp.INT), ("Extra", pp.STRING)],
                       [("Sent", pp.BOOL)])
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    no_pawn = g.branch(valid(g, pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=ROOM)
    no_room = g.branch(valid(g, found))
    room = pp.cast_component(g, found, ROOM_PATH)
    g.set("Pending", True)
    g.set("PendingAction", p["Action"])
    g.set("PendingSlot", p["Slot"])
    g.set("PendingBorn", p["Born"])
    g.set("PendingBaseSeq", g.get("LastReplySeqSeen"))
    g.set("PendingSentAt", g.pure(G + "GetRealTimeSeconds"))
    g.set("SharedHandReserved", True)
    base = join(g, ["shared", "sq", p["Action"],
                    g.pure(S + "Conv_IntToString", InInt=p["Slot"]),
                    g.pure(S + "Conv_IntToString", InInt=p["Born"])], "\t")
    command = local_value(g, "NutCmd", pp.STRING, g.pure(S + "Concat_StrStr", A=base, B=p["Extra"]))
    sent = g.run(ROOM + ":SendShared", target=room, Command=command)
    failed = g.branch(pp.out(sent, "Sent"))
    g.set("LastSentCommand", command)
    g.ret(Sent=True)
    f = g.fork(failed, 500)
    f.set("Pending", False)
    f.set("PendingAction", "")
    f.set("PendingSlot", -1)
    f.set("PendingBorn", -1)
    f.set("SharedHandReserved", f.op("GreaterEqual_IntInt", A=f.get("HeldSlot"), B=0))
    notice(f, "Det delade rummet går inte att nå just nu")
    f.ret(Sent=False)
    nr = merge(g, [no_pawn, no_room], 850)
    notice(nr, "Det delade rummet går inte att nå just nu")
    nr.ret(Sent=False)

    # UseSharedNut(Hit, HasHeld, SpotValid, SpotLocation, SpotYaw): handle take and 3D put-down.
    g, p = pp.function(bp, "UseSharedNut",
                       [("Hit", ACTOR), ("HasHeld", pp.BOOL), ("SpotValid", pp.BOOL),
                        ("SpotLocation", pp.VEC), ("SpotYaw", pp.REAL)])
    not_pending = g.branch(g.get("Pending"))
    notice(g, "Väntar på nöten")
    g = g.fork(not_pending, 300)
    not_holding = g.branch(g.op("GreaterEqual_IntInt", A=g.get("HeldSlot"), B=0))
    # Holding a nut -> put down at 3D spot.
    no_spot = g.branch(p["SpotValid"])
    loc = g.call("KismetMathLibrary:BreakVector")
    pp.feed(loc, "InVec", p["SpotLocation"])
    sx = g.pure(S + "Conv_DoubleToString", InDouble=pp.out(loc, "X"))
    sy = g.pure(S + "Conv_DoubleToString", InDouble=pp.out(loc, "Y"))
    sz = g.pure(S + "Conv_DoubleToString", InDouble=g.op("Add_DoubleDouble", A=pp.out(loc, "Z"), B=REST_LIFT_CM))
    syaw = g.pure(S + "Conv_DoubleToString", InDouble=p["SpotYaw"])
    sroll = g.pure(S + "Conv_DoubleToString",
                   InDouble=g.op("SelectFloat", A=ACORN_REST_ROLL, B=0.0,
                                 bPickA=g.op("EqualEqual_IntInt", A=at(g, "SlotKinds", g.get("HeldSlot")), B=0)))
    put_extra = g.pure(S + "Concat_StrStr", A="\t", B=join(g, [sx, sy, sz, "0", syaw, sroll], "\t"))
    g.run(me + "SendSharedNutCommand", Action="p", Slot=g.get("HeldSlot"), Born=g.get("HeldBorn"), Extra=put_extra)
    ns = g.fork(no_spot, 650)
    notice(ns, "Hittar ingen yta att lägga nöten på")

    # Not holding -> aiming at visible nut -> take.
    t = g.fork(not_holding, 1000)
    idx = local_value(t, "TakeIdx", pp.INT, t.pure(A + "Array_Find", TargetArray=t.get("SlotActors"), ItemToFind=p["Hit"]))
    t.branch(both(t, t.op("GreaterEqual_IntInt", A=idx, B=0), at(t, "SlotVisible", idx)))
    free_hand = t.branch(p["HasHeld"])
    notice(t, "Lägg ifrån dig det du håller först")
    tk = t.fork(free_hand, 1300)
    tk.run(me + "SendSharedNutCommand", Action="t", Slot=idx, Born=at(tk, "SlotBorns", idx), Extra="")

    # BeginPlay: tag actor, allocate slot arrays, start 0.15 s sync timer.
    ev = pp.events(bp)
    pp.event(ev, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    ev.run(me + "EnsurePool")
    ev.run(K + "K2_SetTimer", FunctionName="SyncSharedNuts", Time=SYNC_EVERY, bLooping=True, bMaxOncePerFrame=True)

    pp.compiled(bp)
    d = u.get_default_object(bp.generated_class())
    d.set_editor_property("tags", [u.Name("lunden:shared-nuts")])
    d.set_editor_property("SphereMesh", u.load_asset("/Engine/BasicShapes/Sphere.Sphere"))
    for key, mat in mats.items():
        d.set_editor_property("Mat" + key, mat)
    d.set_editor_property("HeldLocation", u.Vector(*HELD_LOCATION))
    d.set_editor_property("HeldRotation", u.Rotator(pitch=HELD_ROTATION[0], yaw=HELD_ROTATION[1], roll=HELD_ROTATION[2]))
    d.set_editor_property("SlotBorns", [-1] * MAX_NUTS)
    d.set_editor_property("SlotKinds", [0] * MAX_NUTS)
    d.set_editor_property("SlotVisible", [False] * MAX_NUTS)
    d.set_editor_property("SlotSeen", [False] * MAX_NUTS)
    d.set_editor_property("SlotGroundKey", [""] * MAX_NUTS)
    d.set_editor_property("HeldSlot", -1)
    d.set_editor_property("HeldBorn", -1)
    d.set_editor_property("PendingSlot", -1)
    d.set_editor_property("PendingBorn", -1)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp


def main(argv):
    sources = (Path(__file__), Path(pp.__file__), Path(say_hud.__file__))
    signature = hashlib.sha256(b"".join(p.read_bytes() for p in sources).replace(b"\r\n", b"\n")).hexdigest()
    check = "--check" in argv
    force = "--force" in argv
    if check:
        if not pp.ASSETS.does_asset_exist(PATH):
            raise RuntimeError(f"{PATH} is missing")
        stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP)
        if stored != signature:
            raise RuntimeError(f"{PATH} is out of date (stored {stored[:16]}, want {signature[:16]})")
        for key, _ in MATERIALS:
            mpath = f"{FOLDER}/M_LundenNut{key}"
            if not pp.ASSETS.does_asset_exist(mpath):
                raise RuntimeError(f"Missing {mpath}")
        u.log(f"LUNDEN_SQUIRREL_NUTS_OK checked {PATH} ({signature[:12]})")
        return
    if not force and pp.ASSETS.does_asset_exist(PATH):
        stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP)
        if stored == signature:
            u.log(f"LUNDEN_SQUIRREL_NUTS_OK up to date ({signature[:12]})")
            return
    mats = {key: colour_material(key, hex_colour) for key, hex_colour in MATERIALS}
    build_blueprint(mats, signature)
    u.log(f"LUNDEN_SQUIRREL_NUTS_OK built {PATH} ({signature[:12]})")


if __name__ == "__main__":
    main(sys.argv[1:])
