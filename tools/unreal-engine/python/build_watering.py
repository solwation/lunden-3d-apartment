"""Build #2342's native can, basin-tap jobs and persistent plant care, shared with the web's players (#2650).

The plants are every exported L1007 planting with soil (measurements.json interaction.watering: the living-room palm and
zamioculcas, and since #2650 the pot plants the secretary, the string shelf and the dressers carry), with the web's
src/watering.js ids; since #2893 also the window boards' pots, `sill:<sill>:<k>`, whose leaves and flowers come twice,
dry and wet as src/watering.js tintPot shapes them, and the component shows the one that matches). The watered list is the web's LifeParts `watering` part (src/lifeshare.js): the launcher passes the
room's word as a `wat welcomes rev has [id ...]` row of the Shared table (unreal/Launcher/SharedRoom.cs) and sends the
game's `shared\tlx\twatering\t<ids>`. As on the web, the room's word replaces ours when we join (and is saved), a
room without one is told ours, and every later change of ours is told. Ids this game has no planting for are kept and
told back unchanged, so a Windows player never dries them.

#2894: the visible pour (src/watering.js waterPlant animate): for `pourSeconds` the held can rolls by
`WATERING.tilt * sin(pi k)` about the view's axis, a thin stream (`streamRadius`, the web's colour and opacity, unlit as
its MeshBasicMaterial) runs from the spout to the plant's soil while 0 < k < 1, and sfx.pour plays at the can (the
coffee's baked SW_LundenCoffeePour: the same function and 1.2 s). The can's stand (`wateringCanRack`) is its exported
home, where the hand's normal E puts it back (build_hand.py AimsHome).
"""
import hashlib
import json
import re
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
from build_network import join  # noqa: E402
from build_network_peers import string_eq, split, local_value  # noqa: E402
ROOT = "/Game/Lunden/Watering"
COMPONENT = ROOT + "/BPC_LundenWatering"
PROFILE = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
TAP = pp.class_path("/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor")
INTERACTION = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
SPEC_TAG = "Lunden.WateringSpec"
ME = pp.class_path(COMPONENT) + ":"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
RC = pp.class_path(ROOM)
UNSENT = "?"  # LastSig before the room has heard ours (no list of ids is "?")
PART_EVERY = .5  # s: LIFE_SYNC.partEvery, a part is told at most this often
DATA = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
SAVE_MAP = "KitchenValues"
CAN_VOLUME = "l1007.watering.can.ml"
PLANT_WET = "l1007.watering.plant."
MAP = "/Script/Engine.BlueprintMapLibrary:"
K = "KismetSystemLibrary:"
A = "KismetArrayLibrary:"
S = "KismetStringLibrary:"
G = "GameplayStatics:"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
COLOUR = pp.BP.get_struct_type(u.LinearColor.static_struct())
STRINGS = pp.array(pp.STRING)
WEB = PROJECT.parents[1]
STREAM_SHAPE = "/Engine/BasicShapes/Cylinder.Cylinder"  # 100 cm high, 50 cm radius, centred
STREAM_MATERIAL = ROOT + "/M_LundenWateringStream"
POUR_WAVE = "/Game/Lunden/Generated/Kitchen/CoffeeAudio/SW_LundenCoffeePour"  # coffee_audio.py: sfx.pour(pos, 1.2)
FUNCTIONS = ("MakeStream", "StartPour", "PourTick", "EndPour", "Restore", "ApplySoils", "Commit", "Finish", "AimPlant", "TryUse",
             "WireIds", "Signature", "StoreProfile", "Tell", "SetManual", "LoadShared", "StepShared", "OfflineShared", "SyncShared")


def read_spec(path):
    contract = json.loads(path.read_text(encoding="utf-8"))["interaction"]
    spec = contract["watering"]
    if spec["can"] not in {row["id"] for row in contract["carry"]["items"]}:
        raise RuntimeError("The exported watering can must be available to the regular hand")
    if not 0 <= spec["initialMl"] < spec["capacityMl"] or not 0 < spec["doseMl"] <= spec["capacityMl"]:
        raise RuntimeError("Invalid water volume in the export")
    unique = {plant["id"] for plant in spec["plants"]}
    soil = [part["actorId"] for plant in spec["plants"] for part in plant["soil"]]
    soil += [part["actorId"] for plant in spec["plants"] for part in plant.get("leaves", [])]
    if len(unique) != len(spec["plants"]) or not soil or len(set(soil)) != len(soil):
        raise RuntimeError("Each plant and exported soil actor needs one stable identity")
    basin_taps = {row["id"] for row in contract["taps"] if not row["shower"]}
    if not spec["taps"] or set(spec["taps"]) != basin_taps:
        raise RuntimeError("The export must distinguish normal basin taps from showers")
    return spec


def web_pour():
    """WATERING.tilt, streamRadius and can (src/config.js); the stream's colour and opacity (src/watering.js); the spout
    where src/wateringmodels.js puts `spoutEnd` (r + spout, 0.85 h), in the exported can's frame (web x, y, z -> x, z, y)."""
    config = (WEB / "src/config.js").read_text(encoding="utf-8")
    block = re.search(r"export const WATERING = \{(.*?)\n\};", config, re.S).group(1)
    can = re.search(r"\bcan: \{([^}]*)\}", block).group(1)

    def num(name, text):
        return float(re.search(r"\b" + name + r": *([\d.]+)", text).group(1))
    model = (WEB / "src/wateringmodels.js").read_text(encoding="utf-8")
    if "spoutEnd.position.set(C.r+C.spout,C.h*.85,0)" not in model:
        raise RuntimeError("src/wateringmodels.js moved the spout's end: update web_pour")
    look = re.search(r"CylinderGeometry\(P\.streamRadius.*?color:0x([0-9a-fA-F]{6}),transparent:true,opacity:([\d.]+)",
                     (WEB / "src/watering.js").read_text(encoding="utf-8"))
    r, h, spout = num("r", can), num("h", can), num("spout", can)
    return {"tiltDegrees": num("tilt", block) * 180 / 3.141592653589793, "streamRadiusCm": num("streamRadius", block) * 100,
            "spoutCm": [round((r + spout) * 100, 3), 0, round(h * .85 * 100, 3)],
            "colour": look.group(1).lower(), "opacity": float(look.group(2))}


def srgb_to_linear(c):
    return c * 0.0773993808 if c < 0.04045 else (c * 0.9478672986 + 0.0521327014) ** 2.4


def stream_material(pour, stamp):
    """Unlit, translucent, the web's colour and opacity (MeshBasicMaterial)."""
    mel = u.MaterialEditingLibrary
    if pp.ASSETS.does_asset_exist(STREAM_MATERIAL):
        mat = pp.ASSETS.load_asset(STREAM_MATERIAL)
        if pp.ASSETS.get_metadata_tag(mat, SPEC_TAG) == stamp:
            return mat
        mel.delete_all_material_expressions(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset("M_LundenWateringStream", ROOT, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    rgb = [srgb_to_linear(int(pour["colour"][i:i + 2], 16) / 255) for i in (0, 2, 4)]
    colour = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -400, 0)
    colour.set_editor_property("constant", u.LinearColor(*rgb, 1))
    opacity = mel.create_material_expression(mat, u.MaterialExpressionConstant, -400, 200)
    opacity.set_editor_property("r", pour["opacity"])
    if not (mel.connect_material_property(colour, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            and mel.connect_material_property(opacity, "", u.MaterialProperty.MP_OPACITY)):
        raise RuntimeError("Could not wire the watering stream material")
    if errors := list(mel.recompile_material(mat)):
        raise RuntimeError(f"{STREAM_MATERIAL} failed to compile: {errors}")
    pp.ASSETS.set_metadata_tag(mat, SPEC_TAG, stamp)
    if not pp.ASSETS.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + STREAM_MATERIAL)
    return mat


def install_pour(bp):
    """#2894: the stream, the can's tilt and the pour sound of src/watering.js waterPlant's animate."""
    # MakeStream(): the stream's mesh, not attached (its transform is the world's), no collision, no shadow, hidden
    g, _ = pp.function(bp, "MakeStream")
    owner = g.pure("ActorComponent:GetOwner")
    add = g.node_of("Actor:AddComponentByClass", target=owner, Class="/Script/Engine.StaticMeshComponent",
                    bManualAttachment=True, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
    part = g.cast(pp.out(add, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
    g.set("Stream", part)
    g.run("SceneComponent:SetMobility", target=part, NewMobility="Movable")
    g.run("StaticMeshComponent:SetStaticMesh", target=part, NewMesh=g.get("StreamShape"))
    g.run("PrimitiveComponent:SetMaterial", target=part, ElementIndex=0, Material=g.get("StreamMaterial"))
    g.run("PrimitiveComponent:SetCollisionEnabled", target=part, NewType="NoCollision")
    g.run("PrimitiveComponent:SetCastShadow", target=part, NewCastShadow=False)
    g.run("SceneComponent:SetVisibility", target=part, bNewVisibility=False, bPropagateToChildren=False)

    # PourTick(): k of the pour; the can rolls tilt * sin(pi k), the stream runs spout -> soil while 0 < k < 1
    g, _ = pp.function(bp, "PourTick")
    g.branch(g.get("Pouring"))
    can = g.get("JobCan")
    g.branch(is_valid(g, can))
    elapsed = g.op("Subtract_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("PourStart"))
    g.set("PourK", g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=elapsed, B=g.get("PourSeconds")), Min=0, Max=1))
    k = g.get("PourK")
    roll = g.op("Multiply_DoubleDouble", A=g.get("TiltDegrees"), B=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=k, B=3.141592653589793)))
    g.run("Actor:K2_SetActorRelativeRotation", target=can, bSweep=False, bTeleport=True,
          NewRelativeRotation=g.op("ComposeRotators", A=g.get("PourBase"), B=g.op("MakeRotator", Roll=roll)))
    g.set("SpoutAt", g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=can), Location=g.get("SpoutLocal")))
    spout = g.get("SpoutAt")
    soil = g.item(g.get("SoilPoints"), g.op("Max", A=g.get("JobPlant"), B=0))
    d = g.op("Subtract_VectorVector", A=soil, B=spout)
    stream = g.get("Stream")
    g.branch(is_valid(g, stream))
    width = g.op("Divide_DoubleDouble", A=g.get("StreamRadiusCm"), B=50)
    # (VLerp: the promotable Multiply_VectorFloat turns a literal .5 into a zero vector)
    middle = g.op("VLerp", A=spout, B=soil, Alpha=.5)
    g.set("StreamAt", middle)
    g.run("SceneComponent:K2_SetWorldTransform", target=stream, bSweep=False, bTeleport=True,
          NewTransform=g.op("MakeTransform", Location=g.get("StreamAt"), Rotation=g.op("MakeRotFromZ", Z=d),
                            Scale=g.op("MakeVector", X=width, Y=width, Z=g.op("Divide_DoubleDouble", A=g.op("VSize", A=d), B=100))))
    g.run("SceneComponent:SetVisibility", target=stream, bPropagateToChildren=False,
          bNewVisibility=g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=k, B=0), B=g.op("Less_DoubleDouble", A=k, B=1)))

    # StartPour(): from the can's pose in the hand now; the pour sound at the can
    g, _ = pp.function(bp, "StartPour")
    can = g.get("JobCan")
    g.branch(is_valid(g, can))
    rel = g.op("MakeRelativeTransform", A=g.pure("Actor:GetTransform", target=can),
               RelativeTo=g.pure("Actor:GetTransform", target=g.pure("Actor:GetAttachParentActor", target=can)))
    g.set("PourBase", pp.out(g.node_of("KismetMathLibrary:BreakTransform", InTransform=rel), "Rotation"))
    g.set("PourStart", g.pure(G + "GetTimeSeconds"))
    g.set("PourK", 0.0)
    g.set("Pouring", True)
    g.set("Pours", g.op("Add_IntInt", A=g.get("Pours"), B=1))
    g.set("PourVoice", g.pure(G + "SpawnSoundAtLocation", Sound=g.get("PourSound"),
                              Location=g.pure("Actor:K2_GetActorLocation", target=can)))
    g.run(ME + "PourTick")
    g.run(K + "K2_SetTimer", FunctionName="PourTick", Time=1 / 60, bLooping=True)

    # EndPour(): the stream hidden, the can back in its pose (the web's stop)
    g, _ = pp.function(bp, "EndPour")
    g.run(K + "K2_ClearTimer", FunctionName="PourTick")
    g.branch(g.get("Pouring"))
    g.set("Pouring", False)
    stream = g.get("Stream")
    g.branch(is_valid(g, stream))
    g.run("SceneComponent:SetVisibility", target=stream, bNewVisibility=False, bPropagateToChildren=False)
    can = g.get("JobCan")
    g.branch(is_valid(g, can))
    g.run("Actor:K2_SetActorRelativeRotation", target=can, NewRelativeRotation=g.get("PourBase"), bSweep=False, bTeleport=True)


def save(asset):
    pp.compiled(asset)
    if not pp.ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_name()}")


def is_valid(g, obj):
    return g.pure(K + "IsValid", Object=obj)


def camera(g):
    return g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)


def water_profile(g):
    return g.pure(PROFILE + ":LoadSave", result="Save")


def plant_key(g, ident):
    return g.pure(S + "Concat_StrStr", A=PLANT_WET, B=ident)


def install_state(bp):
    g, _ = pp.function(bp, "ApplySoils")
    name, i, soils_done = g.loop(g.get("SoilTags"))
    plant = g.item(g.get("PlantIds"), g.item(g.get("SoilPlant"), i))
    wet = local_value(g, "Wet", pp.BOOL, g.pure(A + "Array_Contains", TargetArray=g.get("WateredIds"), ItemToFind=plant))
    # #2650: a plant the room says is dry again gets its dry soil back (a soil never made wet keeps its own material)
    g.branch(g.op("BooleanOR", A=wet, B=g.pure(A + "Array_Contains", TargetArray=g.get("ShownWet"), ItemToFind=name)))
    obj = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=name)
    actor, _, _ = g.loop(obj)
    component = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent")
    g.branch(is_valid(g, component))
    material = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=component, ElementIndex=0)
    g.branch(is_valid(g, material))
    colour = g.pure("KismetMathLibrary:SelectColor", A=g.item(g.get("WetColours"), i), B=g.item(g.get("DryColours"), i), bPickA=wet)
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=material, ParameterName="BaseColorFactor", Value=colour)
    rough = g.op("SelectFloat", A=g.get("WetRoughness"), B=g.item(g.get("DryRoughness"), i), bPickA=wet)
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=material, ParameterName="RoughnessFactor", Value=rough)
    g.run(A + "Array_AddUnique", TargetArray=g.get("ShownWet"), NewItem=name)
    # #2893: a window-board pot's leaves and flowers: the dry (lower, darker) or the wet variant shows
    g = g.fork(soils_done, 900)
    tag, j, _ = g.loop(g.get("LeafTags"))
    leaf_wet = g.pure(A + "Array_Contains", TargetArray=g.get("WateredIds"),
                      ItemToFind=g.item(g.get("PlantIds"), g.item(g.get("LeafPlant"), j)))
    hide = local_value(g, "Hide", pp.BOOL, g.op("NotEqual_BoolBool", A=leaf_wet, B=g.item(g.get("LeafWet"), j)))
    leaf, _, _ = g.loop(g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
    g.run("Actor:SetActorHiddenInGame", target=leaf, bNewHidden=hide)

    g, _ = pp.function(bp, "Restore")
    level = g.pure(G + "GetStreamingLevel", PackageName=INTERACTION)
    g.branch(is_valid(g, level))
    g.branch(g.pure("LevelStreaming:IsLevelVisible", target=level))
    loaded = water_profile(g)
    g.branch(is_valid(g, loaded))
    g.set("Profile", g.get("PlayerId", DATA, loaded))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Profile"))))
    g.run(K + "K2_ClearTimer", FunctionName="Restore")
    values = g.get(SAVE_MAP, DATA, loaded)
    volume = g.node_of(MAP + "Map_Find", TargetMap=values, Key=CAN_VOLUME)
    restored = g.op("Clamp", Value=g.op("Round", A=pp.out(volume, "Value")), Min=0, Max=g.get("CapacityMl"))
    g.set("WaterMl", g.op("SelectInt", A=restored, B=g.get("InitialMl"), bPickA=pp.out(volume, "ReturnValue")))
    ident, _, done = g.loop(g.get("PlantIds"))
    mark = g.node_of(MAP + "Map_Find", TargetMap=values, Key=plant_key(g, ident))
    g.branch(g.op("Greater_DoubleDouble", A=pp.out(mark, "Value"), B=.5))
    g.run(A + "Array_AddUnique", TargetArray=g.get("WateredIds"), NewItem=ident)
    g.exec = done
    g.run(ME + "ApplySoils")
    g.set("Ready", True)

    g, p = pp.function(bp, "Commit", [("Plant", pp.INT), ("WaterMl", pp.INT)])
    # Read immediately before writing so other profile fields and the kitchen's keys survive either write order.
    saved = water_profile(g)
    g.branch(is_valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", DATA, saved), B=g.get("Profile")))
    values = g.get(SAVE_MAP, DATA, saved)
    g.run(MAP + "Map_Add", TargetMap=values, Key=CAN_VOLUME, Value=g.op("Conv_IntToDouble", InInt=p["WaterMl"]))
    no_plant = g.branch(g.op("GreaterEqual_IntInt", A=p["Plant"], B=0))
    ident = g.item(g.get("PlantIds"), p["Plant"])
    g.run(MAP + "Map_Add", TargetMap=values, Key=plant_key(g, ident), Value=1.0)
    store = g.at(g.g.add_branch_node())
    pp.feed(store, "Condition", True)
    pp.link(no_plant, pp.inp(store, "execute"))
    g.step(store)
    written = g.run(PROFILE + ":WriteSave", Save=saved)
    g.branch(pp.out(written, "Success"))
    g.set("WaterMl", p["WaterMl"])
    g.branch(g.op("GreaterEqual_IntInt", A=p["Plant"], B=0))
    g.run(A + "Array_AddUnique", TargetArray=g.get("WateredIds"), NewItem=ident)
    g.run(ME + "ApplySoils")


def install_jobs(bp):
    g, _ = pp.function(bp, "Finish")
    g.run(ME + "EndPour")  # #2894
    can = g.get("JobCan")
    g.branch(is_valid(g, can))
    held = g.pure("Actor:GetAttachParentActor", target=can)
    g.branch(g.op("EqualEqual_ObjectObject", A=held, B=camera(g)))
    for_plants = g.branch(g.op("GreaterEqual_IntInt", A=g.get("JobPlant"), B=0))
    g.run(ME + "Commit", Plant=g.get("JobPlant"),
          WaterMl=g.op("Subtract_IntInt", A=g.get("WaterMl"), B=g.get("DoseMl")))
    fill = g.fork(for_plants, 450)
    tap = fill.get("JobTap")
    fill.branch(is_valid(fill, tap))
    fill.branch(fill.get("TargetOpen", TAP, tap))
    fill.run(ME + "Commit", Plant=-1, WaterMl=fill.get("CapacityMl"))

    g, p = pp.function(bp, "AimPlant", [("Eye", pp.VEC), ("Ahead", pp.VEC), ("Distance", pp.REAL)], [("Plant", pp.INT)])
    g.set("BestPlant", -1)
    g.set("BestPlantDistance", p["Distance"])
    centre, i, done = g.loop(g.get("PlantCentres"))
    ahead = p["Ahead"]
    limit = g.get("BestPlantDistance")
    extent = g.item(g.get("PlantHalf"), i)
    far = g.op("Add_VectorVector", A=p["Eye"], B=g.op("Multiply_VectorFloat", A=ahead, B=p["Distance"]))
    point = g.op("FindClosestPointOnSegment", Point=centre, SegmentStart=p["Eye"], SegmentEnd=far)
    g.branch(g.op("IsPointInBox", Point=point, BoxOrigin=centre, BoxExtent=extent))
    distance = g.op("Dot_VectorVector", A=g.op("Subtract_VectorVector", A=point, B=p["Eye"]), B=ahead)
    g.branch(g.op("Greater_DoubleDouble", A=distance, B=0))
    # Keep the first hit when two plant bounds meet at the trace endpoint (all units are centimetres).
    first = g.op("Less_IntInt", A=g.get("BestPlant"), B=0)
    nearer = g.op("Less_DoubleDouble", A=distance, B=g.op("Subtract_DoubleDouble", A=limit, B=.01))
    g.branch(g.op("BooleanOR", A=first, B=nearer))
    g.set("BestPlantDistance", distance)
    g.set("BestPlant", i)
    done = g.fork(done, 550)
    done.ret(Plant=done.get("BestPlant"))

    g, p = pp.function(bp, "TryUse", [("Can", ACTOR), ("Eye", pp.VEC), ("Ahead", pp.VEC),
                                      ("HitActor", ACTOR), ("Distance", pp.REAL)], [("Used", pp.BOOL)])
    no_can = g.branch(is_valid(g, p["Can"]))
    other = g.branch(g.pure("Actor:ActorHasTag", target=p["Can"], Tag=g.get("CanTag")))
    unready = g.branch(g.get("Ready"))
    for y, pin in enumerate((no_can, other, unready), 1):
        g.fork(pin, y * 230).ret(Used=False)
    idle = g.branch(g.pure(K + "K2_IsTimerActive", FunctionName="Finish"))
    g.ret(Used=True)
    g = g.fork(idle, 920)
    # The tap box, as for the normal doorway trace, is attached to its interactable.
    missed = g.branch(is_valid(g, p["HitActor"]))
    parent = g.pure("Actor:GetAttachParentActor", target=p["HitActor"])
    cast = g.at(g.g.create_node_from_name("Utilities|Casting|CastToActor", u.Vector2D(), []))
    if not g.g.retarget_node_class(cast, u.Actor.static_class(), u.load_class(None, TAP)):
        raise RuntimeError("Could not cast to the basin tap")
    g.step(cast)
    pp.link(parent, pp.inp(cast, "Object"))
    tap = pp.cast_out(cast)
    unsupported = g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("TapIds"), ItemToFind=g.get("Id", TAP, tap)))
    closed = g.branch(g.get("TargetOpen", TAP, tap))
    turn_on = g.fork(closed, 1250)
    turn_on.run(TAP + ":OpenDoor", target=tap)
    turn_on.ret(Used=True)
    full = g.branch(g.op("Less_IntInt", A=g.get("WaterMl"), B=g.get("CapacityMl")))
    turn_off = g.fork(full, 1550)
    turn_off.run(TAP + ":CloseDoor", target=tap)
    turn_off.ret(Used=True)
    g.set("JobCan", p["Can"])
    g.set("JobTap", tap)
    g.set("JobPlant", -1)
    g.run(K + "K2_SetTimer", FunctionName="Finish", Time=g.get("FillSeconds"), bLooping=False)
    g.ret(Used=True)

    merge = g.at(g.g.add_branch_node())
    pp.feed(merge, "Condition", True)
    for pin in (missed, pp.out(cast, "CastFailed"), unsupported):
        pp.link(pin, pp.inp(merge, "execute"))
    plants = g.fork(pp.out(merge, "then"), 1850)
    plant = pp.out(plants.run(ME + "AimPlant", Eye=p["Eye"], Ahead=p["Ahead"], Distance=p["Distance"]), "Plant")
    aimed = plants.branch(plants.op("GreaterEqual_IntInt", A=plant, B=0))
    plants.fork(aimed, 2080).ret(Used=False)
    empty = plants.branch(plants.op("GreaterEqual_IntInt", A=plants.get("WaterMl"), B=plants.get("DoseMl")))
    wet = plants.branch(plants.op("Not_PreBool", A=plants.pure(A + "Array_Contains", TargetArray=plants.get("WateredIds"),
                                                              ItemToFind=plants.item(plants.get("PlantIds"), plant))))
    for y, pin in enumerate((empty, wet), 10):
        plants.fork(pin, y * 230).ret(Used=True)
    plants.set("JobCan", p["Can"])
    plants.set("JobPlant", plant)
    plants.run(K + "K2_SetTimer", FunctionName="Finish", Time=plants.get("PourSeconds"), bLooping=False)
    plants.run(ME + "StartPour")  # #2894
    plants.ret(Used=True)


def install_shared(bp):
    # WireIds() -> Ids: the part as this game says it (src/watering.js save): our watered plants, then the room's others
    g, _ = pp.function(bp, "WireIds", outputs=[("Ids", STRINGS)])
    ids = local_value(g, "Out", STRINGS, g.get("ForeignIds"))
    ident, _, done = g.loop(g.get("PlantIds"))
    g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("WateredIds"), ItemToFind=ident))
    g.run(A + "Array_Insert", TargetArray=ids, NewItem=ident, Index=g.pure(A + "Array_Length", TargetArray=ids))
    g.fork(done, 500).ret(Ids=ids)

    g, _ = pp.function(bp, "Signature", outputs=[("Sig", pp.STRING)])
    g.ret(Sig=g.pure(S + "JoinStringArray", SourceArray=g.pure(ME + "WireIds", result="Ids"), Separator="\t"))

    # StoreProfile(): the room's word is the home's state, kept as our own (the web's load sets life.dirty)
    g, _ = pp.function(bp, "StoreProfile")
    saved = water_profile(g)
    g.branch(is_valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", DATA, saved), B=g.get("Profile")))
    values = g.get(SAVE_MAP, DATA, saved)
    ident, _, done = g.loop(g.get("PlantIds"))
    wet = g.pure(A + "Array_Contains", TargetArray=g.get("WateredIds"), ItemToFind=ident)
    g.run(MAP + "Map_Add", TargetMap=values, Key=plant_key(g, ident), Value=g.op("SelectFloat", A=1.0, B=0.0, bPickA=wet))
    g.fork(done, 500).run(PROFILE + ":WriteSave", Save=saved)

    # LoadShared(Fields): a `wat welcomes rev 1 [id ...]` row is the room's word (LifeParts.put)
    g, p = pp.function(bp, "LoadShared", [("Fields", STRINGS)])
    g.run(A + "Array_Clear", TargetArray=g.get("WateredIds"))
    g.run(A + "Array_Clear", TargetArray=g.get("ForeignIds"))
    ident, i, done = g.loop(p["Fields"])
    g.branch(g.op("Greater_IntInt", A=i, B=3))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=ident)))
    known = g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("PlantIds"), ItemToFind=ident))
    g.run(A + "Array_AddUnique", TargetArray=g.get("WateredIds"), NewItem=ident)
    g.fork(known, 450).run(A + "Array_AddUnique", TargetArray=g.get("ForeignIds"), NewItem=ident)
    g = g.fork(done, 700)
    g.run(ME + "ApplySoils")
    g.run(ME + "StoreProfile")
    g.set("LastSig", g.pure(ME + "Signature", result="Sig"))
    g.set("SharedLoads", g.op("Add_IntInt", A=g.get("SharedLoads"), B=1))

    g, p = pp.function(bp, "SetManual", [("On", pp.BOOL)])
    g.set("Manual", p["On"])

    # Tell(Command) -> Sent: through the room's transport (the PIE test, Manual, keeps it in SentShared only)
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
    g.branch(g.op("BooleanAND", A=string_eq(g, g.item(f, 0), "wat"),
                  B=g.op("GreaterEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=4)))
    rev = g.pure(S + "Conv_StringToInt", InString=g.item(f, 2))
    has = string_eq(g, g.item(f, 3), "1")
    same = g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(f, 1), B=g.get("RoomSeen")))
    # a new room state: the room's word replaces ours, or (none yet) ours is told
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
    command = g.op("SelectString", A="shared\tlx\twatering",
                   B=join(g, ["shared\tlx\twatering\t", sig]), bPickA=g.pure(S + "IsEmpty", InString=sig))
    g.branch(g.pure(ME + "Tell", result="Sent", Command=command))
    g.set("LastSig", sig)
    g.set("SentAt", now)
    g.run(A + "Array_Add", TargetArray=g.get("SentShared"), NewItem=command)

    # OfflineShared(): the connection dropped; what we see stays ours (LifeParts: not live until the next welcome)
    g, _ = pp.function(bp, "OfflineShared")
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("RoomSeen"), B=""))
    g.set("RoomSeen", "")
    g.set("Live", False)

    # SyncShared(): 5 Hz from the room component's last Shared snapshot, once the profile is restored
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


def build(spec, pour, stamp):
    profile_class = u.load_class(None, DATA)
    if not profile_class or SAVE_MAP not in {str(n) for n in pp.BP.list_member_variable_names(pp.ASSETS.load_asset(DATA.split(".")[0]))}:
        raise RuntimeError("The production profile must provide the kitchen and watering state map first")
    room_class = u.load_class(None, RC)
    if not room_class:
        raise RuntimeError("Build the shared room (build_network_shared.py) first")
    bp = pp.fresh_component(COMPONENT, FUNCTIONS)
    pp.variables(bp, {"CanTag": pp.NAME, "Profile": pp.STRING, "Ready": pp.BOOL, "WaterMl": pp.INT, "WateredIds": STRINGS,
                      "InitialMl": pp.INT, "CapacityMl": pp.INT, "DoseMl": pp.INT, "PourSeconds": pp.REAL,
                      "FillSeconds": pp.REAL, "WetRoughness": pp.REAL, "TapIds": STRINGS,
                      "PlantIds": STRINGS, "PlantCentres": pp.array(pp.VEC), "PlantHalf": pp.array(pp.VEC),
                      "SoilTags": pp.array(pp.NAME), "SoilPlant": pp.array(pp.INT), "WetColours": pp.array(COLOUR),
                      "LeafTags": pp.array(pp.NAME), "LeafPlant": pp.array(pp.INT), "LeafWet": pp.array(pp.BOOL),
                      "BestPlant": pp.INT, "BestPlantDistance": pp.REAL,
                      "JobCan": ACTOR, "JobTap": pp.BP.get_object_reference_type(u.load_class(None, TAP)), "JobPlant": pp.INT,
                      "DryColours": pp.array(COLOUR), "DryRoughness": pp.array(pp.REAL), "ShownWet": pp.array(pp.NAME),
                      "ForeignIds": STRINGS, "Room": pp.BP.get_object_reference_type(room_class), "RoomSeen": pp.STRING,
                      "Live": pp.BOOL, "SeenRev": pp.INT, "LastSig": pp.STRING, "SentAt": pp.REAL, "SentShared": STRINGS,
                      "SharedLoads": pp.INT, "Manual": pp.BOOL,
                      # #2894: the visible pour
                      "SoilPoints": pp.array(pp.VEC), "SpoutLocal": pp.VEC, "TiltDegrees": pp.REAL, "StreamRadiusCm": pp.REAL,
                      "StreamShape": pp.BP.get_object_reference_type(u.StaticMesh.static_class()),
                      "StreamMaterial": pp.BP.get_object_reference_type(u.MaterialInterface.static_class()),
                      "Stream": pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class()),
                      "PourSound": pp.BP.get_object_reference_type(u.SoundBase.static_class()),
                      "PourVoice": pp.BP.get_object_reference_type(u.AudioComponent.static_class()),
                      "Pouring": pp.BOOL, "PourStart": pp.REAL, "PourK": pp.REAL, "PourBase": pp.ROT, "SpoutAt": pp.VEC, "StreamAt": pp.VEC,
                      "Pours": pp.INT})
    install_pour(bp)
    install_state(bp)
    install_jobs(bp)
    install_shared(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Restore", Time=.25, bLooping=True)
    g.run(K + "K2_SetTimer", FunctionName="SyncShared", Time=.2, bLooping=True)
    g.run(ME + "MakeStream")
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    plants = spec["plants"]
    soil = [(i, s) for i, plant in enumerate(plants) for s in plant["soil"]]
    leaves = [(i, leaf) for i, plant in enumerate(plants) for leaf in plant.get("leaves", [])]
    margin = spec["pickMarginCm"] / 2
    for name, value in {
        "CanTag": u.Name(spec["can"]), "InitialMl": spec["initialMl"], "CapacityMl": spec["capacityMl"],
        "DoseMl": spec["doseMl"], "PourSeconds": spec["pourSeconds"], "FillSeconds": spec["fillSeconds"],
        "WetRoughness": spec["wetRoughness"], "TapIds": spec["taps"], "PlantIds": [p["id"] for p in plants],
        "PlantCentres": [u.Vector(*p["centreCm"]) for p in plants],
        "PlantHalf": [u.Vector(*(x + margin for x in p["halfCm"])) for p in plants],
        "SoilTags": [u.Name(s["actorId"]) for _, s in soil], "SoilPlant": [i for i, _ in soil],
        "WetColours": [u.LinearColor(*(v * spec["wetDarkening"] for v in s["dryColour"]), 1) for _, s in soil],
        "DryColours": [u.LinearColor(*s["dryColour"], 1) for _, s in soil],
        "DryRoughness": [s["dryRoughness"] for _, s in soil],
        "LeafTags": [u.Name(leaf["actorId"]) for _, leaf in leaves], "LeafPlant": [i for i, _ in leaves],
        "LeafWet": [bool(leaf["wet"]) for _, leaf in leaves],
        "JobPlant": -1, "SentAt": -1e9, "LastSig": UNSENT,
        "SoilPoints": [u.Vector(*p["soil"][0]["centreCm"]) for p in plants], "SpoutLocal": u.Vector(*pour["spoutCm"]),
        "TiltDegrees": pour["tiltDegrees"], "StreamRadiusCm": pour["streamRadiusCm"],
        "StreamShape": u.load_asset(STREAM_SHAPE), "StreamMaterial": stream_material(pour, stamp),
        "PourSound": u.load_asset(POUR_WAVE),
    }.items():
        defaults.set_editor_property(name, value)
    return bp


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    measurements = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    spec = read_spec(measurements)
    pour = web_pour()
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")
                           + json.dumps([spec, pour], sort_keys=True).encode()).hexdigest()
    asset = pp.ASSETS.load_asset(COMPONENT) if pp.ASSETS.does_asset_exist(COMPONENT) else None
    if asset and pp.ASSETS.get_metadata_tag(asset, SPEC_TAG) == stamp and "--force" not in argv:
        pp.compiled(asset)
    elif "--check" in argv:
        raise RuntimeError("Rebuild the watering assets from the current export")
    else:
        if not u.load_asset(POUR_WAVE):
            raise RuntimeError("Bake the coffee's sounds (build_coffee.py) first: the pour plays SW_LundenCoffeePour")
        asset = build(spec, pour, stamp)
        pp.ASSETS.set_metadata_tag(asset, SPEC_TAG, stamp)
        save(asset)
    u.log(f"LUNDEN_WATERING_OK plants={len(spec['plants'])} spec={stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
