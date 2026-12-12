"""Bind the actual carried L1007 flashlight lens and its local camera-aligned beam.

#2713: the switch's click (src/toys.js Flashlight: sfx.click on take, put and each use), src/audio.js sfx.click baked by
lift_audio.py (the lift buttons' same click) into SW_LundenFlashlightClick in the Effects class, so the Ljudeffekter and
Huvudvolym sliders set its level. The beam controller plays it once whenever the hand's FlashlightOn or FlashlightOwned
changes (a use, the first lift that switches the lamp on, putting it down); pocketing changes neither, as on the web
(src/holdable.js detach runs no hooks). Not while the hand is still restoring the saved home. The web's out(pos, 0.6) at
the lamp in the hand is within the 1.2 m reference distance, so a 2D sound at the web's gain x master is the same level.
"""

from hashlib import sha256
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_lighting as lighting
import lift_audio
import patio_glass_runtime as patio
import player_parts as pp

FOLDER = "/Game/Lunden/Generated/Flashlight"
CONTROLLER = FOLDER + "/BP_LundenFlashlight"
LIT_LENS = FOLDER + "/M_LundenFlashlightLens"
CLICK = FOLDER + "/SW_LundenFlashlightClick"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
AUDIO_PARAMS = Path(__file__).resolve().parents[1] / "audio-params.json"
HAND = pp.class_path("/Game/Lunden/Player/BPC_LundenHand")
PLAYER_CONTROLLER = "/Game/Lunden/Player/BP_LundenPlayerController"
ACTOR_TAG = "flashlight:l1007"
STAMP = "Lunden.Flashlight"
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
REPO = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve().parents[1]


def create(path, asset_type, factory):
    asset = u.AssetToolsHelpers.get_asset_tools().create_asset(path.rsplit("/", 1)[1], FOLDER, asset_type, factory)
    if not asset:
        raise RuntimeError("Could not create " + path)
    return asset


def load(path):
    return ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None


def save(asset, stamp):
    ASSETS.set_metadata_tag(asset, STAMP, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def srgb(hex_value):
    return u.Color(r=hex_value >> 16, g=(hex_value >> 8) & 255, b=hex_value & 255, a=255)


def lit_lens(profile, stamp, check):
    material = load(LIT_LENS)
    if material and ASSETS.get_metadata_tag(material, STAMP) == stamp:
        return material
    if check:
        raise RuntimeError("The lit flashlight lens material is stale")
    if material is None:
        material = create(LIT_LENS, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    tint = MEL.create_material_expression(material, u.MaterialExpressionConstant3Vector, -220, 0)
    tint.set_editor_property("constant", u.LinearColor(*profile["lensTint"], 1.0))
    if not MEL.connect_material_property(tint, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the lit lens")
    MEL.set_base_material_usage(material, u.MaterialUsage.MATUSAGE_NANITE, True)
    MEL.recompile_material(material)
    save(material, stamp)
    return material


def click_sound(stamp, check):
    """sfx.click as a mono wave in the Effects class (the web's out() gain baked in by lift_audio.bake)."""
    sound = load(CLICK)
    if sound and ASSETS.get_metadata_tag(sound, STAMP) == stamp:
        return sound
    if check:
        raise RuntimeError("The flashlight click is stale")
    effects = load(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    staging = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "LundenFlashlightAudio"
    staging.mkdir(parents=True, exist_ok=True)
    wav = staging / "SW_LundenFlashlightClick.wav"
    lift_audio.write(wav, lift_audio.bake("Click"))
    task = u.AssetImportTask()
    for field, value in {"filename": str(wav), "destination_path": FOLDER, "destination_name": CLICK.rsplit("/", 1)[1],
                         "automated": True, "replace_existing": True}.items():
        task.set_editor_property(field, value)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sound = load(CLICK)
    if not isinstance(sound, u.SoundWave):
        raise RuntimeError(f"Could not import {wav}")
    sound.set_editor_property("sound_class_object", effects)
    save(sound, stamp)
    return sound


def state_graph(bp):
    g, inputs = pp.function(bp, "SetBeam", [("TurnOn", pp.BOOL)])
    state = inputs["TurnOn"]
    g.branch(g.op("NotEqual_BoolBool", A=g.get("Emitting"), B=state))
    g.set("Emitting", state)
    g.run("SceneComponent:SetVisibility", target=g.get("Beam"), bNewVisibility=state, bPropagateToChildren=False)
    dark = g.branch(state)
    g.run("PrimitiveComponent:SetMaterial", target=g.get("Lens"), ElementIndex=g.get("LensSlot"), Material=g.get("LitMaterial"))
    off = g.fork(dark, 650)
    off.run("PrimitiveComponent:SetMaterial", target=off.get("Lens"), ElementIndex=off.get("LensSlot"), Material=off.get("OffMaterial"))


def follow_graph(bp, profile):
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    setter = bp.generated_class().get_path_name() + ":SetBeam"
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    valid = [g.pure("KismetSystemLibrary:IsValid", Object=obj) for obj in (pawn, camera)]
    missing = g.branch(g.op("BooleanAND", A=valid[0], B=valid[1]))
    hand_component = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=HAND)
    hand = pp.cast_component(g, hand_component, HAND.split(".")[0])
    cast, = [node for node in g.g.list_all_nodes() if node.get_class().get_name() == "K2Node_DynamicCast"]
    # #2713: one click per change of the hand's lamp state (see the module docstring)
    on, owned = g.get("FlashlightOn", HAND, hand), g.get("FlashlightOwned", HAND, hand)
    changed = g.op("BooleanOR", A=g.op("NotEqual_BoolBool", A=on, B=g.get("LastOn")),
                   B=g.op("NotEqual_BoolBool", A=owned, B=g.get("LastOwned")))
    onward = g.named("Utilities|FlowControl|Sequence")
    g.step(onward, exec_out="then_1")
    c = g.fork(pp.out(onward, "then_0"), 1200)
    c.branch(changed)
    c.set("LastOn", c.get("FlashlightOn", HAND, hand))
    c.set("LastOwned", c.get("FlashlightOwned", HAND, hand))
    c.branch(c.get("HomeReady", HAND, hand))
    c.run("GameplayStatics:PlaySound2D", Sound=c.get("ClickSound"), VolumeMultiplier=c.get("ClickVolume"),
          OwningActor=c.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    c.set("Clicks", c.op("Add_IntInt", A=c.get("Clicks"), B=1))
    held = g.pure(HAND + ":IsFlashlightHeld", target=hand, result="Active")
    powered = g.op("BooleanAND", A=held, B=g.get("FlashlightOn", HAND, hand))
    inactive = g.branch(powered)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    rotation = g.pure("PlayerCameraManager:GetCameraRotation", target=camera)
    forward = g.op("GetForwardVector", InRot=rotation)

    def ahead(distance):
        # Feed the wildcard vector multiplication with a real pin to preserve factor and type.
        offset = g.op("Multiply_VectorFloat", A=forward, B=g.op("Conv_IntToDouble", InInt=round(distance)))
        return g.op("Add_VectorVector", A=eye, B=offset)

    start = g.op("Subtract_VectorVector", A=ahead(profile["forwardCm"]),
                 B=g.op("MakeVector", X=0, Y=0, Z=profile["downCm"]))
    aim = g.op("FindLookAtRotation", Start=start, Target=ahead(profile["aimCm"]))
    g.run("Actor:K2_SetActorLocationAndRotation", NewLocation=start, NewRotation=aim, bSweep=False, bTeleport=True)
    g.run(setter, TurnOn=True)
    disabled = g.fork(inactive, 850).run(setter, TurnOn=False)
    for skipped in (missing, pp.out(cast, "CastFailed")):
        pp.link(skipped, pp.inp(disabled, "execute"))


def controller(profile, stamp, check, click):
    bp = load(CONTROLLER)
    if bp and ASSETS.get_metadata_tag(bp, STAMP) == stamp:
        return bp.generated_class()
    if check:
        raise RuntimeError("The flashlight Blueprint is stale")
    if bp:
        pp.events(bp)
        BP.remove_function_graph(bp, "SetBeam")
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = create(CONTROLLER, u.Blueprint, factory)
    light = lighting.components(bp, {"Beam": u.SpotLightComponent})["Beam"]
    light.set_editor_properties({"mobility": u.ComponentMobility.MOVABLE, "intensity_units": u.LightUnits.CANDELAS,
                                 "intensity": profile["intensityCd"], "attenuation_radius": profile["rangeCm"],
                                 "inner_cone_angle": profile["innerDeg"], "outer_cone_angle": profile["outerDeg"],
                                 "cast_shadows": profile["castShadow"], "use_inverse_squared_falloff": True,
                                 "light_color": srgb(profile["tint"])})
    light.set_visibility(False)
    reference = BP.get_object_reference_type
    bindings = {"Lens": reference(u.StaticMeshComponent.static_class()), "LensSlot": pp.INT,
                "OffMaterial": reference(u.MaterialInterface.static_class()),
                "LitMaterial": reference(u.MaterialInterface.static_class())}
    pp.variables(bp, {**bindings, "Emitting": pp.BOOL, "LastOn": pp.BOOL, "LastOwned": pp.BOOL, "Clicks": pp.INT,
                      "ClickSound": reference(u.SoundBase.static_class()), "ClickVolume": pp.REAL})
    for name in bindings:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    state_graph(bp)
    follow_graph(bp, profile)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    defaults.set_editor_property("ClickSound", click)
    defaults.set_editor_property("ClickVolume", json.loads(AUDIO_PARAMS.read_text(encoding="utf-8"))["masterGain"])
    save(bp, stamp)
    return bp.generated_class()


def lens_binding(thing, key):
    bindings = []
    for part in [thing, *thing.get_attached_actors(recursively_include_attached_actors=True)]:
        for face in part.get_components_by_class(u.StaticMeshComponent):
            if not face.static_mesh:
                continue
            for slot in range(face.get_num_materials()):
                source = patio.binding_source(face, slot)
                if source and source.get_name() == key:
                    bindings.append((face, slot))
    (face, slot), = bindings
    return face, slot, face.get_material(slot)


def install(check):
    data = json.loads((REPO / "unreal/Lunden/Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
    if "flashlight" not in data:
        u.log("LUNDEN_FLASHLIGHT skipped: no L1007 flashlight export")
        return
    profile = data["flashlight"]
    hand = u.get_default_object(u.load_class(None, HAND))
    index = hand.get_editor_property("FlashlightIndex")
    tags = hand.get_editor_property("ItemTags")
    if not 0 <= index < len(tags) or str(tags[index]) != profile["id"]:
        raise RuntimeError("Build the normal Hand from this export before the flashlight")
    player = load(PLAYER_CONTROLLER)
    if not player or ASSETS.get_metadata_tag(player, "Lunden.FlashlightClick") != "1":
        raise RuntimeError("Build the normal player controller with the flashlight mouse binding")
    stamp = sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(profile, sort_keys=True).encode() +
                   Path(lift_audio.__file__).read_bytes().replace(b"\r\n", b"\n") + AUDIO_PARAMS.read_bytes()).hexdigest()
    lit = lit_lens(profile, stamp, check)
    click = click_sound(stamp, check)
    cls = controller(profile, stamp, check, click)
    loader = u.EditorLoadingAndSavingUtils
    world = loader.load_map(patio.LEVEL)
    if not world:
        raise RuntimeError("Build the actual L1007 interaction map first")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    available = actors.get_all_level_actors()
    box, = (actor for actor in available if actor.actor_has_tag("carry:" + profile["id"]))
    thing = box.get_attach_parent_actor()
    face, slot, off = lens_binding(thing, profile["lensMaterial"])
    bindings = {"Lens": face, "LensSlot": slot, "OffMaterial": off, "LitMaterial": lit}
    existing = [actor for actor in available if actor.actor_has_tag(ACTOR_TAG)]
    exact = (len(existing) == 1 and existing[0].get_class() == cls
             and all(existing[0].get_editor_property(name) == value for name, value in bindings.items()))
    if not exact:
        if check:
            raise RuntimeError("The saved flashlight must refer to the current carried mesh, lens slot and materials")
        for actor in existing:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the flashlight beam controller")
        actor = actors.spawn_actor_from_class(cls, thing.get_actor_location())
        if not actor:
            raise RuntimeError("Could not spawn the flashlight beam controller")
        actor.set_actor_label("L1007 flashlight beam")
        actor.tags = [u.Name(ACTOR_TAG)]
        actor.set_editor_properties(bindings)
        if not loader.save_map(world, patio.LEVEL):
            raise RuntimeError("Could not save the flashlight binding")
    if check:
        if not MEL.has_material_usage(lit, u.MaterialUsage.MATUSAGE_NANITE):
            raise RuntimeError("The lit lens must work on its imported Nanite mesh")
        registry = u.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([FOLDER, patio.LEVEL.rsplit("/", 1)[0]], True)
        hard = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
        dependencies = {str(item) for item in registry.get_dependencies(patio.LEVEL, hard) or []}
        if not {CONTROLLER, LIT_LENS} <= dependencies:
            raise RuntimeError("The L1007 interaction map must cook the flashlight and lit lens")
    u.log(f"LUNDEN_FLASHLIGHT_OK slot={slot} rangeCm={profile['rangeCm']} check={check} changed={not exact}")


if __name__ == "__main__":
    install("--check" in sys.argv[1:])
