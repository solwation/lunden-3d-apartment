"""#2652 (part of #2342): the web's bed care (src/bedcare.js) for the Windows game, shared as the web's LifeParts `beds`.

    run-python.ps1 tools/unreal-engine/python/build_bedcare.py [<measurements.json>] [--force | --check]

The export (tools/unreal-engine/export-bedcare.js) runs the web's own BedCare: six care units (the double bed, the daybed
and the four bunk berths) with the web's ids (`<movable id>:bed:<k>`), the exported nodes that are each unit's duvet and
the same duvets rumpled by the web's `preview(1)`, in Unreal world centimetres. Builds under /Game/Lunden/BedCare/:
  SM_LundenBedRumpled_<n>  one static mesh per duvet node, the rumpled duvet (vertices in world cm, pivot at the origin).
  BPC_LundenBedCare        character component (player-extensions.json row BedCare):
    Restore(): once the beds' part actors and the profile are there, an overlay StaticMeshComponent per duvet node on
      that node's actor (world identity, no collision, hidden) and the profile's rumpled units (KitchenValues
      l1007.bed.rumpled.<unit id>, as the web keeps x.beds in the home record).
    Apply(): a rumpled unit's duvet nodes are hidden and their overlays shown with the node's current material.
    Watch(): every 0.1 s, a rest that begins on a lie spot of a unit (BPC_LundenRest.Spot) rumples it (rest.onBegin).
    TryMake(Index) -> Used: BPC_LundenRest.Use calls it with the picked spot before lying down: a rumpled unit's spot
      with an empty hand starts the web's makeBed (BED_CARE.seconds); Finish() makes it, saves it and completes the
      daily task goal makeBed.bed on the controller's BPC_LundenTasks (src/tasks.js bedMade).
    CleanUp(Everything): #2837, the larger chat cleaning code: every rumpled unit made but the one lain in, saved.
    The shared part (src/lifeshare.js `beds`, the web's x.beds list of rumpled ids): the launcher's SharedRoom writes the
      room's word as `bed welcomes rev has [id ...]` and sends `shared\\tlx\\tbeds\\t<ids>`; as on the web the room's word
      replaces ours at a welcome and is saved, a room without a word is told ours, each later change of ours is told
      (LIFE_SYNC.partEvery), and ids this game has no unit for are kept and told back.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
from build_network import join  # noqa: E402
from build_network_peers import string_eq, split, local_value  # noqa: E402

ROOT = "/Game/Lunden/BedCare"
COMPONENT = ROOT + "/BPC_LundenBedCare"
ME = pp.class_path(COMPONENT) + ":"
PROFILE = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
DATA = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
REST = "/Game/Lunden/Player/BPC_LundenRest"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
RC = pp.class_path(ROOM)
TEMPLATE = "/Engine/BasicShapes/Plane"  # a duplicated stock mesh gives a valid asset with one material slot (hand_arm.py)
SPEC_TAG = "Lunden.BedCareSpec"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
SAVE_MAP = "KitchenValues"
RUMPLED = "l1007.bed.rumpled."  # + the unit id
UNSENT = "?"
PART_EVERY = .5  # s: LIFE_SYNC.partEvery
WATCH_SECONDS = .1  # how often the rest is looked at (assumption; a rest's entry glide takes REST.move = 0.45 s)
TASK, GOAL = "makeBed", "bed"  # src/tasks.js: if (kind === 'bedMade') this.completeGoal('makeBed', 'bed')
MAP = "/Script/Engine.BlueprintMapLibrary:"
K = "KismetSystemLibrary:"
A = "KismetArrayLibrary:"
S = "KismetStringLibrary:"
G = "GameplayStatics:"
STRINGS = pp.array(pp.STRING)
MESH = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
PART = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
FUNCTIONS = ("SetLoft", "FindNodes", "MakeParts", "Apply", "Restore", "StoreProfile", "Rumple", "Watch", "TryMake", "Finish",
             "WireIds", "Signature", "LoadShared", "SetManual", "Tell", "StepShared", "OfflineShared", "SyncShared",
             "CleanUp")
ASSETS = u.EditorAssetLibrary


def read_spec(m):
    spec = m["interaction"].get("bedCare")
    if not spec or not spec["units"]:
        raise RuntimeError("The export has no bed care (export-bedcare.js, an L1007 export)")
    spots = m["spawn"]["rest"]["spots"]
    units = spec["units"]
    ids = [x["id"] for x in units]
    if len(set(ids)) != len(ids) or any(not x["rumpled"] for x in units):
        raise RuntimeError("Each care unit needs one id and its duvet")
    spot_unit = []
    for s in spots:
        found = [i for i, x in enumerate(units) if s["kind"] == "lie" and s["item"] == x["item"]
                 and (x["berth"] < 0 or x["berth"] == s["index"])]
        if len(found) > 1:
            raise RuntimeError(f"A lie spot of {s['item']} rumples more than one unit")
        spot_unit.append(found[0] if found else -1)
    lie = {s["item"] for s in spots if s["kind"] == "lie"}
    missing = [x["id"] for i, x in enumerate(units) if i not in spot_unit]
    if missing or lie - {x["item"] for x in units}:
        raise RuntimeError(f"Every care unit needs a lie spot and every lie spot a unit: {missing} {sorted(lie)}")
    return spec, spot_unit


def save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def mesh(name, data):
    """The rumpled duvet: the export's world-cm corners, normals and uv (as the GLB), wound for Unreal's frame."""
    path = ROOT + "/" + name
    # (an existing mesh is rebuilt in place: deleting a referenced asset makes the editor scan every package, minutes each)
    sm = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else ASSETS.duplicate_asset(TEMPLATE, path)
    if not sm:
        raise RuntimeError("Could not create " + path)
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, sm.get_editor_property("static_materials")[0].get_editor_property("material_slot_name"))
    corners = []
    p, n, t = data["position"], data["normal"], data["uv"]
    for i in range(len(p) // 3):
        vertex = desc.create_vertex()
        desc.set_vertex_position(vertex, u.Vector(p[3 * i], p[3 * i + 1], p[3 * i + 2]))
        corner = desc.create_vertex_instance(vertex)
        if hasattr(desc, "set_vertex_instance_normal"):
            desc.set_vertex_instance_normal(corner, u.Vector(n[3 * i], n[3 * i + 1], n[3 * i + 2]))
        desc.set_vertex_instance_uv(corner, u.Vector2D(t[2 * i], t[2 * i + 1]))
        corners.append(corner)
    tri = data["triangles"]
    for i in range(0, len(tri), 3):
        # (three's corner order: the export's axis swap mirrors the frame and Unreal's front faces wind the other way
        # than three's, so the two cancel; the camera-frame hand of hand_arm.py is a different case)
        desc.create_triangle(group, [corners[tri[i]], corners[tri[i + 1]], corners[tri[i + 2]]])
    sm.build_from_static_mesh_descriptions([desc], False, False)
    save(sm)
    return sm


def is_valid(g, obj):
    return g.pure(K + "IsValid", Object=obj)


def profile(g):
    return g.pure(PROFILE + ":LoadSave", result="Save")


def key(g, ident):
    return g.pure(S + "Concat_StrStr", A=RUMPLED, B=ident)


def rumpled(g, unit):
    return g.pure(A + "Array_Contains", TargetArray=g.get("Rumpled"), ItemToFind=g.item(g.get("UnitIds"), unit))


def loft_rows(units, spot_unit):
    """Use the upper berth's stable rest/network index. Each frame has independent linen."""
    rows = []
    for top, unit in enumerate(units):
        if not unit["id"].startswith("f-bunk-") or unit["berth"] != 1:
            continue
        base = unit["id"].removesuffix(":bed:1")
        bottom = next(i for i, u in enumerate(units) if u["id"] == base + ":bed:0")
        rows.append((base + ":loft:0", spot_unit.index(top), spot_unit.index(bottom)))
    return rows


def install_lofts(bp):
    # Furniture supplies both baked poses, so no additional deformation or duplicated overlay.
    g, p = pp.function(bp, "SetLoft", [("Upper", pp.INT), ("Active", pp.BOOL),
                                      ("Flat", ACTOR), ("Folded", ACTOR)])
    n = local_value(g, "Row", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("LoftUpper"), ItemToFind=p["Upper"]))
    g.branch(g.op("GreaterEqual_IntInt", A=n, B=0))
    for name, value in (("LoftFlat", "Flat"), ("LoftFolded", "Folded"), ("LoftActive", "Active")):
        g.run(A + "Array_Set", TargetArray=g.get(name), Index=n, Item=p[value], bSizeToFit=True)
    for name, alternate in (("LoftUpper", g.item(g.get("LoftUnits"), n)), ("LoftLower", -1)):
        index = g.item(g.get(name), n)
        unit = g.op("SelectInt", A=alternate, B=g.item(g.get("OriginalUnits"), index), bPickA=p["Active"])
        g.run(A + "Array_Set", TargetArray=g.get("SpotUnit"), Index=index, Item=unit, bSizeToFit=False)
    g.run(ME + "Apply")


def install_state(bp):
    # FindNodes() -> Found: every duvet node's actor is in the world (the L1007 level streams in after BeginPlay)
    g, _ = pp.function(bp, "FindNodes", outputs=[("Found", pp.BOOL)])
    tag, _, done = g.loop(g.get("PieceNodes"))
    actors = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag)
    there = g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=actors), B=0))
    g.fork(there, 450).ret(Found=False)
    g.fork(done, 700).ret(Found=True)

    # MakeParts(): per duvet node its original mesh component and a hidden overlay with the rumpled duvet
    g, _ = pp.function(bp, "MakeParts")
    tag, j, _ = g.loop(g.get("PieceNodes"))
    actor = g.item(g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag), 0)
    original = g.cast(g.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent"),
                      ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
    g.run(A + "Array_Add", TargetArray=g.get("OrigParts"), NewItem=original)
    add = g.node_of("Actor:AddComponentByClass", target=actor, Class="/Script/Engine.StaticMeshComponent",
                    bManualAttachment=True, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
    part = g.cast(pp.out(add, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
    g.run("SceneComponent:SetMobility", target=part, NewMobility="Movable")
    g.run("SceneComponent:K2_SetWorldTransform", target=part, NewTransform=g.op("MakeTransform", Scale="1,1,1"),
          bSweep=False, bTeleport=True)
    g.run("SceneComponent:K2_AttachToComponent", target=part, Parent=original, SocketName="None", LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)  # (#2845: follows a moved bed)
    g.run("StaticMeshComponent:SetStaticMesh", target=part, NewMesh=g.item(g.get("PieceMeshes"), j))
    g.run("PrimitiveComponent:SetCollisionEnabled", target=part, NewType="NoCollision")
    g.run("SceneComponent:SetVisibility", target=part, bNewVisibility=False, bPropagateToChildren=False)
    g.run(A + "Array_Add", TargetArray=g.get("OverParts"), NewItem=part)

    # Apply(): a rumpled unit's duvet nodes show the overlay instead, with the node's material of the moment
    g, _ = pp.function(bp, "Apply")
    part, j, done = g.loop(g.get("OverParts"))
    original = g.item(g.get("OrigParts"), j)
    g.branch(g.op("BooleanAND", A=is_valid(g, part), B=is_valid(g, original)))
    on = local_value(g, "On", pp.BOOL, rumpled(g, g.item(g.get("PieceUnit"), j)))
    g.run("PrimitiveComponent:SetMaterial", target=part, ElementIndex=0,
          Material=g.pure("PrimitiveComponent:GetMaterial", target=original, ElementIndex=0))
    g.run("SceneComponent:SetVisibility", target=part, bNewVisibility=on, bPropagateToChildren=False)
    g.run("SceneComponent:SetVisibility", target=original, bNewVisibility=g.op("Not_PreBool", A=on), bPropagateToChildren=False)

    # The receiver hides the original bed actors. Reapply the two loft poses on every
    # local change, restore and shared packet, including changes while a bed is dormant.
    g = g.fork(done, 750)
    flat, n, _ = g.loop(g.get("LoftFlat"))
    folded = g.item(g.get("LoftFolded"), n)
    g.branch(g.op("BooleanAND", A=is_valid(g, flat), B=is_valid(g, folded)))
    off = g.op("Not_PreBool", A=g.item(g.get("LoftActive"), n))
    used = rumpled(g, g.item(g.get("LoftUnits"), n))
    g.run("Actor:SetActorHiddenInGame", target=flat, bNewHidden=g.op("BooleanOR", A=off, B=used))
    g.run("Actor:SetActorHiddenInGame", target=folded,
          bNewHidden=g.op("BooleanOR", A=off, B=g.op("Not_PreBool", A=used)))

    # Restore(): 4 Hz until the beds and the profile are there
    g, _ = pp.function(bp, "Restore")
    g.branch(g.pure(ME + "FindNodes", result="Found"))
    # #2845: the overlays are made in world cm, so before the shared layout (3 s, BP_LundenFurnitureLayout) can move a bed
    made = g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("OverParts")), B=0))
    g.run(ME + "MakeParts")
    g = g.fork(made, 300)
    loaded = profile(g)
    g.branch(is_valid(g, loaded))
    g.set("Profile", g.get("PlayerId", DATA, loaded))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Profile"))))
    g.run(K + "K2_ClearTimer", FunctionName="Restore")
    values = g.get(SAVE_MAP, DATA, loaded)
    ident, _, done = g.loop(g.get("UnitIds"))
    mark = g.node_of(MAP + "Map_Find", TargetMap=values, Key=key(g, ident))
    g.branch(g.op("Greater_DoubleDouble", A=pp.out(mark, "Value"), B=.5))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Rumpled"), NewItem=ident)
    g = g.fork(done, 600)
    g.run(ME + "Apply")
    g.set("Ready", True)

    # StoreProfile(): every unit's state, read just before writing so the kitchen's and the plants' keys survive
    g, _ = pp.function(bp, "StoreProfile")
    saved = profile(g)
    g.branch(is_valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", DATA, saved), B=g.get("Profile")))
    values = g.get(SAVE_MAP, DATA, saved)
    ident, _, done = g.loop(g.get("UnitIds"))
    on = g.pure(A + "Array_Contains", TargetArray=g.get("Rumpled"), ItemToFind=ident)
    g.run(MAP + "Map_Add", TargetMap=values, Key=key(g, ident), Value=g.op("SelectFloat", A=1.0, B=0.0, bPickA=on))
    g.fork(done, 500).run(PROFILE + ":WriteSave", Save=saved)

    # Rumple(Unit): src/bedcare.js rest.onBegin on a lie spot
    g, p = pp.function(bp, "Rumple", [("Unit", pp.INT)])
    g.branch(g.op("Not_PreBool", A=rumpled(g, p["Unit"])))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Rumpled"), NewItem=g.item(g.get("UnitIds"), p["Unit"]))
    g.run(ME + "Apply")
    g.run(ME + "StoreProfile")

    # Watch(): the rest that begins (BPC_LundenRest.Spot changes to a unit's lie spot)
    g, _ = pp.function(bp, "Watch")
    g.branch(g.get("Ready"))
    rest = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"),
                                       ComponentClass=pp.class_path(REST)), REST)
    spot = g.get("Spot", pp.class_path(REST), rest)
    g.branch(g.op("NotEqual_IntInt", A=spot, B=g.get("LastSpot")))
    g.set("LastSpot", spot)
    g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("LastSpot"), B=0),
                  B=g.op("Less_IntInt", A=g.get("LastSpot"), B=g.pure(A + "Array_Length", TargetArray=g.get("SpotUnit")))))
    unit = g.item(g.get("SpotUnit"), g.get("LastSpot"))
    g.branch(g.op("GreaterEqual_IntInt", A=unit, B=0))
    g.run(ME + "Rumple", Unit=g.item(g.get("SpotUnit"), g.get("LastSpot")))


def install_make(bp):
    # TryMake(Index) -> Used: the makeBed action instead of lying down (src/bedcare.js aim / makeBed check)
    g, p = pp.function(bp, "TryMake", [("Index", pp.INT)], [("Used", pp.BOOL)])
    idle = g.branch(g.pure(K + "K2_IsTimerActive", FunctionName="Finish"))
    g.ret(Used=True)  # (a press while making changes nothing)
    g = g.fork(idle, 400)
    inside = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=p["Index"], B=0),
                  B=g.op("Less_IntInt", A=p["Index"], B=g.pure(A + "Array_Length", TargetArray=g.get("SpotUnit"))))
    no = g.branch(g.op("BooleanAND", A=g.get("Ready"), B=inside))
    g.fork(no, 650).ret(Used=False)
    unit = local_value(g, "Unit", pp.INT, g.item(g.get("SpotUnit"), p["Index"]))
    no = g.branch(g.op("GreaterEqual_IntInt", A=unit, B=0))
    g.fork(no, 850).ret(Used=False)
    made = g.branch(rumpled(g, unit))  # a made bed: lie down as usual
    g.fork(made, 1050).ret(Used=False)
    # the hand holds something: no making (heldItem() -> 'Lägg ifrån dig det du håller'; aim() lets the lie win)
    hand = g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"), ComponentClass=pp.class_path(HAND))
    absent = g.branch(is_valid(g, hand))
    typed = pp.cast_component(g, hand, HAND)
    full = g.op("BooleanOR", A=g.op("GreaterEqual_IntInt", A=g.get("Held", pp.class_path(HAND), typed), B=0),
                B=g.get("SheetHeld", pp.class_path(HAND), typed))  # #2340: heldItem() is the drawing too
    empty = g.branch(g.op("Not_PreBool", A=full))
    g.fork(empty, 1250).ret(Used=False)
    start = g.at(g.g.add_branch_node())
    pp.feed(start, "Condition", True)
    pp.link(absent, pp.inp(start, "execute"))
    pp.link(g.exec, pp.inp(start, "execute"))
    g = g.fork(pp.out(start, "then"), 1450)
    g.set("JobUnit", unit)
    g.run(K + "K2_SetTimer", FunctionName="Finish", Time=g.get("Seconds"), bLooping=False)
    g.ret(Used=True)

    # Finish(): makeBed's commit: the unit made, saved, told; the daily task's goal (bedMade)
    g, _ = pp.function(bp, "Finish")
    g.run(A + "Array_RemoveItem", TargetArray=g.get("Rumpled"), Item=g.item(g.get("UnitIds"), g.get("JobUnit")))
    g.run(ME + "Apply")
    g.run(ME + "StoreProfile")
    g.set("Made", g.op("Add_IntInt", A=g.get("Made"), B=1))
    pc = g.pure(G + "GetPlayerController", PlayerIndex=0)
    g.branch(is_valid(g, pc))
    tasks = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(TASKS))
    g.branch(is_valid(g, tasks))
    typed = pp.cast_component(g, tasks, TASKS)
    g.run(pp.class_path(TASKS) + ":CompleteGoal", target=typed, Task=TASK, Goal=GOAL)


def install_shared(bp):
    """The web's LifeParts `beds` part, as build_watering.py's `watering` (#2650)."""
    g, _ = pp.function(bp, "WireIds", outputs=[("Ids", STRINGS)])
    g.run(A + "Array_Clear", TargetArray=g.get("WireOut"))
    ident, _, done = g.loop(g.get("UnitIds"))
    g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("Rumpled"), ItemToFind=ident))
    g.run(A + "Array_Add", TargetArray=g.get("WireOut"), NewItem=ident)
    g = g.fork(done, 500)
    g.run(A + "Array_Append", TargetArray=g.get("WireOut"), SourceArray=g.get("ForeignIds"))
    g.ret(Ids=g.get("WireOut"))

    g, _ = pp.function(bp, "Signature", outputs=[("Sig", pp.STRING)])
    g.ret(Sig=g.pure(S + "JoinStringArray", SourceArray=g.pure(ME + "WireIds", result="Ids"), Separator="\t"))

    # LoadShared(Fields): a `bed welcomes rev 1 [id ...]` row is the room's word (LifeParts.put; the web's load)
    g, p = pp.function(bp, "LoadShared", [("Fields", STRINGS)])
    g.run(A + "Array_Clear", TargetArray=g.get("Rumpled"))
    g.run(A + "Array_Clear", TargetArray=g.get("ForeignIds"))
    ident, i, done = g.loop(p["Fields"])
    g.branch(g.op("Greater_IntInt", A=i, B=3))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=ident)))
    known = g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("UnitIds"), ItemToFind=ident))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Rumpled"), NewItem=ident)
    g.fork(known, 450).run(A + "Array_AddUnique", TargetArray=g.get("ForeignIds"), NewItem=ident)
    g = g.fork(done, 700)
    g.run(ME + "Apply")
    g.run(ME + "StoreProfile")
    g.set("LastSig", g.pure(ME + "Signature", result="Sig"))
    g.set("SharedLoads", g.op("Add_IntInt", A=g.get("SharedLoads"), B=1))

    g, p = pp.function(bp, "SetManual", [("On", pp.BOOL)])
    g.set("Manual", p["On"])

    g, p = pp.function(bp, "Tell", [("Command", pp.STRING)], [("Sent", pp.BOOL)])
    real = g.branch(g.get("Manual"))
    g.ret(Sent=True)
    g = g.fork(real, 400)
    g.ret(Sent=g.pure(RC + ":SendShared", g.get("Room"), result="Sent", Command=p["Command"]))

    # StepShared(Packet): the launcher's Shared rows (LifeParts.receive), then ours if it changed (LifeParts.update)
    g, p = pp.function(bp, "StepShared", [("Packet", pp.STRING)])
    rows = local_value(g, "Rows", STRINGS, split(g, p["Packet"], "\n"))
    row, _, done = g.loop(rows)
    f = local_value(g, "Fields", STRINGS, split(g, row, "\t"))
    g.branch(g.op("BooleanAND", A=string_eq(g, g.item(f, 0), "bed"),
                  B=g.op("GreaterEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=4)))
    rev = g.pure(S + "Conv_StringToInt", InString=g.item(f, 2))
    has = string_eq(g, g.item(f, 3), "1")
    same = g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(f, 1), B=g.get("RoomSeen")))
    g.set("RoomSeen", g.item(f, 1))
    g.set("SeenRev", rev)
    g.set("Live", True)
    g.set("LastSig", UNSENT)
    g.branch(has)
    g.run(ME + "LoadShared", Fields=f)
    later = g.fork(same, 900)
    later.branch(later.op("Greater_IntInt", A=rev, B=later.get("SeenRev")))
    later.set("SeenRev", rev)
    later.branch(has)
    later.run(ME + "LoadShared", Fields=f)
    g = g.fork(done, 1300)
    g.branch(g.get("Live"))
    sig = local_value(g, "Sig", pp.STRING, g.pure(ME + "Signature", result="Sig"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=sig, B=g.get("LastSig")))
    now = g.pure(G + "GetRealTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("SentAt")), B=PART_EVERY))
    command = g.op("SelectString", A="shared\tlx\tbeds",
                   B=join(g, ["shared\tlx\tbeds\t", sig]), bPickA=g.pure(S + "IsEmpty", InString=sig))
    g.branch(g.pure(ME + "Tell", result="Sent", Command=command))
    g.set("LastSig", sig)
    g.set("SentAt", now)
    g.run(A + "Array_Add", TargetArray=g.get("SentShared"), NewItem=command)

    g, _ = pp.function(bp, "OfflineShared")
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("RoomSeen"), B=""))
    g.set("RoomSeen", "")
    g.set("Live", False)

    g, _ = pp.function(bp, "SyncShared")
    g.branch(g.get("Ready"))
    g.branch(g.op("Not_PreBool", A=g.get("Manual")))  # (the PIE test feeds StepShared itself)
    known = g.branch(g.op("Not_PreBool", A=is_valid(g, g.get("Room"))))
    owner = g.pure("ActorComponent:GetOwner")
    g.set("Room", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=owner, ComponentClass=RC), ROOM))
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    pp.link(known, pp.inp(after, "execute"))
    g.branch(is_valid(g, g.get("Room")))
    offline = g.branch(g.get("Joined", RC, g.get("Room")))
    g.run(ME + "StepShared", Packet=g.get("Previous", RC, g.get("Room")))
    g.fork(offline, 600).run(ME + "OfflineShared")


def install_clean(bp):
    """#2837: CleanUp(Everything): the larger chat cleaning code's beds (src/cheatclean.js cleanEverything: every unmade
    unit made, not the one lain in, no task credit); the smaller code leaves the beds. Saved; SyncShared tells the room."""
    g, p = pp.function(bp, "CleanUp", [("Everything", pp.BOOL)])
    g.branch(g.op("BooleanAND", A=g.get("Ready"), B=p["Everything"]))
    rest = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"),
                                       ComponentClass=pp.class_path(REST)), REST)
    spot = g.get("Spot", pp.class_path(REST), rest)
    last = g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("SpotUnit")), B=1)
    inside = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=spot, B=0), B=g.op("LessEqual_IntInt", A=spot, B=last))
    lying = local_value(g, "Lying", pp.INT, g.op("SelectInt", A=g.item(g.get("SpotUnit"), g.op("Clamp", Value=spot, Min=0, Max=last)),
                                                 B=-1, bPickA=inside))
    ident, j, done = g.loop(g.get("UnitIds"))
    g.branch(g.op("NotEqual_IntInt", A=j, B=lying))
    g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("SpotUnit"), ItemToFind=j))
    g.run(A + "Array_RemoveItem", TargetArray=g.get("Rumpled"), Item=ident)
    g = g.fork(done, 500)
    g.run(ME + "Apply")
    g.run(ME + "StoreProfile")


def build(spec, spot_unit):
    for path in (REST, HAND, TASKS, ROOM, DATA.split(".")[0]):
        if not ASSETS.does_asset_exist(path):
            raise RuntimeError("Missing bed care dependency " + path)
    if not ASSETS.does_directory_exist(ROOT):
        ASSETS.make_directory(ROOT)
    pieces = [(i, part) for i, unit in enumerate(spec["units"]) for part in unit["rumpled"]]
    meshes = [mesh(f"SM_LundenBedRumpled_{k}", part) for k, (_, part) in enumerate(pieces)]
    bp = pp.fresh_component(COMPONENT, FUNCTIONS)
    pp.variables(bp, {"UnitIds": STRINGS, "UnitNames": STRINGS, "SpotUnit": pp.array(pp.INT), "PieceUnit": pp.array(pp.INT),
                      "PieceNodes": pp.array(pp.NAME), "PieceMeshes": pp.array(MESH), "Seconds": pp.REAL,
                      "OrigParts": pp.array(PART), "OverParts": pp.array(PART), "Ready": pp.BOOL, "Profile": pp.STRING,
                      "Rumpled": STRINGS, "ForeignIds": STRINGS, "WireOut": STRINGS, "LastSpot": pp.INT, "JobUnit": pp.INT,
                      "Made": pp.INT, "Room": pp.BP.get_object_reference_type(u.load_class(None, RC)), "RoomSeen": pp.STRING,
                      "Live": pp.BOOL, "SeenRev": pp.INT, "LastSig": pp.STRING, "SentAt": pp.REAL, "SentShared": STRINGS,
                      "SharedLoads": pp.INT, "Manual": pp.BOOL})
    pp.variables(bp, {"LoftUpper": pp.array(pp.INT), "LoftLower": pp.array(pp.INT), "LoftUnits": pp.array(pp.INT),
                      "OriginalUnits": pp.array(pp.INT), "LoftFlat": pp.array(ACTOR), "LoftFolded": pp.array(ACTOR),
                      "LoftActive": pp.array(pp.BOOL)})
    install_state(bp)
    install_lofts(bp)
    install_make(bp)
    install_shared(bp)
    install_clean(bp)  # #2837
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Restore", Time=.25, bLooping=True)
    g.run(K + "K2_SetTimer", FunctionName="Watch", Time=WATCH_SECONDS, bLooping=True)
    g.run(K + "K2_SetTimer", FunctionName="SyncShared", Time=.2, bLooping=True)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    units = spec["units"]
    lofts = loft_rows(units, spot_unit)
    for name, value in {
        "UnitIds": [x["id"] for x in units] + [r[0] for r in lofts],
        "UnitNames": [x["name"] for x in units] + ["loftsängen"] * len(lofts),
        "LoftUpper": [r[1] for r in lofts], "LoftLower": [r[2] for r in lofts],
        "LoftUnits": list(range(len(units), len(units) + len(lofts))), "OriginalUnits": spot_unit,
        "SpotUnit": spot_unit, "PieceUnit": [i for i, _ in pieces], "PieceNodes": [u.Name(p["node"]) for _, p in pieces],
        "PieceMeshes": meshes, "Seconds": float(spec["seconds"]), "LastSpot": -1, "JobUnit": -1, "SentAt": -1e9,
        "LastSig": UNSENT,
    }.items():
        defaults.set_editor_property(name, value)
    return bp, len(meshes)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    measurements = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    spec, spot_unit = read_spec(json.loads(measurements.read_text(encoding="utf-8")))
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")
                           + json.dumps({"spec": spec, "spots": spot_unit}, sort_keys=True).encode()).hexdigest()
    asset = ASSETS.load_asset(COMPONENT) if ASSETS.does_asset_exist(COMPONENT) else None
    count = sum(len(x["rumpled"]) for x in spec["units"])
    if asset and ASSETS.get_metadata_tag(asset, SPEC_TAG) == stamp and "--force" not in argv:
        pp.compiled(asset)
        if not all(ASSETS.does_asset_exist(f"{ROOT}/SM_LundenBedRumpled_{k}") for k in range(count)):
            raise RuntimeError("Missing a rumpled duvet mesh: rebuild with --force")
    elif "--check" in argv:
        raise RuntimeError("Rebuild the bed care from the current export")
    else:
        asset, count = build(spec, spot_unit)
        ASSETS.set_metadata_tag(asset, SPEC_TAG, stamp)
        save(asset)
    u.log(f"LUNDEN_BEDCARE_OK units={len(spec['units'])} duvets={count} spec={stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
