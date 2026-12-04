"""Install the room clock on the always-loaded generated Interaction level (#2349)."""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
from build_network import join, replace
from build_network_peers import split, string_eq

FOLDER = "/Game/Lunden/Generated/WorldClock"
CONTROL = FOLDER + "/BP_LundenWorldClock"
TABLE = FOLDER + "/ST_LundenWorldClock"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
ME = pp.class_path(CONTROL) + ":"
TAG = "Lunden.WorldClockGraph"
ACTOR_TAG = "world-time:shared"
S, K, T = "KismetStringLibrary:", "KismetSystemLibrary:", "KismetStringTableLibrary:"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
FUNCTIONS = ("ReadAnchor", "AttachSky", "ApplyAnchor")
# src/worldtime.js timeRate with DAY.minutes=1440 and DAY.spool=1.5.
NORMAL_RATE, SPOOL_RATE = 1, 5400


def real_time(g):
    # The world-frame counter can lag after a rendering stall or while PIE catches up.
    clock = g.node_of("GameplayStatics:GetAccurateRealTime")
    seconds = g.op("Conv_IntToDouble", InInt=pp.out(clock, "Seconds"))
    return add(g, seconds, pp.out(clock, "PartialSeconds"))


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def subtract(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def multiply(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def from_milliseconds(g, value):
    return g.op("Add_DateTimeTimespan", A=g.op("FromUnixTimestamp", UnixTime=0),
                B=g.op("FromMilliseconds", Milliseconds=value))


def read_anchor(bp):
    g, _ = pp.function(bp, "ReadAnchor")
    path = g.get("ClockFile")
    missing = g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    fallback = g.fork(missing, 450)
    fallback.set("HasAnchor", False)
    fallback.set("LastPacket", "")
    table = g.get("TableId")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=path))
    packet = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet")
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastPacket")))
    fields = split(g, packet, "\t")
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=fields)
    g.branch(g.op("EqualEqual_IntInt", A=count, B=6))
    g.branch(string_eq(g, g.item(fields, 0), "1"))
    numbers = []
    for i in range(1, 6):
        field = g.item(fields, i)
        number = g.pure(S + "Conv_StringToInt64", InString=field)
        g.branch(string_eq(g, field, g.pure(S + "Conv_Int64ToString", InInt=number)))
        numbers.append(g.op("Conv_Int64ToDouble", InInt=number))
    revision, stamp, received, paused, spool = numbers
    g.branch(g.op("InRange_FloatFloat", Value=revision, Min=0, Max=9007199254740991, InclusiveMin=True, InclusiveMax=True))
    g.branch(g.op("InRange_FloatFloat", Value=received, Min=946684800000, Max=4102444800000, InclusiveMin=True, InclusiveMax=True))
    stamp_distance = g.op("Abs", A=subtract(g, stamp, received))
    g.branch(g.op("LessEqual_DoubleDouble", A=stamp_distance, B=347846400000))  # 11 * 366 days
    g.branch(g.op("InRange_FloatFloat", Value=paused, Min=0, Max=1, InclusiveMin=True, InclusiveMax=True))
    g.branch(g.op("InRange_FloatFloat", Value=spool, Min=-1, Max=1, InclusiveMin=True, InclusiveMax=True))
    stopped = g.op("Greater_DoubleDouble", A=paused, B=0)
    spooling = g.op("NotEqual_DoubleDouble", A=spool, B=0)
    normal = g.op("SelectFloat", A=0, B=NORMAL_RATE, bPickA=stopped)
    rate = g.op("SelectFloat", A=multiply(g, spool, SPOOL_RATE), B=normal, bPickA=spooling)
    lag = g.op("Subtract_DateTimeDateTime", A=g.op("UtcNow"), B=from_milliseconds(g, received))
    lag_ms = g.op("FMax", A=g.op("GetTotalMilliseconds", A=lag), B=0)
    g.set("Rate", rate)
    g.set("SampleMs", add(g, stamp, multiply(g, lag_ms, g.get("Rate"))))
    g.set("SampleRealTime", real_time(g))
    g.set("LastPacket", packet)
    g.set("HasAnchor", True)


def attach_sky(bp):
    g, _ = pp.function(bp, "AttachSky")
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Sky"))))
    sky = g.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY)
    g.branch(g.pure(K + "IsValid", Object=sky))
    g.set("Sky", sky)
    owner = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    g.run("Actor:AddTickPrerequisiteActor", g.get("Sky"), PrerequisiteActor=owner)


def apply_anchor(bp, sky_class):
    g, params = pp.function(bp, "ApplyAnchor", [("Delta", pp.REAL)])
    g.branch(g.get("HasAnchor"))
    g.run(ME + "AttachSky")
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    # Manual-time captures and standalone worlds retain their original Sky settings.
    g.branch(g.get("UseClock", SKY, sky))
    elapsed = subtract(g, real_time(g), g.get("SampleRealTime"))
    projected = add(g, g.get("SampleMs"), multiply(g, elapsed, multiply(g, g.get("Rate"), 1000)))
    projected = g.op("FClamp", Value=projected, Min=-62135596800000, Max=253402300799999)
    date = g.node_of("KismetMathLibrary:BreakDateTime", InDateTime=from_milliseconds(g, projected))
    for name in ("Year", "Month", "Day"):
        g.set(name, pp.out(date, name), SKY, sky)
    terms = [g.op("Conv_IntToDouble", InInt=pp.out(date, name)) for name in ("Hour", "Minute", "Second", "Millisecond")]
    hour = terms[0]
    for part, factor in zip(terms[1:], (1 / 60, 1 / 3600, 1 / 3600000)):
        hour = add(g, hour, multiply(g, part, factor))
    # Sky still performs its stock tick and publishes lighting. Offset just that increment
    # so a paused reading near midnight cannot trigger the same rollover every frame.
    advance = multiply(g, multiply(g, params["Delta"], g.get("TimeScale", SKY, sky)), 1 / 3600)
    g.set("Hour", subtract(g, hour, advance), SKY, sky)


def control_class():
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    bp = ASSETS.load_asset(CONTROL) if ASSETS.does_asset_exist(CONTROL) else None
    if bp and ASSETS.get_metadata_tag(bp, TAG) == signature and ASSETS.does_asset_exist(TABLE):
        return bp.generated_class()
    if bp:
        pp.events(bp)
        for name in FUNCTIONS:
            BP.remove_function_graph(bp, name)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(CONTROL.rsplit("/", 1)[1], FOLDER, u.Blueprint, factory)
    sky_class = u.load_class(None, SKY)
    if not bp or not sky_class:
        raise RuntimeError("The generated world clock needs the stock Lunden sky Blueprint")
    pp.variables(bp, {"TableAsset": BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
                      "Sky": BP.get_object_reference_type(u.Actor.static_class()), "ClockFile": pp.STRING,
                      "LastPacket": pp.STRING, "HasAnchor": pp.BOOL, "Rate": pp.REAL,
                      "SampleMs": pp.REAL, "SampleRealTime": pp.REAL})
    read_anchor(bp)
    attach_sky(bp)
    apply_anchor(bp, sky_class)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    parse = g.node_of(K + "ParseParamValue", InString=g.pure(K + "GetCommandLine"), InParam="-LundenPlayersBridge=")
    g.branch(pp.out(parse, "ReturnValue"))
    path = replace(g, pp.out(parse, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    g.branch(g.pure("BlueprintPathsLibrary:DirectoryExists", InPath=path))
    g.set("ClockFile", join(g, [path, "/world-time.csv"]))
    g.run(ME + "AttachSky")
    g.run(ME + "ReadAnchor")
    g.run(K + "K2_SetTimer", FunctionName="ReadAnchor", Time=.2, bLooping=True, bMaxOncePerFrame=True)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    g.run(ME + "ApplyAnchor", Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    table = ASSETS.load_asset(TABLE) if ASSETS.does_asset_exist(TABLE) else None
    if not table:
        table = u.AssetToolsHelpers.get_asset_tools().create_asset(TABLE.rsplit("/", 1)[1], FOLDER, u.StringTable, u.StringTableFactory())
        if not table or not ASSETS.save_loaded_asset(table, only_if_is_dirty=False):
            raise RuntimeError("Could not save the world clock's string table")
    u.get_default_object(bp.generated_class()).set_editor_properties(
        {"TableAsset": table, "TableId": u.StringTableLibrary.get_table_id(table)})
    ASSETS.set_metadata_tag(bp, TAG, signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the generated world clock")
    return bp.generated_class()


def install(check):
    cls = u.load_class(None, pp.class_path(CONTROL)) if check else control_class()
    if not cls or not ASSETS.does_asset_exist(TABLE):
        raise RuntimeError("Build the generated world clock first")
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the courtyard interaction level first")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    available = actors.get_all_level_actors()
    clocks = [a for a in available if a.actor_has_tag(ACTOR_TAG)]
    exact = len(clocks) == 1 and clocks[0].get_class() == cls
    if check and not exact:
        raise RuntimeError("The interaction level must contain exactly one shared clock")
    if not exact:
        for actor in clocks:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the previous shared clock")
        actor = actors.spawn_actor_from_class(cls, u.Vector(), u.Rotator())
        if not actor:
            raise RuntimeError("Could not place the shared clock in the interaction level")
        actor.set_actor_label("Shared world clock")
        actor.tags = [u.Name(ACTOR_TAG)]
        if not levels.save_map(world, LEVEL):
            raise RuntimeError("Could not save the interaction level containing the shared clock")
    cats = sum(a.actor_has_tag("courtyard-cat:Kanel") for a in available)
    if check:
        project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
        measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
        if measurements.get("interaction", {}).get("courtyardCat") and cats != 1:
            raise RuntimeError("The generated interaction level must still contain the exported cat")
        registry = u.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([FOLDER, LEVEL.rsplit("/", 1)[0]], True)
        hard = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
        for package, dependency in ((LEVEL, CONTROL), (CONTROL, TABLE)):
            if dependency not in [str(item) for item in registry.get_dependencies(package, hard) or []]:
                raise RuntimeError(f"The cook dependency {package} → {dependency} is missing")
    u.log(f"LUNDEN_WORLD_CLOCK_OK clock=1 Kanel={cats}")


if __name__ == "__main__":
    install("--check" in sys.argv[1:])
