"""Add interactive procedural programmes to the actual imported L1007 television."""

from hashlib import sha256
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pad_input
import patio_glass_runtime as patio
import player_parts as pp

FOLDER = "/Game/Lunden/Generated/LoungeTV"
CONTROLLER = FOLDER + "/BP_LundenLoungeTV"
PLAYBACK = FOLDER + "/M_LundenLoungeTV"
SHADER = Path(__file__).with_name("lounge_tv.hlsl")
ACTOR_TAG = "tv:lounge"
STAMP = "Lunden.LoungeTV"
NANITE = u.MaterialUsage.MATUSAGE_NANITE
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
ME = pp.class_path(CONTROLLER) + ":"
FUNCTIONS = ("HasInventory", "RefreshScreen", "UseScreen")


def source(path):
    return path.read_text(encoding="utf-8")


def signature():
    return sha256((source(Path(__file__)) + source(SHADER) + source(Path(pad_input.__file__))).encode()).hexdigest()


def find(path):
    return ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None


def create(path, asset_type, factory):
    asset = u.AssetToolsHelpers.get_asset_tools().create_asset(path.rsplit("/", 1)[1], FOLDER, asset_type, factory)
    if not asset:
        raise RuntimeError("Could not create " + path)
    return asset


def save(asset, stamp):
    ASSETS.set_metadata_tag(asset, STAMP, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def material_exact(material):
    if not isinstance(material, u.Material) or not MEL.has_material_usage(material, NANITE):
        return False
    node = MEL.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    return isinstance(node, u.MaterialExpressionCustom) and node.get_editor_property("code") == source(SHADER)


def playback_material(stamp, check):
    material = find(PLAYBACK)
    if material_exact(material) and ASSETS.get_metadata_tag(material, STAMP) == stamp:
        return material
    if check:
        raise RuntimeError("The procedural TV material has stale shader or Nanite usage")
    if material is None:
        material = create(PLAYBACK, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    uv = MEL.create_material_expression(material, u.MaterialExpressionTextureCoordinate, -480, -150)
    timer = MEL.create_material_expression(material, u.MaterialExpressionTime, -480, 0)
    channel = MEL.create_material_expression(material, u.MaterialExpressionScalarParameter, -480, 200)
    channel.set_editor_property("parameter_name", "Channel")
    custom = MEL.create_material_expression(material, u.MaterialExpressionCustom, -160, 0)
    custom.set_editor_property("code", source(SHADER))
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for name in ("UV", "Seconds", "Channel"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    for name, value in (("UV", uv), ("Seconds", timer), ("Channel", channel)):
        if not MEL.connect_material_expressions(value, "", custom, name):
            raise RuntimeError("Could not wire TV shader input " + name)
    if not MEL.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the TV emissive screen")
    MEL.set_base_material_usage(material, NANITE, True)
    MEL.recompile_material(material)
    save(material, stamp)
    return material


def actor_component(g, actor, path):
    return pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=actor,
                                       ComponentClass=pp.class_path(path)), path)


def inventory_graph(bp, hand_path):
    g, p = pp.function(bp, "HasInventory", [("Hand", BP.get_object_reference_type(
        u.load_class(None, pp.class_path(hand_path))))], [("HasItems", pp.BOOL)])
    item, _, done = g.loop(g.get("SlotItems", pp.class_path(hand_path), p["Hand"]))
    g.branch(g.op("GreaterEqual_IntInt", A=item, B=0))
    g.ret(HasItems=True)
    g.fork(done, 450).ret(HasItems=False)


def screen_graph(bp):
    g, _ = pp.function(bp, "RefreshScreen")
    off = g.branch(g.get("Powered"))
    face, slot = g.get("Screen"), g.get("ScreenSlot")
    g.fork(off, 500).run("PrimitiveComponent:SetMaterial", target=face, ElementIndex=slot, Material=g.get("OffMaterial"))
    material = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=face, ElementIndex=slot,
                      SourceMaterial=g.get("PlaybackMaterial"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=material))
    channel = g.op("SelectFloat", A=1, B=0, bPickA=g.get("Space"))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=material, ParameterName="Channel", Value=channel)


def use_graph(bp, hand_path):
    g, p = pp.function(bp, "UseScreen", [("Power", pp.BOOL)])
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    g.branch(g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc)))
    g.branch(g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")))
    hand = actor_component(g, pawn, hand_path)
    g.branch(g.get("HomeReady", pp.class_path(hand_path), hand))
    g.branch(g.op("Less_IntInt", A=g.get("Held", pp.class_path(hand_path), hand), B=0))
    ui_path = "/Game/Lunden/UI/BPC_LundenUI"
    ui = actor_component(g, pc, ui_path)
    hud = g.get("Hud", pp.class_path(ui_path), ui)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=hud))
    g.branch(g.op("Not_PreBool", A=g.get("MeasureActive", pp.class_path("/Game/Lunden/UI/WBP_LundenHud"), hud)))
    layout = pp.class_path("/Game/Lunden/Furniture/BP_LundenFurnitureLayout")
    layout_actor = g.pure("GameplayStatics:GetActorOfClass", ActorClass=layout)
    has_layout = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=layout_actor))
    layout_typed = g.cast(layout_actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, layout))
    editing = g.op("Not_PreBool", A=g.get("Editing", layout, layout_typed))
    g.branch(editing)
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    origin = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    angles = g.pure("PlayerCameraManager:GetCameraRotation", target=camera)
    # The vector operator must get a real pin to preserve the centimetre scale.
    reach = g.op("Conv_IntToDouble", InInt=330)
    offset = g.op("Multiply_VectorFloat", A=g.op("GetForwardVector", InRot=angles), B=reach)
    end = g.op("Add_VectorVector", A=origin, B=offset)
    ignored = g.named("Utilities|Array|MakeArray")
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=origin, End=end, TraceChannel="TraceTypeQuery1",
                  bTraceComplex=True, ActorsToIgnore=pp.out(ignored, "Array"), bIgnoreSelf=True)
    pp.link(pawn, pp.inp(ignored, "[0]"))
    pp.link(has_layout, pp.inp(trace, "execute"))
    g.branch(pp.out(trace, "ReturnValue"))
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    g.branch(g.op("EqualEqual_ObjectObject", A=pp.out(hit, "HitComponent"), B=g.get("Screen")))
    switch = g.branch(p["Power"])
    g.set("Powered", g.op("Not_PreBool", A=g.get("Powered")))
    g.run(ME + "RefreshScreen")
    tune = g.fork(switch, 1400)
    tune.branch(tune.get("Powered"))
    items = tune.pure(ME + "HasInventory", result="HasItems", Hand=hand)
    tune.branch(tune.op("Not_PreBool", A=items))
    tune.set("Space", tune.op("Not_PreBool", A=tune.get("Space")))
    tune.run(ME + "RefreshScreen")


def input_edge(graph, down, latch, power):
    released = graph.branch(down)
    graph.fork(released, graph.y + 280).set(latch, False)
    graph.branch(graph.op("Not_PreBool", A=graph.get(latch)))
    graph.set(latch, True)
    graph.run(ME + "UseScreen", Power=power)


def control_class(stamp, check):
    bp = find(CONTROLLER)
    if bp and ASSETS.get_metadata_tag(bp, STAMP) == stamp:
        return bp.generated_class()
    if check:
        raise RuntimeError("The generated TV controller needs to be rebuilt")
    if bp:
        pp.events(bp)
        for name in FUNCTIONS:
            if BP.find_graph(bp, name):
                BP.remove_function_graph(bp, name)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = create(CONTROLLER, u.Blueprint, factory)
    reference = BP.get_object_reference_type
    bindings = {"Screen": reference(u.StaticMeshComponent.static_class()), "ScreenSlot": pp.INT,
                "OffMaterial": reference(u.MaterialInterface.static_class()),
                "PlaybackMaterial": reference(u.MaterialInterface.static_class())}
    pp.variables(bp, {**bindings, "Powered": pp.BOOL, "Space": pp.BOOL,
                      "PowerHeld": pp.BOOL, "WheelPulse": pp.BOOL})
    for name in bindings:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    hand = "/Game/Lunden/Player/BPC_LundenHand"
    inventory_graph(bp, hand)
    screen_graph(bp)
    use_graph(bp, hand)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    inputs = g.named("Utilities|FlowControl|Sequence")
    g.step(inputs, exec_out="then_0")
    power = pad_input.key(g, pc, "E", "IsInputKeyDown")  # #2818: or the pad's X
    input_edge(g, power, "PowerHeld", True)
    wheel = g.fork(pp.out(inputs, "then_1"), 650)
    # The wheel sends a pulse rather than a held key. Process each pulse once.
    # #2818: the pad's D-pad down is a wheel notch (pad_input.PAD)
    scroll = [wheel.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=key)
              for key in ("MouseScrollUp", "MouseScrollDown", pad_input.PAD["MouseScrollUp"])]
    either = wheel.op("BooleanOR", A=wheel.op("BooleanOR", A=scroll[0], B=scroll[1]), B=scroll[2])
    input_edge(wheel, either, "WheelPulse", False)
    pp.compiled(bp)
    save(bp, stamp)
    return bp.generated_class()


def install(check):
    stamp = signature()
    playback = playback_material(stamp, check)
    cls = control_class(stamp, check)
    loader = u.EditorLoadingAndSavingUtils
    world = loader.load_map(patio.LEVEL)
    if not world:
        raise RuntimeError("Build the actual L1007 interaction map first")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    available = actors.get_all_level_actors()
    screen, = (actor for actor in available if actor.actor_has_tag(patio.SCREEN_TAG))
    face = screen.static_mesh_component
    slot, = (i for i in range(face.get_num_materials())
             if patio.binding_source(face, i).get_name() == patio.SCREEN_MATERIAL)
    off = face.get_material(slot)
    if off.get_path_name().split(".")[0] != patio.SCREEN_COPY:
        raise RuntimeError("The TV must keep the original patio-corrected standby material")
    bindings = {"Screen": face, "ScreenSlot": slot, "OffMaterial": off, "PlaybackMaterial": playback}
    existing = [actor for actor in available if actor.actor_has_tag(ACTOR_TAG)]
    exact = (len(existing) == 1 and existing[0].get_class() == cls
             and all(existing[0].get_editor_property(name) == value for name, value in bindings.items()))
    if not exact:
        if check:
            raise RuntimeError("The saved L1007 TV must reference its exact screen, slot and materials")
        for actor in existing:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the stale TV controller")
        actor = actors.spawn_actor_from_class(cls, screen.get_actor_location())
        if not actor:
            raise RuntimeError("Could not spawn the L1007 TV controller")
        actor.set_actor_label("L1007 television")
        actor.tags = [u.Name(ACTOR_TAG)]
        actor.set_editor_properties(bindings)
        if not loader.save_map(world, patio.LEVEL):
            raise RuntimeError("Could not save the L1007 TV controller binding")
    if check:
        registry = u.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([FOLDER, patio.LEVEL.rsplit("/", 1)[0]], True)
        hard = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
        dependencies = {str(item) for item in registry.get_dependencies(patio.LEVEL, hard) or []}
        if not {CONTROLLER, PLAYBACK, patio.SCREEN_COPY} <= dependencies:
            raise RuntimeError("The L1007 interaction map must cook the controller, playback shader and standby material")
    u.log(f"LUNDEN_LOUNGE_TV_OK slot={slot} channels=0,1 check={check} changed={not exact}")


if __name__ == "__main__":
    install("--check" in sys.argv[1:])
