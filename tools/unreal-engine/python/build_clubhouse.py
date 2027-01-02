"""Install the clubhouse's full navigable rooms, furniture, signs, lighting and local door portals (#2352, #2675)."""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import asset_reuse  # #3161
import sign_font
import clubhouse_panels  # #2988
import clubhouse_shapes  # #3209
import clubhouse_station  # #3096
from build_interaction import DOOR, LISTENER, KIND_BUTTON, interactable, visibility_pick, yaw
from build_network_peers import string_eq

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
FOLDER = "/Game/Lunden/Generated/Clubhouse"
BLUEPRINT = FOLDER + "/BP_LundenClubhouse"
LIT_MASTER = FOLDER + "/M_Clubhouse_Lit_Master"
EMIT_MASTER = FOLDER + "/M_Clubhouse_Emissive_Master"
COLOR_VERSION = "v3"  # v3: the metal colours (#3027)
EMIT_VERSION = "v3"  # #3096: the glowing rows' master and instances
# #3027: src/playroom.js finishFor: its brass and its steel are metal (src/config.js PLAYROOM.appearance metalness, metalRoughness);
# the DJ booth's white handles are src/playroomdj.js's own material. Every other colour is paint: (metallic, roughness).
METALS = {0xb8874d: (.4, .3), 0x8b9099: (.4, .3), 0xe6e7e9: (.65, .3)}
DOOR_ID = "clubhouse-local-enter"
EXIT_ID = "clubhouse-local-exit"
TAG = "clubhouse:2352"
PORTAL_TAG = "clubhouse:portal"
CHARACTER_CLASS = "/Script/Engine.Character"
SHAPES = {
    "box": "/Engine/BasicShapes/Cube",
    "cylinder": "/Engine/BasicShapes/Cylinder",
    "sphere": "/Engine/BasicShapes/Sphere",
}
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
GENERATED = {}  # #3209: the generated shapes of this run (clubhouse_shapes.mesh_for)


def colour(rgb):
    # unreal.Color positional arguments are (b, g, r, a); pass named RGB channels explicitly.
    return u.Color(b=rgb & 255, g=(rgb >> 8) & 255, r=(rgb >> 16) & 255, a=255)


def rgb_linear(rgb):
    def linear(channel):
        c = channel / 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4

    return u.LinearColor(linear((rgb >> 16) & 255), linear((rgb >> 8) & 255), linear(rgb & 255), 1)


def master_material(lit=True):
    path = LIT_MASTER if lit else EMIT_MASTER
    if ASSETS.does_asset_exist(path):
        existing = ASSETS.load_asset(path)
        if existing and ASSETS.get_metadata_tag(existing, "Lunden.ClubhouseColor") == (COLOR_VERSION if lit else EMIT_VERSION):
            return existing
    # (#3161: a stale master is emptied in place, not deleted: every MI_Clubhouse_* instance and the levels refer to it)
    result = asset_reuse.fresh_material(path)
    tint = MEL.create_material_expression(result, u.MaterialExpressionVectorParameter, -420, 0)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", u.LinearColor(1, 1, 1, 1))
    if lit:
        rough = MEL.create_material_expression(result, u.MaterialExpressionScalarParameter, -420, 180)
        rough.set_editor_property("parameter_name", "Roughness")
        rough.set_editor_property("default_value", .72)
        metal = MEL.create_material_expression(result, u.MaterialExpressionScalarParameter, -420, 300)
        metal.set_editor_property("parameter_name", "Metallic")
        metal.set_editor_property("default_value", 0.0)
        if not MEL.connect_material_property(metal, "", u.MaterialProperty.MP_METALLIC):
            raise RuntimeError(f"Could not bind metallic on {path}")
        if not MEL.connect_material_property(tint, "", u.MaterialProperty.MP_BASE_COLOR):
            raise RuntimeError(f"Could not bind base colour on {path}")
        if not MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS):
            raise RuntimeError(f"Could not bind roughness on {path}")
    else:
        result.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        boost = MEL.create_material_expression(result, u.MaterialExpressionScalarParameter, -420, 180)
        boost.set_editor_property("parameter_name", "Boost")
        boost.set_editor_property("default_value", 1.0)
        mul = MEL.create_material_expression(result, u.MaterialExpressionMultiply, -180, 40)
        MEL.connect_material_expressions(tint, "", mul, "A")
        MEL.connect_material_expressions(boost, "", mul, "B")
        mul = clubhouse_panels.unexposed(result, mul, 0, 40)
        if not MEL.connect_material_property(mul, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError(f"Could not bind emissive colour on {path}")
    MEL.recompile_material(result)
    ASSETS.set_metadata_tag(result, "Lunden.ClubhouseColor", COLOR_VERSION if lit else EMIT_VERSION)
    if not ASSETS.save_loaded_asset(result, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {path}")
    return result


def material(rgb, lit=True, masters=None):
    name = f"MI_Clubhouse_{rgb:06x}" + ("" if lit else "_Emit")
    path = FOLDER + "/" + name
    if ASSETS.does_asset_exist(path):
        existing = ASSETS.load_asset(path)
        if isinstance(existing, u.MaterialInstanceConstant) and ASSETS.get_metadata_tag(existing, "Lunden.ClubhouseColor") == (COLOR_VERSION if lit else EMIT_VERSION):
            return existing
        mi = existing if isinstance(existing, u.MaterialInstanceConstant) else None
        if mi is None:
            ASSETS.delete_asset(path)
    else:
        mi = None
    if mi is None:
        mi = u.AssetToolsHelpers.get_asset_tools().create_asset(
            name, FOLDER, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if not mi:
        raise RuntimeError(f"Could not create {path}")
    parent = masters[lit] if masters is not None and lit in masters else master_material(lit)
    if masters is not None:
        masters[lit] = parent
    MEL.set_material_instance_parent(mi, parent)
    info = u.MaterialParameterInfo()
    info.set_editor_property("name", "Tint")
    vec = u.VectorParameterValue()
    vec.set_editor_property("parameter_info", info)
    vec.set_editor_property("parameter_value", rgb_linear(rgb))
    mi.set_editor_property("vector_parameter_values", [vec])
    scalars = []
    for key, value in zip(("Metallic", "Roughness"), METALS.get(rgb, ()) if lit else ()):
        info = u.MaterialParameterInfo()
        info.set_editor_property("name", key)
        scalar = u.ScalarParameterValue()
        scalar.set_editor_property("parameter_info", info)
        scalar.set_editor_property("parameter_value", value)
        scalars.append(scalar)
    mi.set_editor_property("scalar_parameter_values", scalars)
    MEL.update_material_instance(mi)
    ASSETS.set_metadata_tag(mi, "Lunden.ClubhouseColor", COLOR_VERSION if lit else EMIT_VERSION)
    if not ASSETS.save_loaded_asset(mi, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {path}")
    return mi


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


def solid(actors, cube, row, index, shared_mats, meshes=None, masters=None):
    lo, hi = u.Vector(*row["min"]), u.Vector(*row["max"])
    rotation = yaw(row.get("yaw", 0))
    actor = mark(actors.spawn_actor_from_class(u.StaticMeshActor, (lo + hi) / 2, rotation),
                 f"Clubhouse {row['role']} {index:03d}", "clubhouse:" + row["role"])
    component = actor.static_mesh_component
    shape = row.get("shape", "box")
    made = clubhouse_shapes.mesh_for(row, GENERATED)  # #3209: hexagon, frustum
    mesh = made or (cube if shape == "box" else (meshes[shape] if meshes and shape in meshes else ASSETS.load_asset(SHAPES[shape])))
    component.set_static_mesh(mesh)
    actor.set_actor_scale3d((hi - lo) / 100)
    lit = not row.get("emissive", False)
    key = (row["colour"], lit)
    if key not in shared_mats:
        shared_mats[key] = material(row["colour"], lit=lit, masters=masters)
    component.set_material(0, shared_mats[key])
    component.set_collision_profile_name("BlockAll" if row["blocks"] else "NoCollision")
    if row.get("hidden"):  # #3096: only stops the player; clubhouse_station.py draws the web's model there
        component.set_visibility(False)
        component.set_cast_shadow(False)
    return actor


def lights(actors, spec, cube, shared_mats, masters):
    for i, row in enumerate(spec["ceilingLights"]):
        at = u.Vector(*row["at"])
        lamp = mark(actors.spawn_actor_from_class(u.PointLight, at - u.Vector(0, 0, 10)),
                    f"Clubhouse ceiling light {i + 1}")
        component = lamp.get_component_by_class(u.PointLightComponent)
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_light_color(rgb_linear(row["colour"]))
        component.set_intensity_units(u.LightUnits.LUMENS)
        component.set_attenuation_radius(row.get("radius", 455))
        component.set_intensity(row.get("lumens", 1550))
        if row.get("diffuser", True):
            panel = mark(actors.spawn_actor_from_class(u.StaticMeshActor, at), f"Clubhouse lamp diffuser {i + 1}")
            panel.static_mesh_component.set_static_mesh(cube)
            panel.set_actor_scale3d(u.Vector(1.2, 1.2, .035))
            key = (row["panel"], False)  # (#3096: the web's panel colour at its room's level, not the lamp's own)
            if key not in shared_mats:
                shared_mats[key] = material(row["panel"], lit=False, masters=masters)
            panel.static_mesh_component.set_material(0, shared_mats[key])
            panel.static_mesh_component.set_collision_profile_name("NoCollision")


def signage(actors, spec):
    for i, row in enumerate(spec["signs"]):
        angle = row["yaw"] if "yaw" in row else (90 if row["facesSouth"] else -90)
        actor = mark(actors.spawn_actor_from_class(u.TextRenderActor, u.Vector(*row["at"]), yaw(angle)),
                     f"{row['text']} {i + 1}", "clubhouse:sign")
        text = actor.get_component_by_class(u.TextRenderComponent)
        sign_font.use(text)
        text.set_text(u.Text(row["text"]))
        text.set_horizontal_alignment(u.HorizTextAligment.EHTA_CENTER)
        text.set_vertical_alignment(u.VerticalTextAligment.EVRTA_TEXT_CENTER)
        text.set_world_size(row["size"])
        text.set_text_render_color(colour(row.get("colour", 0x87f5dd)))


def validate_scene(actors, spec, listener, door):
    available = actors.get_all_level_actors()
    roles = ("chairSeat", "billiardTable", "billiardBall", "billiardCue", "djPodium", "djCounter",
             "discoBall", "popcornCart", "pcCase", "gamingChairSeat")
    tags = ("world-time:shared", "courtyard-cat:Kanel", "clubhouse:listener", PORTAL_TAG,
            "clubhouse:screen", "clubhouse:sign", *("clubhouse:" + r for r in roles))
    counted = {tag: [a for a in available if a.actor_has_tag(tag)] for tag in tags}
    for tag in ("world-time:shared", "courtyard-cat:Kanel", "clubhouse:listener", "clubhouse:screen"):
        if len(counted[tag]) != 1:
            raise RuntimeError(f"Expected exactly one {tag} in the main Interaction level, found {len(counted[tag])}")
    for role in roles:
        expected = sum(row["role"] == role for row in spec["boxes"])
        actual = len(counted["clubhouse:" + role])
        if actual != expected:
            raise RuntimeError(f"Expected {expected} clubhouse:{role} actors, found {actual}")
    if len(counted["clubhouse:sign"]) != len(spec["signs"]):
        raise RuntimeError(f"Expected {len(spec['signs'])} clubhouse signs, found {len(counted['clubhouse:sign'])}")
    if counted["clubhouse:listener"][0].get_class() != listener:
        raise RuntimeError("The clubhouse listener must match BP_LundenClubhouse")
    portals = counted[PORTAL_TAG]
    if len(portals) != 2 or any(p.get_class() != door for p in portals) or {p.get_editor_property("Id") for p in portals} != {DOOR_ID, EXIT_ID}:
        raise RuntimeError("Both local clubhouse doors must use the stock interactable")
    seats = len(counted["clubhouse:chairSeat"])
    clubhouse_station.check(available)
    panels = [a for a in available if a.actor_has_tag(clubhouse_panels.PANEL_TAG)]
    if len(panels) != len(spec.get("panels", [])):
        raise RuntimeError(f"Expected {len(spec.get('panels', []))} clubhouse posters and neon signs, found {len(panels)}")
    if spec.get("disco") and len([a for a in available if a.actor_has_tag(clubhouse_panels.SPOTS_TAG)]) != 1:
        raise RuntimeError("Expected one clubhouse disco spots actor")
    u.log(f"LUNDEN_CLUBHOUSE_OK portals=2 seats={seats} boxes={len(spec['boxes'])} signs={len(spec['signs'])} panels={len(panels)} clock=1 Kanel=1")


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
        meshes = {name: ASSETS.load_asset(path) for name, path in SHAPES.items()}
        masters = {True: master_material(True), False: master_material(False)}
        shared_mats = {}
        floors = []
        for i, row in enumerate(spec["boxes"]):
            actor = solid(actors, meshes["box"], row, i, shared_mats, meshes=meshes, masters=masters)
            if row["role"] == "floor":
                floors.append(actor)
        clubhouse_panels.floor_boards(spec, floors)  # #3209: the web's plank floor
        lights(actors, spec, meshes["box"], shared_mats, masters)
        signage(actors, spec)
        clubhouse_panels.install(actors, spec, mark)  # #2988: posters, neon signs, disco spots
        clubhouse_station.install(actors, mark)  # #3096: chairs, desk parts, LED lines, game emblems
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
