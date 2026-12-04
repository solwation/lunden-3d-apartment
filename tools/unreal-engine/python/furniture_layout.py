"""Build the shared layout viewer and editor for an independent L1007 furnishing (#2339)."""

import hashlib
from pathlib import Path
import sys

import unreal as u

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_network as network
from build_network_peers import split, string_eq
import furniture_edit_graph as edits
import furniture_fabric_assets as fabric_assets
import furniture_fabric_graph as fabric
import furniture_preview as preview
import player_parts as pp

DIR = "/Game/Lunden/Furniture"
ACTOR = DIR + "/BP_LundenFurnitureLayout"
TABLE = DIR + "/ST_LundenFurnitureLayout"
GHOST_MATERIAL = "/Game/Lunden/Generated/Interaction/Furniture/M_LundenFurniturePreview"
ME = pp.class_path(ACTOR) + ":"
NET = pp.class_path(network.COMPONENT) + ":"
S, K, T = network.S, network.K, network.T
ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
REVISION = BP.get_basic_type_by_name("int64")
OBJECT_REF = BP.get_object_reference_type(u.Object.static_class())
ACTOR_REF = BP.get_object_reference_type(u.Actor.static_class())
FUNCTIONS = ("ApplyLayoutRow", "SyncFurnitureLayout") + edits.FUNCTIONS + preview.FUNCTIONS + fabric.FUNCTIONS
SPEC_TAG = "Lunden.FurnitureLayout"
# Only furniture that can move independently gets bound until attachments, player rest
# anchors and the powered fixtures can follow their owning pieces.
BOUND_PIECES = ("f-zzplant-0-0.37-11.4-0-0",)


def build_graphs(bp):
    pp.variables(bp, {
        "FurnitureId": pp.STRING, "FurnitureActor": ACTOR_REF, "LayoutAsset": OBJECT_REF,
        "LayoutTable": pp.NAME, "LastPacket": pp.STRING, "PieceRevision": REVISION,
        **edits.VARIABLES, **preview.VARIABLES, **fabric.VARIABLES,
    })
    for field in ("FurnitureId", "FurnitureActor", "FurnitureParts", "PreviewRoot", "PreviewParts",
                  "FloorZ", "FloorLift", "PlanMax", "Footprint", "FootprintOffset", "Reach", "Grid", "TurnStep", *fabric.INSTANCE_FIELDS):
        BP.set_blueprint_variable_instance_editable(bp, field, True)
    g, p = pp.function(bp, "ApplyLayoutRow", [("Row", pp.STRING)])
    fields = split(g, p["Row"], "\t")
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=fields)
    g.branch(g.op("EqualEqual_IntInt", A=count, B=9))
    g.branch(string_eq(g, g.item(fields, 0), g.get("FurnitureId")))
    revision = g.pure(S + "Conv_StringToInt64", InString=g.item(fields, 1))
    g.branch(g.op("Greater_Int64Int64", A=revision, B=g.get("PieceRevision")))
    target = g.get("FurnitureActor")
    g.branch(g.pure(K + "IsValid", Object=target))
    numbers = [g.pure(S + "Conv_StringToDouble", InString=g.item(fields, index)) for index in range(2, 9)]
    location = g.op("MakeVector", **dict(zip(("X", "Y", "Z"), numbers[:3])))
    quat = g.op("MakeQuat", **dict(zip(("X", "Y", "Z", "W"), numbers[3:])))
    rotation = g.op("Quat_Rotator", Q=quat)
    change = g.run("Actor:K2_SetActorLocationAndRotation", target=target, NewLocation=location,
                   NewRotation=rotation, bSweep=False, bTeleport=True)
    g.branch(pp.out(change, "ReturnValue"))
    g.set("PieceRevision", revision)

    g, _ = pp.function(bp, "SyncFurnitureLayout")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    connection = network.component(g, pawn, network.COMPONENT)
    folder = g.get("SessionPath", pp.class_path(network.COMPONENT), connection)
    g.branch(g.op("Not_PreBool", A=network.empty(g, folder)))
    g.run(NET + "WritePacket", target=connection, Packet="furniture")
    path = network.join(g, [folder, "/furniture.csv"])
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    table = g.get("LayoutTable")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=path))
    packet = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet")
    g.branch(g.op("Not_PreBool", A=string_eq(g, packet, g.get("LastPacket"))))
    g.set("LastPacket", packet)
    row, _, _ = g.loop(split(g, packet, "\n"))
    g.run(ME + "ApplyLayoutRow", Row=row)

    edits.build_request(bp)
    preview.visibility(bp)
    preview.aim(bp)
    preview.destination(bp)
    fabric.build(bp)
    preview.use(bp)
    edits.build_results(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="SyncFurnitureLayout", Time=3.0, bLooping=True)
    g.run(K + "K2_SetTimer", FunctionName="SyncFabric", Time=3.0, bLooping=True)
    g.run(K + "K2_SetTimer", FunctionName="PollEdit", Time=0.15, bLooping=True, bMaxOncePerFrame=True)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 560)
    g.run(ME + "RefreshPreview")


def build():
    sources = (Path(__file__), Path(edits.__file__), Path(preview.__file__), Path(fabric.__file__))
    spec = hashlib.sha256(b"".join(source.read_bytes() for source in sources).replace(b"\r\n", b"\n")).hexdigest()
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    string_table = ASSETS.load_asset(TABLE) if ASSETS.does_asset_exist(TABLE) else None
    if existing and string_table and ASSETS.get_metadata_tag(existing, SPEC_TAG) == spec:
        return existing.generated_class()
    tools = u.AssetToolsHelpers.get_asset_tools()
    if not string_table:
        string_table = tools.create_asset(TABLE.rsplit("/", 1)[1], DIR, u.StringTable, u.StringTableFactory())
        if not string_table or not ASSETS.save_loaded_asset(string_table, only_if_is_dirty=False):
            raise RuntimeError(f"Could not save {TABLE}")
    if existing:
        bp = pp.fresh_component(ACTOR, FUNCTIONS)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        bp = tools.create_asset(ACTOR.rsplit("/", 1)[1], DIR, u.Blueprint, factory)
        if not bp:
            raise RuntimeError(f"Could not create {ACTOR}")
    build_graphs(bp)
    pp.compiled(bp)
    default = u.get_default_object(bp.generated_class())
    default.set_editor_property("LayoutAsset", string_table)
    default.set_editor_property("LayoutTable", u.StringTableLibrary.get_table_id(string_table))
    ASSETS.set_metadata_tag(bp, SPEC_TAG, spec)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {ACTOR}")
    return bp.generated_class()


def ghost_material():
    material = ASSETS.load_asset(GHOST_MATERIAL) if ASSETS.does_asset_exist(GHOST_MATERIAL) else None
    if material:
        return material
    folder, name = GHOST_MATERIAL.rsplit("/", 1)
    material = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if not material:
        raise RuntimeError("Could not create the shared furniture preview material")
    material.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    edit = u.MaterialEditingLibrary
    tint = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -240, 0)
    tint.set_editor_property("constant", u.LinearColor(1, 1, 1, 1))
    fade = edit.create_material_expression(material, u.MaterialExpressionConstant, -240, 170)
    fade.set_editor_property("r", .35)  # src/rearrange.js ghostMat
    if not (edit.connect_material_property(tint, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            and edit.connect_material_property(fade, "", u.MaterialProperty.MP_OPACITY)):
        raise RuntimeError("Could not build the shared furniture preview material")
    edit.recompile_material(material)
    if not ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save the shared furniture preview material")
    return material


def preview_parts(actors, model, originals, material):
    root = actors.spawn_actor_from_class(u.StaticMeshActor, model.get_actor_location(), model.get_actor_rotation())
    root.set_actor_label("Furniture preview " + model.get_actor_label())
    root.tags = [u.Name("layout:preview")]
    root.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    root.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    root.set_actor_transform(model.get_actor_transform(), False, True)
    copies = []
    for actor in originals:
        source = actor.get_component_by_class(u.StaticMeshComponent)
        if not source or not source.static_mesh:
            continue
        copy = actors.spawn_actor_from_class(u.StaticMeshActor, actor.get_actor_location(), actor.get_actor_rotation())
        copy.set_actor_label("Furniture preview " + actor.get_actor_label())
        copy.tags = [u.Name("layout:preview")]
        component = copy.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_static_mesh(source.static_mesh)
        copy.set_actor_transform(source.get_world_transform(), False, True)
        component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        component.set_editor_property("cast_shadow", False)
        component.set_editor_property("disallow_nanite", True)  # The preview uses a translucent material.
        for index in range(component.get_num_materials()):
            component.set_material(index, material)
        copy.set_actor_hidden_in_game(True)
        keep = u.AttachmentRule.KEEP_WORLD
        copy.attach_to_actor(root, "", keep, keep, keep, False)
        copies.append(copy)
    if not copies:
        raise RuntimeError("No visible parts for the shared furniture preview")
    return root, copies


def bind(actors, by_id, measurements):
    furniture = {row["webId"]: row for row in measurements["furnishing"]["items"] if row["kind"] == "furniture"}
    cls = build()
    material = ghost_material()
    carry = measurements["interaction"]["carry"]
    plan = measurements["plan"]["size"]
    for web_id in BOUND_PIECES:
        row = furniture.get(web_id)
        if not row or row["zone"] != "l1007" or row["id"] not in by_id:
            raise RuntimeError(f"Could not find imported layout furniture {web_id}")
        model = by_id[row["id"]]
        originals = [model, *model.get_attached_actors(recursively_include_attached_actors=True)]
        for actor in originals:
            for component in actor.get_components_by_class(u.SceneComponent):
                component.set_mobility(u.ComponentMobility.MOVABLE)
        receiver = actors.spawn_actor_from_class(cls, u.Vector(), u.Rotator())
        receiver.set_actor_label("Shared furniture layout " + web_id)
        receiver.set_editor_property("FurnitureId", web_id)
        receiver.set_editor_property("FurnitureActor", model)
        root, copies = preview_parts(actors, model, originals, material)
        centre, extent = model.get_actor_bounds(False, True)
        floor = carry["floors"][0]["unreal"][2]
        origin = model.get_actor_location()
        props = {
            "FurnitureParts": originals, "PreviewRoot": root, "PreviewParts": copies,
            "FloorZ": floor, "FloorLift": origin.z - floor,
            "PlanMax": u.Vector(100 * plan["x"], 100 * plan["z"], 0),
            "Footprint": u.Vector(max(extent.x, 4), max(extent.y, 4), 4),
            "FootprintOffset": model.get_actor_rotation().quaternion().unrotate_vector(
                u.Vector(centre.x - origin.x, centre.y - origin.y, floor - origin.z + 8)),
            "Reach": 600.0,  # src/config.js REARRANGE.reach, converted to centimetres
            "Grid": carry["floorGrid"],
            "TurnStep": -carry["turn"],  # the exported Unreal basis reflects the web's positive Y rotation
        }
        for key, value in props.items():
            receiver.set_editor_property(key, value)
        if material_spec := measurements["interaction"].get("furnitureMaterials"):
            fabric_assets.bind(receiver, by_id, material_spec)
        u.log(f"LUNDEN_FURNITURE_LAYOUT {web_id}: bound {row['id']}")


def build_player_input():
    # Build the receiver first, so rebuilding the ordinary controller can resolve TryFurniture.
    build()
    from build_pilot_doors import DOOR, controller_class
    door = u.load_class(None, DOOR)
    if not door:
        raise RuntimeError("The ordinary player door controller is required")
    controller_class(door, "/Game/Lunden/Player/BP_LundenPlayerController")
    u.log("LUNDEN_FURNITURE_INPUT_OK")


if __name__ == "__main__":
    build_player_input()
