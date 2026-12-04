"""Install the clubhouse's first playable level slice and local door portals (#2352)."""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
from build_interaction import DOOR, LISTENER, KIND_BUTTON, interactable, visibility_pick, yaw
from build_network_peers import string_eq

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
FOLDER = "/Game/Lunden/Generated/Clubhouse"
BLUEPRINT = FOLDER + "/BP_LundenClubhouse"
DOOR_ID = "clubhouse-local-enter"
EXIT_ID = "clubhouse-local-exit"
TAG = "clubhouse:2352"
PORTAL_TAG = "clubhouse:portal"
CHARACTER_CLASS = "/Script/Engine.Character"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary


def colour(rgb):
    return u.Color((rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255, 255)


def rgb_linear(rgb):
    def linear(channel):
        c = channel / 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4

    c = colour(rgb)
    return u.LinearColor(linear(c.r), linear(c.g), linear(c.b), 1)


def material(rgb, lit=True):
    name = f"M_Clubhouse_{rgb:06x}" + ("" if lit else "_Sign")
    path = FOLDER + "/" + name
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path)
    result = u.AssetToolsHelpers.get_asset_tools().create_asset(name, FOLDER, u.Material, u.MaterialFactoryNew())
    if not result:
        raise RuntimeError(f"Could not create {path}")
    edit = u.MaterialEditingLibrary
    tint = edit.create_material_expression(result, u.MaterialExpressionConstant3Vector, -250, 0)
    tint.set_editor_property("constant", rgb_linear(rgb))
    if not lit:
        result.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    target = u.MaterialProperty.MP_BASE_COLOR if lit else u.MaterialProperty.MP_EMISSIVE_COLOR
    if not edit.connect_material_property(tint, "", target):
        raise RuntimeError(f"Could not bind clubhouse material {path}")
    if lit:
        roughness = edit.create_material_expression(result, u.MaterialExpressionConstant, -250, 180)
        roughness.set_editor_property("r", .78)
        if not edit.connect_material_property(roughness, "", u.MaterialProperty.MP_ROUGHNESS):
            raise RuntimeError(f"Could not bind roughness for {path}")
    edit.recompile_material(result)
    if not ASSETS.save_loaded_asset(result, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {path}")
    return result


def listener_class():
    base = u.load_class(None, pp.class_path(LISTENER))
    if not base:
        raise RuntimeError("The clubhouse uses the stock interaction listener")
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    bp = ASSETS.load_asset(BLUEPRINT) if ASSETS.does_asset_exist(BLUEPRINT) else None
    if bp and ASSETS.get_metadata_tag(bp, "Lunden.Clubhouse") == signature:
        return bp.generated_class()
    if not bp:
        bp = BP.create_blueprint_asset_with_parent(BLUEPRINT, base)
    if not bp:
        raise RuntimeError("Could not make the clubhouse interaction listener")
    pp.variables(bp, {"Arrival": pp.VEC, "Outside": pp.VEC})
    for name in ("Arrival", "Outside"):
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    event = "OnInteractableChanged"
    if event in [str(name) for name in BP.list_graph_names(bp)]:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, event)
    else:
        graph = pp.GRAPH.get_graph_editor(BP.add_function_override(bp, event))
    entry = next(n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    graph.remove_nodes([n for n in graph.list_all_nodes() if n != entry])
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    source, ident = pp.out(entry, "Source"), pp.out(entry, "Id")
    entering = string_eq(g, ident, DOOR_ID)
    leaving = string_eq(g, ident, EXIT_ID)
    g.branch(g.op("BooleanOR", A=entering, B=leaving))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=PORTAL_TAG))
    controller = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=controller))
    controlled = g.pure("Controller:K2_GetPawn", controller)
    player = g.cast(controlled, ("CastToCharacter",), u.Character.static_class())
    player_location = g.pure("Actor:K2_GetActorLocation", player)
    door_location = g.pure("Actor:K2_GetActorLocation", source)
    distance = g.op("Vector_Distance", V1=player_location, V2=door_location)
    g.branch(g.op("LessEqual_DoubleDouble", A=distance, B=295))  # camera reach plus body/portal offsets
    movement = g.get("CharacterMovement", CHARACTER_CLASS, player)
    g.branch(g.pure("NavMovementComponent:IsMovingOnGround", movement))
    destination = g.op("SelectVector", A=g.get("Arrival"), B=g.get("Outside"), bPickA=entering)
    start = g.op("Add_VectorVector", A=destination, B="(X=0,Y=0,Z=180)")
    end = g.op("Subtract_VectorVector", A=destination, B="(X=0,Y=0,Z=200)")
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery1",
                  bTraceComplex=False, bIgnoreSelf=True)
    g.branch(pp.out(trace, "ReturnValue"))
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", g.get("CapsuleComponent", CHARACTER_CLASS, player))
    offset = g.op("Add_DoubleDouble", A=half, B=3.0)
    target = g.op("Add_VectorVector", A=pp.out(hit, "ImpactPoint"), B=g.op("MakeVector", Z=offset))
    facing = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=-90)
    moved = g.run("Actor:K2_TeleportTo", player, DestLocation=target, DestRotation=facing)
    g.branch(pp.out(moved, "ReturnValue"))
    g.run("MovementComponent:StopMovementImmediately", movement)
    g.run("Controller:SetControlRotation", controller, NewRotation=facing)
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, "Lunden.Clubhouse", signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the clubhouse listener")
    return bp.generated_class()


def mark(actor, label, *tags):
    if not actor:
        raise RuntimeError("Could not create clubhouse actor " + label)
    actor.set_actor_label(label)
    actor.tags = list(actor.tags) + [u.Name(value) for value in (TAG, *tags)]
    return actor


def solid(actors, cube, row, index, shared_mats):
    lo, hi = u.Vector(*row["min"]), u.Vector(*row["max"])
    actor = mark(actors.spawn_actor_from_class(u.StaticMeshActor, (lo + hi) / 2),
                 f"Clubhouse {row['role']} {index:03d}", "clubhouse:" + row["role"])
    component = actor.static_mesh_component
    component.set_static_mesh(cube)
    actor.set_actor_scale3d((hi - lo) / 100)
    shade = row["colour"]
    if shade not in shared_mats:
        shared_mats[shade] = material(shade)
    component.set_material(0, shared_mats[shade])
    component.set_collision_profile_name("BlockAll" if row["blocks"] else "NoCollision")
    return actor


def lights(actors, spec, cube):
    for i, row in enumerate(spec["ceilingLights"]):
        at = u.Vector(*row["at"])
        lamp = mark(actors.spawn_actor_from_class(u.PointLight, at - u.Vector(0, 0, 10)),
                    f"Clubhouse ceiling light {i + 1}")
        component = lamp.get_component_by_class(u.PointLightComponent)
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_light_color(rgb_linear(row["colour"]))
        component.set_intensity_units(u.LightUnits.LUMENS)
        component.set_attenuation_radius(455)
        component.set_intensity(1550)
        panel = mark(actors.spawn_actor_from_class(u.StaticMeshActor, at), f"Clubhouse lamp diffuser {i + 1}")
        panel.static_mesh_component.set_static_mesh(cube)
        panel.set_actor_scale3d(u.Vector(.86, .86, .035))
        panel.static_mesh_component.set_material(0, material(row["colour"], lit=False))
        panel.static_mesh_component.set_collision_profile_name("NoCollision")


def signage(actors, spec):
    for row in spec["signs"]:
        angle = 90 if row["facesSouth"] else -90
        actor = mark(actors.spawn_actor_from_class(u.TextRenderActor, u.Vector(*row["at"]), yaw(angle)), row["text"])
        text = actor.get_component_by_class(u.TextRenderComponent)
        text.set_text(u.Text(row["text"]))
        text.set_horizontal_alignment(u.HorizTextAligment.EHTA_CENTER)
        text.set_vertical_alignment(u.VerticalTextAligment.EVRTA_TEXT_CENTER)
        text.set_world_size(row["size"])
        text.set_text_render_color(colour(0x87f5dd))


def validate_scene(actors, spec, listener, door):
    available = actors.get_all_level_actors()
    counted = {tag: [a for a in available if a.actor_has_tag(tag)] for tag in (
        "world-time:shared", "courtyard-cat:Kanel", "clubhouse:listener", PORTAL_TAG, "clubhouse:chairSeat", "clubhouse:screen")}
    for tag in ("world-time:shared", "courtyard-cat:Kanel", "clubhouse:listener", "clubhouse:screen"):
        if len(counted[tag]) != 1:
            raise RuntimeError(f"Expected exactly one {tag} in the main Interaction level, found {len(counted[tag])}")
    seats = sum(row["role"] == "chairSeat" for row in spec["boxes"])
    if len(counted["clubhouse:chairSeat"]) != seats or counted["clubhouse:listener"][0].get_class() != listener:
        raise RuntimeError("The clubhouse's listener and measured seat rows must be present")
    portals = counted[PORTAL_TAG]
    if len(portals) != 2 or any(p.get_class() != door for p in portals) or {p.get_editor_property("Id") for p in portals} != {DOOR_ID, EXIT_ID}:
        raise RuntimeError("Both local clubhouse doors must use the stock interactable")
    u.log(f"LUNDEN_CLUBHOUSE_OK portals=2 seats={seats} clock=1 Kanel=1")


def build(check):
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"].get("clubhouse")
    if not spec:
        u.log("LUNDEN_CLUBHOUSE skipped, not part of this export")
        return
    levels = u.EditorLoadingAndSavingUtils
    listener = u.load_class(None, pp.class_path(BLUEPRINT)) if check else listener_class()
    door = u.load_class(None, pp.class_path(DOOR))
    world = levels.load_map(LEVEL)
    if not world or not listener or not door:
        raise RuntimeError("The generated clubhouse and the stock Interaction level are required")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not check:
        for actor in actors.get_all_level_actors():
            if actor.actor_has_tag(TAG) and not actors.destroy_actor(actor):
                raise RuntimeError(f"Could not replace {actor.get_actor_label()}")
        cube = ASSETS.load_asset("/Engine/BasicShapes/Cube")
        shared_mats = {}
        for i, row in enumerate(spec["boxes"]):
            solid(actors, cube, row, i, shared_mats)
        lights(actors, spec, cube)
        signage(actors, spec)
        receiver = mark(actors.spawn_actor_from_class(listener, u.Vector(*spec["arrived"])),
                        "Clubhouse portal listener", "clubhouse:listener")
        receiver.set_editor_properties({"Arrival": u.Vector(*spec["arrived"]), "Outside": u.Vector(*spec["outside"])})
        for key, ident in (("entrance", DOOR_ID), ("exit", EXIT_ID)):
            item = spec[key]
            centre, rotation = u.Vector(*item["center"]), yaw(0)
            target = mark(interactable(actors, door, ident, KIND_BUTTON, item["center"], rotation,
                                       TargetOpen=False, OpenLocation=centre, ClosedLocation=centre,
                                       OpenRotation=rotation, ClosedRotation=rotation),
                          "Clubhouse " + key, PORTAL_TAG)
            proxy_tag = "clubhouse:pick:" + key
            proxy = visibility_pick(actors, target, "Clubhouse " + key + " use", proxy_tag, item["center"], item["extent"], rotation)
            mark(proxy, "Clubhouse " + key + " use")
        if not levels.save_map(world, LEVEL):
            raise RuntimeError("Could not save the generated Interaction level with the clubhouse")
    validate_scene(actors, spec, listener, door)


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
