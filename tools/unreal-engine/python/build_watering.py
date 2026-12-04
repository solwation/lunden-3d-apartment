"""Build #2342's native can, basin-tap jobs and persistent living-room plant care."""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
ROOT = "/Game/Lunden/Watering"
COMPONENT = ROOT + "/BPC_LundenWatering"
PROFILE = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
TAP = pp.class_path("/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor")
INTERACTION = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
SPEC_TAG = "Lunden.WateringSpec"
ME = pp.class_path(COMPONENT) + ":"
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
FUNCTIONS = ("Restore", "ApplySoils", "Commit", "Finish", "AimPlant", "TryUse")


def read_spec(path):
    contract = json.loads(path.read_text(encoding="utf-8"))["interaction"]
    spec = contract["watering"]
    if spec["can"] not in {row["id"] for row in contract["carry"]["items"]}:
        raise RuntimeError("The exported watering can must be available to the regular hand")
    if not 0 <= spec["initialMl"] < spec["capacityMl"] or not 0 < spec["doseMl"] <= spec["capacityMl"]:
        raise RuntimeError("Invalid water volume in the export")
    unique = {plant["id"] for plant in spec["plants"]}
    soil = [part["actorId"] for plant in spec["plants"] for part in plant["soil"]]
    if len(unique) != len(spec["plants"]) or not soil or len(set(soil)) != len(soil):
        raise RuntimeError("Each plant and exported soil actor needs one stable identity")
    basin_taps = {row["id"] for row in contract["taps"] if not row["shower"]}
    if not spec["taps"] or set(spec["taps"]) != basin_taps:
        raise RuntimeError("The export must distinguish normal basin taps from showers")
    return spec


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
    name, i, _ = g.loop(g.get("SoilTags"))
    plant = g.item(g.get("PlantIds"), g.item(g.get("SoilPlant"), i))
    g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("WateredIds"), ItemToFind=plant))
    obj = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=name)
    actor, _, _ = g.loop(obj)
    component = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent")
    g.branch(is_valid(g, component))
    material = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=component, ElementIndex=0)
    g.branch(is_valid(g, material))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=material, ParameterName="BaseColorFactor", Value=g.item(g.get("WetColours"), i))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=material, ParameterName="RoughnessFactor", Value=g.get("WetRoughness"))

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
    plants.ret(Used=True)


def build(spec):
    profile_class = u.load_class(None, DATA)
    if not profile_class or SAVE_MAP not in {str(n) for n in pp.BP.list_member_variable_names(pp.ASSETS.load_asset(DATA.split(".")[0]))}:
        raise RuntimeError("The production profile must provide the kitchen and watering state map first")
    bp = pp.fresh_component(COMPONENT, FUNCTIONS)
    pp.variables(bp, {"CanTag": pp.NAME, "Profile": pp.STRING, "Ready": pp.BOOL, "WaterMl": pp.INT, "WateredIds": STRINGS,
                      "InitialMl": pp.INT, "CapacityMl": pp.INT, "DoseMl": pp.INT, "PourSeconds": pp.REAL,
                      "FillSeconds": pp.REAL, "WetRoughness": pp.REAL, "TapIds": STRINGS,
                      "PlantIds": STRINGS, "PlantCentres": pp.array(pp.VEC), "PlantHalf": pp.array(pp.VEC),
                      "SoilTags": pp.array(pp.NAME), "SoilPlant": pp.array(pp.INT), "WetColours": pp.array(COLOUR),
                      "BestPlant": pp.INT, "BestPlantDistance": pp.REAL,
                      "JobCan": ACTOR, "JobTap": pp.BP.get_object_reference_type(u.load_class(None, TAP)), "JobPlant": pp.INT})
    install_state(bp)
    install_jobs(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Restore", Time=.25, bLooping=True)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    plants = spec["plants"]
    soil = [(i, s) for i, plant in enumerate(plants) for s in plant["soil"]]
    margin = spec["pickMarginCm"] / 2
    for name, value in {
        "CanTag": u.Name(spec["can"]), "InitialMl": spec["initialMl"], "CapacityMl": spec["capacityMl"],
        "DoseMl": spec["doseMl"], "PourSeconds": spec["pourSeconds"], "FillSeconds": spec["fillSeconds"],
        "WetRoughness": spec["wetRoughness"], "TapIds": spec["taps"], "PlantIds": [p["id"] for p in plants],
        "PlantCentres": [u.Vector(*p["centreCm"]) for p in plants],
        "PlantHalf": [u.Vector(*(x + margin for x in p["halfCm"])) for p in plants],
        "SoilTags": [u.Name(s["actorId"]) for _, s in soil], "SoilPlant": [i for i, _ in soil],
        "WetColours": [u.LinearColor(*(v * spec["wetDarkening"] for v in s["dryColour"]), 1) for _, s in soil],
        "JobPlant": -1,
    }.items():
        defaults.set_editor_property(name, value)
    return bp


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    measurements = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    spec = read_spec(measurements)
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(spec, sort_keys=True).encode()).hexdigest()
    asset = pp.ASSETS.load_asset(COMPONENT) if pp.ASSETS.does_asset_exist(COMPONENT) else None
    if asset and pp.ASSETS.get_metadata_tag(asset, SPEC_TAG) == stamp and "--force" not in argv:
        pp.compiled(asset)
    elif "--check" in argv:
        raise RuntimeError("Rebuild the watering assets from the current export")
    else:
        asset = build(spec)
        pp.ASSETS.set_metadata_tag(asset, SPEC_TAG, stamp)
        save(asset)
    u.log(f"LUNDEN_WATERING_OK plants={len(spec['plants'])} spec={stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
