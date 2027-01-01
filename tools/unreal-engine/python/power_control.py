"""Generate the apartment's fuse box listener and effects from the exported EL/C cabinet."""
import hashlib
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp
import sign_font
import power_audio
import room_audio
from build_pilot_doors import interaction_target

DIR = "/Game/Lunden/Generated/Interaction/Power"
PATH = DIR + "/BP_LundenPower"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
EVENT = "OnInteractableChanged"
ID = "fusebox_l1007"
ON, BUZZ, OFF = range(3)
FLASH_GAIN = "FlashGain"
FUNCTIONS = ("UpdateSpark", "UpdateBuzz", "UpdateInput", "UpdateRepair", "UpdateFeedback", "PadActive")
HOLD_PAD, HOLD_KEY = "Håll X för att laga<br>", "Håll E för att laga<br>"
PLATE_WIDTH, PLATE_HEIGHT = 36, 13  # cm, inside the 40 cm cabinet between the breakers and the shelf
GAMEPAD = "/Game/Lunden/Player/BPC_LundenGamepad"
PAD_TAG = "Lunden.Pad"  # #2816: build_gamepad.py PAD_TAG, on the pawn's gamepad component while the pad was used last


def component(g, name, class_name):
    return g.pure("Actor:GetComponentByClass", target=g.get(name), ComponentClass="/Script/Engine." + class_name)


def supply(g, value):
    g.run("KismetMaterialLibrary:SetScalarParameterValue", Collection=MPC, ParameterName="PowerAvailable",
          ParameterValue=value)


def sound(g, wave):
    g.run(room_audio.PLAY, Sound=wave.get_path_name(),
          Location=g.pure("Actor:K2_GetActorLocation", target=g.get("Spark")))


def is_phase(g, state):
    return g.op("EqualEqual_IntInt", A=g.get("Phase"), B=state)


def cabinet_open(g, door):
    return g.get("TargetOpen", door.get_path_name(), g.get("Cabinet"))


def flicker_step(step, spec):
    def hash_(index):
        value = math.sin(index * 127.1 + 311.7) * 43758.5453
        return value - math.floor(value)

    late = (step / spec["flicker"]) / spec["buzz"]
    roll = hash_(step)
    supply = 0.05 + 0.2 * hash_(step + 7) if roll < 0.25 + 0.35 * late else (1 if roll < 0.75 else 0.6)
    return supply, 0.35 + 0.4 * late if hash_(step + 3) > 0.8 else 0


def update_spark(bp, door, spec):
    g, pins = pp.function(bp, "UpdateSpark", [("Delta", pp.REAL)])
    g.branch(g.op("Greater_DoubleDouble", A=g.get("Flash"), B=0))
    faded = g.op("Subtract_DoubleDouble", A=g.get("Flash"),
                 B=g.op("Divide_DoubleDouble", A=pins["Delta"], B=spec["spark"]["time"]))
    g.set("Flash", g.op("FMax", A=0, B=faded))
    gain = g.get("Flash")
    above_zero = g.op("Greater_DoubleDouble", A=gain, B=0)
    show = g.op("BooleanAND", A=above_zero, B=cabinet_open(g, door))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Spark"), bNewHidden=g.op("Not_PreBool", A=show))
    mesh = component(g, "Spark", "StaticMeshComponent")
    g.run("MeshComponent:SetScalarParameterValueOnMaterials", target=mesh, ParameterName=FLASH_GAIN, ParameterValue=gain)
    light = component(g, "SparkLight", "PointLightComponent")
    g.run("LightComponent:SetIntensity", target=light, NewIntensity=g.op("Multiply_DoubleDouble", A=gain, B=140))
    g.branch(show)
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    location = g.pure("Actor:K2_GetActorLocation", target=g.get("Spark"))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    facing = g.op("MakeRotFromZ", Z=g.op("Subtract_VectorVector", A=eye, B=location))
    g.run("Actor:K2_SetActorRotation", target=g.get("Spark"), NewRotation=facing, bTeleportPhysics=False)


def pad_active(bp):
    """#2816: PadActive() -> Pad, true while the player's last input came from the gamepad (build_gamepad.py Device)."""
    g, _ = pp.function(bp, "PadActive", [], [("Pad", pp.BOOL)], pure=True)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    misses = [g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))]
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(GAMEPAD))
    misses.append(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found)))
    g.ret(Pad=g.pure("ActorComponent:ComponentHasTag", target=found, Tag=PAD_TAG))
    no = g.at(g.g.add_return_node(), g.x, 500)
    for miss in misses:
        pp.link(miss, pp.inp(no, "execute"))
    pp.feed(no, "Pad", False)


def update_feedback(bp, door, spec):
    g, _ = pp.function(bp, "UpdateFeedback")
    show = g.op("BooleanAND", A=cabinet_open(g, door), B=is_phase(g, OFF))
    hidden = g.op("Not_PreBool", A=show)
    for name in ("Feedback", "FeedbackPlate"):
        g.run("Actor:SetActorHiddenInGame", target=g.get(name), bNewHidden=hidden)
    g.branch(show)
    percent = g.op("FFloor", A=g.op("Multiply_DoubleDouble", A=g.get("Progress"), B=100 / spec["repair"]))
    number = g.pure("KismetStringLibrary:Conv_IntToString", InInt=percent)
    pad = g.pure(pp.class_path(PATH) + ":PadActive", result="Pad")  # #2816: the pad's X repairs, as E does
    hold = g.op("SelectString", A=HOLD_PAD, B=HOLD_KEY, bPickA=pad)
    message = g.pure("KismetStringLibrary:Concat_StrStr", A=hold, B=number)
    message = g.pure("KismetStringLibrary:Concat_StrStr", A=message, B="%")
    g.run("TextRenderComponent:K2_SetText", target=component(g, "Feedback", "TextRenderComponent"),
          Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=message))


def update_buzz(bp, spec, sounds):
    g, pins = pp.function(bp, "UpdateBuzz", [("Delta", pp.REAL)])
    g.branch(is_phase(g, BUZZ))
    g.set("Elapsed", g.op("Add_DoubleDouble", A=g.get("Elapsed"), B=pins["Delta"]))
    continue_buzz = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("Elapsed"), B=spec["buzz"]))
    g.set("Phase", OFF)
    g.set("Holding", False)
    g.set("Progress", 0)
    g.set("NextClick", 0)
    g.set("Flash", 1)
    supply(g, 0)
    sound(g, sounds["Bang"])
    g.run("Actor:SetActorHiddenInGame", target=g.get("Leds"), bNewHidden=True)
    g.run(pp.class_path(PATH) + ":UpdateFeedback")
    g = g.fork(continue_buzz, 650)
    hz = g.op("Multiply_DoubleDouble", A=g.get("Elapsed"), B=spec["flicker"])
    step = g.op("FFloor", A=hz)
    g.branch(g.op("NotEqual_IntInt", A=g.get("LastFlickerStep"), B=step))
    g.set("LastFlickerStep", step)
    supply(g, g.item(g.get("FlickerSteps"), step))
    g.set("Flash", g.op("FMax", A=g.get("Flash"), B=g.item(g.get("CrackleSteps"), step)))


def update_input(bp):
    g, _ = pp.function(bp, "UpdateInput", ())
    g.branch(g.get("UseLatched"))
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    e = g.pure("PlayerController:IsInputKeyDown", target=player, Key="E")
    mouse = g.pure("PlayerController:IsInputKeyDown", target=player, Key="LeftMouseButton")
    pad = g.pure("PlayerController:IsInputKeyDown", target=player, Key="Gamepad_FaceButton_Left")  # #2334
    held = g.op("BooleanOR", A=g.op("BooleanOR", A=e, B=mouse), B=pad)
    g.branch(g.op("Not_PreBool", A=held))
    g.set("UseLatched", False)
    g.set("Holding", False)


def update_repair(bp, door, spec, sounds):
    g, pins = pp.function(bp, "UpdateRepair", [("Delta", pp.REAL)])
    g.branch(g.op("BooleanAND", A=is_phase(g, OFF), B=g.get("Holding")))
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(cabinet_open(g, door))
    checked, _ = interaction_target(g.g, g.exec, door, player)
    g.exec = pp.out(checked, "then")
    g.branch(g.op("EqualEqual_ObjectObject", A=pp.cast_out(checked), B=g.get("Fuse")))
    g.set("Progress", g.op("Add_DoubleDouble", A=g.get("Progress"), B=pins["Delta"]))
    g.set("NextClick", g.op("Subtract_DoubleDouble", A=g.get("NextClick"), B=pins["Delta"]))
    g.run(pp.class_path(PATH) + ":UpdateFeedback")
    still_repairing = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("Progress"), B=spec["repair"]))
    g.set("Phase", ON)
    g.set("Elapsed", 0)
    g.set("Progress", 0)
    g.set("Holding", False)
    supply(g, 1)
    sound(g, sounds["Restore"])
    g.run("Actor:SetActorHiddenInGame", target=g.get("Leds"), bNewHidden=False)
    g.run(pp.class_path(PATH) + ":UpdateFeedback")
    g = g.fork(still_repairing, 1300)
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("NextClick"), B=0))
    g.set("NextClick", spec["tinker"])
    sound(g, sounds["Tinker"])


def use_event(bp, door, sounds):
    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, EVENT))
    entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    source = pp.out(entry, "Source")
    fuse_check = g.branch(g.op("EqualEqual_ObjectObject", A=source, B=g.get("Cabinet")))
    g.run("Actor:SetActorEnableCollision", target=g.get("Pick"), bNewActorEnableCollision=pp.out(entry, "IsOpen"))
    g.run(pp.class_path(PATH) + ":UpdateFeedback")
    g = g.fork(fuse_check, 600)
    g.branch(g.op("EqualEqual_ObjectObject", A=source, B=g.get("Fuse")))
    g.branch(cabinet_open(g, door))
    g.branch(g.op("Not_PreBool", A=g.get("UseLatched")))
    g.set("UseLatched", True)
    maybe_repair = g.branch(is_phase(g, ON))
    g.set("Phase", BUZZ)
    g.set("Elapsed", 0)
    g.set("LastFlickerStep", -1)
    sound(g, sounds["Buzz"])
    g = g.fork(maybe_repair, 1160)
    g.branch(is_phase(g, OFF))
    g.set("Holding", True)


def controller(door, listener, spec, sounds, signature):
    assets, bp_lib = pp.ASSETS, pp.BP
    if assets.does_asset_exist(PATH):
        bp = assets.load_asset(PATH)
        if assets.get_metadata_tag(bp, "Lunden.SpecHash") == signature:
            return bp.generated_class()
        pp.events(bp)
        for name in (EVENT, *FUNCTIONS):
            if bp_lib.find_graph(bp, name):
                bp_lib.remove_function_graph(bp, name)
    else:
        bp = bp_lib.create_blueprint_asset_with_parent(PATH, listener)
    obj = bp_lib.get_object_reference_type
    pp.variables(bp, {"Phase": pp.INT, "Elapsed": pp.REAL, "Progress": pp.REAL, "Flash": pp.REAL,
                      "NextClick": pp.REAL, "LastFlickerStep": pp.INT, "Holding": pp.BOOL, "UseLatched": pp.BOOL,
                      "FlickerSteps": pp.array(pp.REAL), "CrackleSteps": pp.array(pp.REAL),
                      "Cabinet": obj(door), "Fuse": obj(door), "Pick": obj(u.Actor),
                      "Leds": obj(u.Actor), "Spark": obj(u.Actor), "SparkLight": obj(u.Actor),
                      "Feedback": obj(u.Actor), "FeedbackPlate": obj(u.Actor)})
    for field in ("Cabinet", "Fuse", "Pick", "Leds", "Spark", "SparkLight", "Feedback", "FeedbackPlate",
                  "FlickerSteps", "CrackleSteps"):
        bp_lib.set_blueprint_variable_instance_editable(bp, field, True)
    update_spark(bp, door, spec)
    pad_active(bp)
    update_feedback(bp, door, spec)
    update_buzz(bp, spec, sounds)
    update_input(bp)
    update_repair(bp, door, spec, sounds)
    use_event(bp, door, sounds)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    supply(g, 1)
    g.run("Actor:SetActorEnableCollision", target=g.get("Pick"), bNewActorEnableCollision=cabinet_open(g, door))
    g.run(pp.class_path(PATH) + ":UpdateFeedback")
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 620)
    g.run(pp.class_path(PATH) + ":UpdateInput")
    g.run(pp.class_path(PATH) + ":UpdateFeedback")  # #2816: the repair prompt follows a switch between pad and keyboard
    for update in ("UpdateBuzz", "UpdateRepair", "UpdateSpark"):
        g.run(pp.class_path(PATH) + ":" + update, Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    assets.set_metadata_tag(bp, "Lunden.SpecHash", signature)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def spark_material(spec, signature):
    path = DIR + "/M_LundenFuseSpark"
    assets, edit = pp.ASSETS, u.MaterialEditingLibrary
    if assets.does_asset_exist(path):
        material = assets.load_asset(path)
        if assets.get_metadata_tag(material, "Lunden.SpecHash") == signature:
            return material
        edit.delete_all_material_expressions(material)
    else:
        material = u.AssetToolsHelpers.get_asset_tools().create_asset(
            "M_LundenFuseSpark", DIR, u.Material, u.MaterialFactoryNew())
    material.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)
    uv = edit.create_material_expression(material, u.MaterialExpressionTextureCoordinate, -540, 0)
    gain = edit.create_material_expression(material, u.MaterialExpressionScalarParameter, -540, 200)
    gain.set_editor_property("parameter_name", FLASH_GAIN)
    glow = edit.create_material_expression(material, u.MaterialExpressionCustom, -250, 0)
    inputs = []
    for name in ("UV", "Gain"):
        item = u.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    glow.set_editor_property("inputs", inputs)
    glow.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    channels = [(spec["spark"]["color"] >> shift & 255) / 255 for shift in (16, 8, 0)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    rgb = "float3({:.6f}, {:.6f}, {:.6f})".format(*linear)
    glow.set_editor_property("code", "float r = length(UV - 0.5) * 2;\n"
                             "float halo = pow(saturate(1 - r), 2.4);\n"
                             "float core = pow(saturate(1 - r), 15);\n"
                             f"return ({rgb} * halo * 1.8 + core * 12) * Gain;")
    if not (edit.connect_material_expressions(uv, "", glow, "UV")
            and edit.connect_material_expressions(gain, "", glow, "Gain")
            and edit.connect_material_property(glow, "", u.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("Could not wire the fuse spark material")
    edit.recompile_material(material)
    assets.set_metadata_tag(material, "Lunden.SpecHash", signature)
    if not assets.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def feedback_material(signature, plate=False):
    name = "M_LundenFusePlate" if plate else "M_LundenFuseFeedback"
    path = DIR + "/" + name
    assets, edit = pp.ASSETS, u.MaterialEditingLibrary
    if assets.does_asset_exist(path):
        material = assets.load_asset(path)
        if assets.get_metadata_tag(material, "Lunden.SpecHash") == signature:
            return material
    elif plate:
        material = u.AssetToolsHelpers.get_asset_tools().create_asset(name, DIR, u.Material, u.MaterialFactoryNew())
    else:
        material = assets.duplicate_asset("/Engine/EngineMaterials/DefaultTextMaterialOpaque", path)
        if material is None:
            raise RuntimeError("Could not duplicate the engine text material")
    # Keep the font mask on the letters and the plate opaque, both independent of the hall lights.
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    color = edit.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(color, u.MaterialExpressionConstant3Vector):
        color = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -350, -300)
    rgb = (0.21, 0.25, 0.30) if plate else (4.5, 4.2, 3.8)
    color.set_editor_property("constant", u.LinearColor(*rgb, 1))
    if not edit.connect_material_property(color, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the repair feedback colour")
    edit.recompile_material(material)
    assets.set_metadata_tag(material, "Lunden.SpecHash", signature)
    if not assets.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def repair_prompt(actors, place, normal, signature):
    # #2819: put the percentage below the instruction so the larger type clears both sides of the cabinet.
    centre = place + normal * 7 + u.Vector(0, 0, 37.5)
    facing = u.MathLibrary.make_rot_from_x(normal)
    plate = actors.spawn_actor_from_class(u.StaticMeshActor, centre - normal * 0.5, facing)
    plate.set_actor_label("Elcentralens textbakgrund")
    mesh = plate.static_mesh_component
    mesh.set_mobility(u.ComponentMobility.MOVABLE)
    mesh.set_static_mesh(pp.ASSETS.load_asset("/Engine/BasicShapes/Cube"))
    mesh.set_material(0, feedback_material(signature, plate=True))
    mesh.set_collision_profile_name("NoCollision")
    mesh.set_editor_property("cast_shadow", False)
    plate.set_actor_scale3d(u.Vector(0.002, PLATE_WIDTH / 100, PLATE_HEIGHT / 100))
    plate.set_actor_hidden_in_game(True)
    plate.set_actor_enable_collision(False)

    feedback = actors.spawn_actor_from_class(u.TextRenderActor, centre, facing)
    feedback.set_actor_label("Elcentralens reparationsstatus")
    feedback.set_actor_hidden_in_game(True)
    feedback.set_actor_enable_collision(False)
    text = feedback.get_component_by_class(u.TextRenderComponent)
    sign_font.use(text)
    text.set_text_material(feedback_material(signature))
    text.set_editor_property("cast_shadow", False)
    text.set_horizontal_alignment(u.HorizTextAligment.EHTA_CENTER)
    text.set_vertical_alignment(u.VerticalTextAligment.EVRTA_TEXT_CENTER)
    size = 5.25
    text.set_world_size(size)
    for hold in (HOLD_PAD, HOLD_KEY):
        text.set_text(u.Text(hold + "100%"))
        bounds = text.get_text_local_size()
        size /= max(1, bounds.y / (PLATE_WIDTH - 2), bounds.z / (PLATE_HEIGHT - 2))
        text.set_world_size(size)
    text.set_text(u.Text(""))
    return feedback, plate


def build(actors, door, listener, project, spec, cabinet, leds, add_target, add_pick):
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")
                               + json.dumps(spec, sort_keys=True).encode()).hexdigest()
    sounds = power_audio.build(project, spec)
    controller_class = controller(door, listener, spec, sounds, signature)
    material = spark_material(spec, signature)
    centre = spec["pick"]["centre"]["unreal"]
    pivot = u.Vector(*centre)
    fuse = add_target(actors, door, ID, 3, centre, u.Rotator(), TargetOpen=False,
                      ClosedLocation=pivot, OpenLocation=pivot, Seconds=0)
    fuse.set_actor_label("Elcentralen")
    fuse.tags = [u.Name("interact:" + ID), u.Name("kind:fusebox")]
    pick = add_pick(actors, fuse, "Elcentralens reglage", "fusebox-use", centre, spec["pick"]["halfCm"], u.Rotator())
    pick.set_actor_enable_collision(cabinet.get_editor_property("TargetOpen"))
    place = u.Vector(*spec["spark"]["position"]["unreal"])
    spark = actors.spawn_actor_from_class(u.StaticMeshActor, place)
    spark.set_actor_label("Elcentralens gnista")
    mesh = spark.static_mesh_component
    mesh.set_mobility(u.ComponentMobility.MOVABLE)
    mesh.set_static_mesh(pp.ASSETS.load_asset("/Engine/BasicShapes/Plane.Plane"))
    mesh.set_material(0, material)
    mesh.set_collision_profile_name("NoCollision")
    mesh.set_editor_property("cast_shadow", False)
    spark.set_actor_scale3d(u.Vector(*[spec["spark"]["size"]] * 3))
    spark.set_actor_hidden_in_game(True)
    lamp = actors.spawn_actor_from_class(u.PointLight, place)
    lamp.set_actor_label("Elcentralens blixtljus")
    light = lamp.get_component_by_class(u.PointLightComponent)
    light.set_mobility(u.ComponentMobility.MOVABLE)
    rgb = [spec["spark"]["color"] >> shift & 255 for shift in (16, 8, 0)]
    light.set_editor_property("light_color", u.Color(*rgb, 255))
    light.set_editor_property("attenuation_radius", 135)
    light.set_intensity(0)
    feedback, plate = repair_prompt(actors, place, u.Vector(*spec["normal"]), signature)
    actor = actors.spawn_actor_from_class(controller_class, place)
    actor.set_actor_label("Elcentralens strömstyrning")
    actor.tags = [u.Name("lunden:power")]
    flicker, crackles = zip(*(flicker_step(i, spec) for i in range(math.ceil(spec["buzz"] * spec["flicker"]))))
    values = {"Cabinet": cabinet, "Fuse": fuse, "Pick": pick, "Leds": leds, "Spark": spark,
              "SparkLight": lamp, "Feedback": feedback, "FeedbackPlate": plate,
              "FlickerSteps": list(flicker), "CrackleSteps": list(crackles)}
    for name, value in values.items():
        actor.set_editor_property(name, value)
    u.log(f"LUNDEN_POWER_OK {spec['cabinet']}: {spec['buzz']}s buzz, {spec['repair']}s repair")
