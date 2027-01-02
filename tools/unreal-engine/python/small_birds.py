"""The web's small birds and corvids in the derived site level (#2945, part of #2663).

export-small-birds.js writes one static mesh per kind (#3555: Foundry's birds through src/birdmodel.js: sparrow, jackdaw, hooded crow,
magpie) into the zone `small-birds`, and loops of the web's own flocks (src/birdflock.js SmallFlock, src/corvids.js CorvidFlock on
the perches collectPerches finds on the export's site: tree crowns, roof edges, the pergola beams and the park bridge's handrails,
the courtyard's gravel and lawns and the park's glades) into `measurements.json` site.smallBirds (small-birds-day.mjs). A loop
starts and ends with the flock sitting on the same spots, so it is played at BP_LundenSky.Hour x 3600 (+ the flock's own offset)
mod its length: every Windows player, and one who joins later, sees the same flock fly in, glide down and land on its spots.

BP_LundenBirdFlock (one per flock) decides when its birds show (the web's Birds.update: BIRDS.day daylight; the small birds also
only below BIRDS.rain and without snow; the eye within the home area + BIRD_LIFE.wake) and flushes the flock: while it sits on a
group (a stay's `settled` to `until`) and the eye comes within the group's reach (the perch kind's flush distance + the spots'
spread) and height window, its clock jumps to that stay's departure, as the web's flock leaves when someone comes near (locally:
nothing goes over the wire, as on the web). BP_LundenSmallBird (one per bird) puts its bird at the key its flock's clock gives
(fixed-step binary search, straight interpolation; eased from where it was over BLEND_SECONDS after a flush) and hands flap, fold
and its wing phase to the material. M_LundenSmallBird is lit (#2952) with the web's vertex colours and does the gull shader's
wing (birds.js vert) as a World Position Offset: the folded wing swept back along the body, the wingbeat about the wing root and
the far enlargement. Logs LUNDEN_SMALL_BIRDS_OK. The gulls (#2945, gulls.py) use the same material and zone.
"""

import hashlib
import json
import math
import re
from pathlib import Path

import unreal as u

import bird_calls
import gulls
import player_parts as pp
import river_material
import snow_cover
from river_ducks import find_key, join
from river_fish import custom, expr, mask, meshes_in, new_material, primitive

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
MEL = u.MaterialEditingLibrary
ZONE = "small-birds"
MATERIAL = "M_LundenSmallBird"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
FLOCK_NAME = "BP_LundenBirdFlock"
BIRD_NAME = "BP_LundenSmallBird"
ARRAY = "KismetArrayLibrary:"
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
BODY = BP.get_object_reference_type(u.StaticMeshComponent.static_class())
BLEND_SECONDS = 0.4  # after a flush the bird eases from where it sat to where the jumped clock puts it (*guess*)
CALM_SECONDS = 1.5  # birdflock.js step: just flushed, the new course stands for a moment
DAYLIGHT = 0.3  # BIRDS.day (the export's rows carry it as `show`)
RAIN = 0.1  # BIRDS.rain
FLOCK_VARS = {
    "Sky": ACTOR, "Times": pp.array(pp.REAL), "Untils": pp.array(pp.REAL), "Centres": pp.array(pp.VEC), "Reaches": pp.array(pp.REAL),
    "Ups": pp.array(pp.REAL), "LoopLength": pp.REAL, "Offset": pp.REAL, "Flushes": pp.INT, "CalmUntil": pp.REAL, "Clock": pp.REAL,
    "Lo": pp.INT, "Hi": pp.INT, "Mid": pp.INT, "Hit": pp.BOOL, "Key": pp.INT, "Home": pp.VEC, "Reach": pp.REAL, "Fair": pp.BOOL,
    "Shown": pp.BOOL, "MinDaylight": pp.REAL, "MaxRain": pp.REAL, "Updates": pp.INT,
    # #2344: each stay's flush distance alone (Reaches is the spread of its spots plus it)
    "FlushCms": pp.array(pp.REAL),
}
BIRD_VARS = {
    "Flock": ACTOR, "Bird": ACTOR, "Body": BODY, "Sky": ACTOR, "Times": pp.array(pp.REAL), "Positions": pp.array(pp.VEC),
    "Rotations": pp.array(pp.ROT), "Flaps": pp.array(pp.REAL), "Folds": pp.array(pp.REAL), "Clock": pp.REAL, "Lo": pp.INT,
    "Hi": pp.INT, "Mid": pp.INT, "Hit": pp.BOOL, "Key": pp.INT, "Phase": pp.REAL, "FlapHz": pp.REAL, "SeenFlushes": pp.INT,
    "BlendStart": pp.REAL, "FromPosition": pp.VEC, "FromRotation": pp.ROT, "Visible": pp.BOOL, "Updates": pp.INT,
}

# birds.js vert, in the mesh's own frame (cm of the unit model: the bill along +Y, up +Z, the wings along X): the folded wing's
# outer part pulled in and swept back, the wingbeat about the wing root, then the far enlargement of the whole bird.
WING = """float3 p = P;
float w = Wing > 0.5 ? (p.x >= 0.0 ? 1.0 : -1.0) : 0.0;
float root = Root * 100.0;
float3 q = p;
float o = max(0.0, q.x * w - root);
q.x -= w * o * (1.0 - lerp(1.0, 0.14, Fold));
q.y -= o * 0.7 * Fold;
q.z += o * 0.12 * Fold;
float a = sin(Time * Hz * 6.2831853 + Phase) * FlapAngle * Flap * w;
q.x -= w * root;
float c = cos(a), s = sin(a);
float2 r = float2(q.x * c - q.z * s, q.x * s + q.z * c);
q.x = r.x + w * root;
q.z = r.y;
float k = lerp(1.0, lerp(1.0, FarScale, Enlarge), smoothstep(ScaleFrom, ScaleTo, distance(Centre, Eye)));
return q * k - p;"""


def bird_material(folder, spec):
    m = new_material(folder, MATERIAL)
    wing = spec["wing"]
    const = lambda name, y: (expr(m, u.MaterialExpressionConstant, -1100, y, r=float(wing[name])), "")
    offset = custom(m, "Lunden small bird wing (birds.js vert)", WING, {
        "P": (expr(m, u.MaterialExpressionPreSkinnedPosition, -1100, 0), ""),
        "Wing": (mask(m, expr(m, u.MaterialExpressionTextureCoordinate, -1300, 100, coordinate_index=0), "r", -1100, 100), ""),
        "Flap": (primitive(m, "Flap", 0, -1100, 200), ""),
        "Fold": (primitive(m, "Fold", 1, -1100, 300), ""),
        "Phase": (primitive(m, "Phase", 2, -1100, 400), ""),
        "Hz": (primitive(m, "Hz", 3, -1100, 500), ""),
        "Time": (expr(m, u.MaterialExpressionTime, -1100, 600), ""),
        "Centre": (expr(m, u.MaterialExpressionObjectPositionWS, -1100, 700), ""),
        "Eye": (expr(m, u.MaterialExpressionCameraPositionWS, -1100, 800), ""),
        "Root": const("root", 900), "FlapAngle": const("flapAngle", 1000), "FarScale": const("farScale", 1100),
        # #2945: the far enlargement per bird (custom data 4; the gulls 1), the small birds' BIRD_LIFE.farEnlarge by default
        "Enlarge": (expr(m, u.MaterialExpressionScalarParameter, -1100, 1200, parameter_name="Enlarge", use_custom_primitive_data=True,
                         primitive_data_index=4, default_value=float(wing["enlarge"])), ""), "ScaleFrom": const("scaleFromCm", 1300), "ScaleTo": const("scaleToCm", 1400),
    }, -600, 600, u.CustomMaterialOutputType.CMOT_FLOAT3)
    world = expr(m, u.MaterialExpressionTransform, -300, 600,
                 transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                 transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    if not MEL.connect_material_expressions(offset, "", world, ""):
        raise RuntimeError("Cannot turn the bird's wing into world space")
    colour = mask(m, expr(m, u.MaterialExpressionVertexColor, -600, 0), "rgb", -300, 0)
    for source, prop in ((colour, u.MaterialProperty.MP_BASE_COLOR),
                         (expr(m, u.MaterialExpressionConstant, -300, 150, r=0.9), u.MaterialProperty.MP_ROUGHNESS),
                         (expr(m, u.MaterialExpressionConstant, -300, 250, r=0.3), u.MaterialProperty.MP_SPECULAR),
                         (world, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)):
        if not MEL.connect_material_property(source, "", prop):
            raise RuntimeError(f"Cannot wire the small bird material's {prop}")
    m.set_editor_property("two_sided", True)
    MEL.recompile_material(m)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + MATERIAL)
    return m


def nodes_of(spec):
    return [row["node"] for row in spec["kinds"]]


def fingerprint(folder, spec):
    meshes = meshes_in(folder, nodes_of(spec))
    data = {"packages": sorted(ASSETS.list_assets(folder, recursive=True)), "meshes": {}}
    for node, mesh in meshes.items():
        material = mesh.get_material(0)
        if not material or material.get_name() != MATERIAL:
            raise RuntimeError(f"{mesh.get_name()} lost {MATERIAL}")
        data["meshes"][node] = [mesh.get_path_name(), material.get_path_name()]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(), 0, len(data["packages"])


def import_model(glb, folder, model, overrides=None):
    """The kinds' meshes as static meshes (no Nanite: World Position Offset wings), the glTF vertex colours kept, UV0.x the wing,
    then the material."""
    pipe = u.InterchangeGenericAssetsPipeline()
    meshes = pipe.get_editor_property("mesh_pipeline")
    for prop, value in (("combine_static_meshes", False), ("build_nanite", False)):
        try:
            meshes.set_editor_property(prop, value)
        except Exception:  # (not present in every engine build; checked on the result below)
            pass
    pipe.get_editor_property("material_pipeline").set_editor_property("import_materials", False)
    common = pipe.get_editor_property("common_meshes_properties")
    common.set_editor_property("force_all_mesh_as_type", u.InterchangeForceMeshType.IFMT_STATIC_MESH)
    common.set_editor_property("recompute_normals", False)
    common.set_editor_property("use_full_precision_u_vs", True)
    stack = u.InterchangePipelineStackOverride()
    stack.add_pipeline(pipe)
    task = u.AssetImportTask()
    task.filename = str(glb)
    task.destination_path = folder
    task.automated = True
    task.save = True
    task.replace_existing = True
    task.options = stack
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    found = meshes_in(folder, nodes_of(model))
    material = bird_material(folder, model)
    for mesh in found.values():
        nanite = mesh.get_editor_property("nanite_settings")
        if nanite.get_editor_property("enabled"):
            nanite.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", nanite)
        mesh.set_material(0, material)
        if not ASSETS.save_loaded_asset(mesh, only_if_is_dirty=False):
            raise RuntimeError("Cannot save " + mesh.get_path_name())


def flock_clock(g, sky_class, offset, length):
    """Clock = the sky's hour in seconds + `offset`, wrapped onto the loop (`length` s)."""
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    hour = g.op("FClamp", Value=g.get("Hour", SKY, sky), Min=0.0, Max=23.9999)
    seconds = g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=hour, B=3600.0), B=offset)
    loops = g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=seconds, B=length)))
    g.set("Clock", g.op("Subtract_DoubleDouble", A=seconds, B=g.op("Multiply_DoubleDouble", A=loops, B=length)))


def eye(g):
    manager = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    return manager, g.pure("PlayerCameraManager:GetCameraLocation", target=manager)


def flush_distances():
    """src/config.js: (flock kind, perch kind) -> the flush distance (cm): BIRD_LIFE.flush for the sparrows, each corvid's own."""
    text = (Path(__file__).resolve().parents[3] / "src/config.js").read_text(encoding="utf-8")
    table = r"flush: \{ ground: ([\d.]+), rail: ([\d.]+), roof: ([\d.]+), tree: ([\d.]+) \}"
    own = re.search(table + r", flushUp:", text)
    rows = {"sparrow": own}
    for kind in ("jackdaw", "crow", "magpie"):
        rows[kind] = re.search(r"\n    " + kind + r": \{ name:[\s\S]*?" + table, text)
    if not all(rows.values()):
        raise RuntimeError("small_birds: the flush distances of BIRD_LIFE / CORVIDS not found in src/config.js")
    return {(kind, perch): 100.0 * float(found.group(i + 1))
            for kind, found in rows.items() for i, perch in enumerate(("ground", "rail", "roof", "tree"))}


def threat_graph(bp):
    """Threat(At, K), src/birdflock.js danger: the eye (K 1) or an outdoor cat (#2344: K x the flush distance, main.js
    birdThreats) within reach of the group the flock sits on: its clock jumps to that stay's departure."""
    g, p = pp.function(bp, "Threat", [("At", pp.VEC), ("K", pp.REAL)])
    g.branch(g.get("Shown"))
    now = g.pure("KismetSystemLibrary:GetGameTimeInSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("CalmUntil")))
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=0))
    key = g.get("Key")
    clock = g.get("Clock")
    g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=clock, B=g.item(g.get("Times"), key)),
                  B=g.op("Less_DoubleDouble", A=clock, B=g.item(g.get("Untils"), key))))
    centre = g.item(g.get("Centres"), key)
    reach = g.op("Subtract_DoubleDouble", A=g.item(g.get("Reaches"), key),
                 B=g.op("Multiply_DoubleDouble", A=g.item(g.get("FlushCms"), key),
                        B=g.op("Subtract_DoubleDouble", A=1.0, B=p["K"])))
    close = g.op("Less_DoubleDouble", A=g.op("Vector_Distance2D", V1=p["At"], V2=centre), B=reach)
    height = lambda v: g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=v)
    level = g.op("Less_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=height(p["At"]), B=height(centre))), B=g.item(g.get("Ups"), key))
    g.branch(g.op("BooleanAND", A=close, B=level))
    g.set("Offset", g.op("Add_DoubleDouble", A=g.get("Offset"), B=g.op("Subtract_DoubleDouble", A=g.item(g.get("Untils"), key), B=clock)))
    g.set("Flushes", g.op("Add_IntInt", A=g.get("Flushes"), B=1))
    g.set("CalmUntil", g.op("Add_DoubleDouble", A=now, B=CALM_SECONDS))


def flock_graph(bp, me, sky_class):
    """Advance: whether the flock shows (daylight; the small birds' fair weather; the eye in the home area), then the flush: the eye
    near the group the flock sits on moves the flock's clock on to that stay's departure."""
    threat_graph(bp)  # (before Advance, which calls it)
    g, _ = pp.function(bp, "Advance")
    weather = river_material.WEATHER + "." + river_material.WEATHER.rsplit("/", 1)[1]
    daylight = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=weather, ParameterName="Daylight")
    rain = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=weather, ParameterName="Rain")
    snow = g.pure("KismetMaterialLibrary:GetScalarParameterValue",
                  Collection=snow_cover.COLLECTION + "." + snow_cover.COLLECTION.rsplit("/", 1)[1], ParameterName="SnowLies")
    fair = g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=rain, B=g.get("MaxRain")), B=g.op("Less_DoubleDouble", A=snow, B=0.5))
    weather_ok = g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=daylight, B=g.get("MinDaylight")),
                      B=g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("Fair")), B=fair))
    manager, at = eye(g)
    near = g.op("Less_DoubleDouble", A=g.op("Vector_Distance2D", V1=at, V2=g.get("Home")), B=g.get("Reach"))
    g.set("Shown", g.op("BooleanAND", A=g.op("BooleanAND", A=weather_ok, B=near), B=g.pure("KismetSystemLibrary:IsValid", Object=manager)))
    g.branch(g.get("Shown"))
    flock_clock(g, sky_class, g.get("Offset"), g.get("LoopLength"))
    now = g.pure("KismetSystemLibrary:GetGameTimeInSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("CalmUntil")))
    g.run(me + "FindKey")
    g.run(me + "Threat", At=at, K=1.0)


def bird_graph(flock_class):
    def graph(bp, me, sky_class):
        """Advance: the bird at the key its flock's clock gives, eased over BLEND_SECONDS after a flush, hidden while the flock is."""
        g, _ = pp.function(bp, "Advance")
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Flock")))
        flock = g.cast(g.get("Flock"), ("CastToActor",), u.Actor.static_class(), flock_class)
        owner = flock_class.get_path_name()
        shown = g.get("Shown", owner, flock)
        toggle = g.fork(g.branch(g.op("EqualEqual_BoolBool", A=shown, B=g.get("Visible"))), 500)
        toggle.set("Visible", toggle.get("Shown", owner, flock))
        toggle.run("Actor:SetActorHiddenInGame", toggle.get("Bird"), bNewHidden=toggle.op("Not_PreBool", A=toggle.get("Visible")))
        join(g, g.exec, toggle.exec)
        g.branch(g.get("Visible"))
        offset = g.get("Offset", owner, flock)
        flushes = g.get("Flushes", owner, flock)
        flock_clock(g, sky_class, offset, g.get("LoopLength", owner, flock))
        g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=1))
        g.run(me + "FindKey")
        last = g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=1)
        key = g.get("Key")
        after = g.op("Min", A=g.op("Add_IntInt", A=key, B=1), B=last)
        times = g.get("Times")
        t0 = g.item(times, key)
        span = g.op("FMax", A=g.op("Subtract_DoubleDouble", A=g.item(times, after), B=t0), B=0.001)
        alpha = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("Clock"), B=t0), B=span),
                     Min=0.0, Max=1.0)
        now = g.pure("KismetSystemLibrary:GetGameTimeInSeconds")
        # a new flush: ease from where the bird is now
        noted = g.fork(g.branch(g.op("EqualEqual_IntInt", A=flushes, B=g.get("SeenFlushes"))), 700)
        noted.set("SeenFlushes", noted.get("Flushes", owner, flock))
        noted.set("BlendStart", noted.pure("KismetSystemLibrary:GetGameTimeInSeconds"))
        noted.set("FromPosition", noted.pure("Actor:K2_GetActorLocation", target=noted.get("Bird")))
        noted.set("FromRotation", noted.pure("Actor:K2_GetActorRotation", target=noted.get("Bird")))
        join(g, g.exec, noted.exec)
        where = g.op("VLerp", A=g.item(g.get("Positions"), key), B=g.item(g.get("Positions"), after), Alpha=alpha)
        turn = g.op("RLerp", A=g.item(g.get("Rotations"), key), B=g.item(g.get("Rotations"), after), Alpha=alpha, bShortestPath=True)
        ease = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("BlendStart")), B=BLEND_SECONDS),
                    Min=0.0, Max=1.0)
        where = g.op("VLerp", A=g.get("FromPosition"), B=where, Alpha=ease)
        turn = g.op("RLerp", A=g.get("FromRotation"), B=turn, Alpha=ease, bShortestPath=True)
        flap = g.op("Lerp", A=g.item(g.get("Flaps"), key), B=g.item(g.get("Flaps"), after), Alpha=alpha)
        fold = g.op("Lerp", A=g.item(g.get("Folds"), key), B=g.item(g.get("Folds"), after), Alpha=alpha)
        g.run("Actor:K2_SetActorLocationAndRotation", g.get("Bird"), NewLocation=where, NewRotation=turn, bSweep=False, bTeleport=True)
        g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", g.get("Body"), DataIndex=0, Value=flap)
        g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", g.get("Body"), DataIndex=1, Value=fold)
        g.set("Updates", g.op("Add_IntInt", A=g.get("Updates"), B=1))
    return graph


def controller(folder, name, variables, graph, sky_class, start=None):
    path = folder + "/" + name
    existing = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if existing is not None and isinstance(existing, u.Blueprint):
        # #3161: keep the existing Blueprint in place so outdoor cats and site actors keep their reference
        bp = existing
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for fn in ("FindKey", "Threat", "Advance"):
            if BP.find_graph(bp, fn):
                BP.remove_function_graph(bp, fn)
        BP.compile_blueprint(bp)
    else:
        if existing is not None and not ASSETS.delete_asset(path):
            raise RuntimeError("Could not replace " + path)
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
        if not bp:
            raise RuntimeError("Could not create " + path)
    me = pp.class_path(path) + ":"
    pp.variables(bp, variables)
    for prop in variables:
        BP.set_blueprint_variable_instance_editable(bp, prop, True)
    find_key(bp, me)
    graph(bp, me, sky_class)
    events = pp.events(bp)
    pp.event(events, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    events.set("Sky", events.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    if start:
        start(events)
    pp.event(events, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    events.run(me + "Advance")
    pp.compiled(bp)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return bp.generated_class()


def build(spec, folder, spawner):
    flush = flush_distances() if spec else None
    if not spec:
        return
    if spec.get("version") != 1:
        raise RuntimeError("measurements.json site.smallBirds has an unknown version: export again")
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenSky is required for the birds' clock")
    meshes = meshes_in("/Game/Lunden/Generated/" + ZONE, nodes_of(spec))
    by_kind = {row["kind"]: row["node"] for row in spec["kinds"]}
    flock_class = controller(folder, FLOCK_NAME, FLOCK_VARS, flock_graph, sky_class)
    # the birds hide until their flock first shows them
    bird_class = controller(folder, BIRD_NAME, BIRD_VARS, bird_graph(flock_class), sky_class)
    birds = keys = 0
    corvids = []  # (loop actor, kind) for bird_calls.py (#2345)
    for f_i, f in enumerate(spec["flocks"]):
        stays = f["stays"]
        flock = spawner.spawn_actor_from_class(flock_class, u.Vector(*f["homeCm"]), u.Rotator())
        label = f"{f['name']} {f['kind']}"
        flock.set_actor_label(f"Bird flock {label}")
        flock.tags = [u.Name("small-birds:flock"), u.Name(f"small-birds:{f['kind']}"), u.Name(f"small-birds-home:{f['name']}")]
        flock.set_editor_properties({
            "Times": [float(s["settled"]) for s in stays], "Untils": [float(s["until"]) for s in stays],
            "Centres": [u.Vector(*s["cm"]) for s in stays], "Reaches": [float(s["reachCm"]) for s in stays],
            "Ups": [float(s["upCm"]) for s in stays], "FlushCms": [flush[(f["kind"], s["kind"])] for s in stays], "LoopLength": float(f["length"]), "Home": u.Vector(*f["homeCm"]),
            "Reach": float(f["reachCm"]), "Fair": f["show"] == "fair", "MinDaylight": DAYLIGHT, "MaxRain": RAIN})
        size = float(f["sizeCm"]) / 100.0
        for i, b in enumerate(f["birds"]):
            points = [u.Vector(*cm) for cm in b["cm"]]
            turns = [u.Rotator(pitch=r[0], yaw=r[1], roll=r[2]) for r in b["rot"]]
            body_actor = spawner.spawn_actor_from_class(u.StaticMeshActor, points[0], turns[0])
            body_actor.set_actor_label(f"Small bird {label} {i}")
            body_actor.tags = [u.Name("small-birds:bird"), u.Name(f"small-birds:{f['kind']}"), u.Name(f"small-bird:{f_i}:{i}")]
            body_actor.set_actor_scale3d(u.Vector(size, size, size))
            body_actor.set_actor_hidden_in_game(True)
            body = body_actor.static_mesh_component
            body.set_mobility(u.ComponentMobility.MOVABLE)
            body.set_static_mesh(meshes[by_kind[f["kind"]]])
            body.set_collision_profile_name("NoCollision")
            body.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            body.set_editor_property("cast_shadow", True)
            phase = (f_i * 7.31 + i * 2.17) % (2 * math.pi)  # birds.js: a seeded phase per bird (smallSeeds.b)
            body.set_custom_primitive_data_float(2, phase)
            body.set_custom_primitive_data_float(3, float(f["flapHz"]))
            day = spawner.spawn_actor_from_class(bird_class, points[0], u.Rotator())
            day.set_actor_label(f"Small bird loop {label} {i}")
            day.tags = [u.Name("small-birds:loop"), u.Name(f"small-bird-loop:{f_i}:{i}")]
            day.set_editor_properties({
                "Flock": flock, "Bird": body_actor, "Body": body, "Times": [float(t) for t in b["times"]], "Positions": points,
                "Rotations": turns, "Flaps": [float(v) for v in b["flap"]], "Folds": [float(v) for v in b["fold"]],
                "Phase": phase, "FlapHz": float(f["flapHz"]), "BlendStart": -100.0})
            if f["kind"] in bird_calls.CORVID_KINDS:
                corvids.append((day, f["kind"]))
            birds += 1
            keys += len(b["times"])
    u.log(f"LUNDEN_SMALL_BIRDS_OK {len(spec['flocks'])} flocks, {birds} birds, {keys} loop keys")
    if "gulls" not in spec or "gull" not in by_kind:
        raise RuntimeError("measurements.json site.smallBirds predates the gulls (#2945): export again")
    gull_class, gull_days = gulls.build(spec["gulls"], folder, spawner, meshes[by_kind["gull"]], controller, sky_class)
    if gull_class:  # #2345: the gulls' and corvids' calls and the alarm
        params = json.loads((Path(__file__).resolve().parents[1] / "audio-params.json").read_text(encoding="utf-8"))
        bird_calls.build(params, folder, spawner, gull_class, gull_days, bird_class, corvids)
