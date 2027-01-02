"""#2992: the web's shared spray paint (src/graffiti.js, src/graffitisync.js) in the game, mounted on the always-loaded
generated Interaction level beside the room notice.

  Generated/Graffiti/BP_LundenGraffiti  one InstancedStaticMeshComponent `Spots` (one draw call, as the web's single
                                        InstancedMesh): a soft round spot per spray spot, tinted per instance
  Generated/Graffiti/M_LundenGraffiti   translucent, lit; the web's spotTexture (dense core, fading rim, a fringe of fine
                                        droplets) drawn from the UVs, the can's colour from PerInstanceCustomData 0..2
  Generated/Graffiti/ST_LundenGraffiti  the string table the launcher's graffiti.csv is read into

The launcher (unreal/Launcher/SharedGraffiti.cs) keeps the shared store and talks to the room; the game only draws what it
writes to `graffiti.csv` in the players bridge directory: `gf count`, then one `x y z nx ny nz can cm` row per spot (Unreal cm
and axes). ReadGraffiti (every READ s) rebuilds the instances when that text changes. AddSpot(Location, Normal, Can, Size) is
the painter's entry (the spray cans, #3078): the spot shows at once, 4 mm off the surface as Graffiti.add puts it, and goes to
the launcher as `shared gf x y z nx ny nz can cm`. The cans' colours come from src/config.js SPRAY.cans (sRGB, linearised).
"""

import hashlib
from pathlib import Path
import re
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import asset_reuse  # #3161
import build_network as net
from build_drawings import ensure_asset, save
from build_network import join, replace
from build_network_peers import local_value, split

FOLDER = "/Game/Lunden/Generated/Graffiti"
CONTROL = FOLDER + "/BP_LundenGraffiti"
MATERIAL = FOLDER + "/M_LundenGraffiti"
TABLE = FOLDER + "/ST_LundenGraffiti"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
ME = pp.class_path(CONTROL) + ":"
NET = pp.class_path(net.COMPONENT)
FLAG = "Lunden.GraffitiHash"
TAG = "graffiti"
READ = 0.25  # s between reads of graffiti.csv (the launcher writes it only on a change)
LIFT = 0.4   # cm off the surface (src/graffiti.js add: 0.004 m along the normal)
S, K, T, A = "KismetStringLibrary:", "KismetSystemLibrary:", "KismetStringTableLibrary:", "KismetArrayLibrary:"
ISM = "InstancedStaticMeshComponent:"
ASSETS, BP, MEL = pp.ASSETS, pp.BP, u.MaterialEditingLibrary
REPO = Path(__file__).resolve().parents[3]
REALS = pp.array(pp.REAL)

# src/graffiti.js spotTexture on a 64 px canvas: a radial gradient of radius 0.42 (alpha 0.95 at the centre, 0.8 at 0.55 of
# the radius, 0 at its edge) and 70 droplets between 0.3 and 0.48 of the canvas from its centre. Here `d` is the distance
# from the centre in gradient radii; the droplets are a sparse hashed dot field in the same ring.
SPOT = """
float2 p = UV - 0.5;
float d = length(p) / 0.42;
float a = d < 0.55 ? lerp(0.95, 0.8, d / 0.55) : lerp(0.8, 0.0, saturate((d - 0.55) / 0.45));
float2 cell = floor(UV * 40.0);
float h = frac(sin(dot(cell, float2(12.9898, 78.233))) * 43758.5453);
float2 inside = frac(UV * 40.0) - 0.5;
float dot_ = step(length(inside), 0.32) * step(0.9, h);
float ring = (d > 0.7 && d < 1.15) ? dot_ * 0.75 : 0.0;
return max(a, ring);
"""


def cans():
    """SPRAY.cans' paint colours from src/config.js, linearised (the web's colours are sRGB)."""
    text = (REPO / "src/config.js").read_text(encoding="utf-8")
    block = re.search(r"export const SPRAY = \{\s*cans: \[(.*?)\],", text, re.S)
    if not block:
        raise RuntimeError("src/config.js has no SPRAY.cans")
    colours = [int(c, 16) for c in re.findall(r"color: 0x([0-9a-fA-F]{6})", block.group(1))]
    if len(colours) != 6:
        raise RuntimeError(f"SPRAY.cans should have six colours, found {len(colours)} (SharedGraffiti.Cans)")

    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return [[lin((v >> s) & 255) for v in colours] for s in (16, 8, 0)]


def expr(m, kind, x, y, **props):
    node = MEL.create_material_expression(m, kind, x, y)
    for key, value in props.items():
        node.set_editor_property(key, value)
    return node


def material():
    m = asset_reuse.fresh_material(MATERIAL)  # (#3161: emptied in place, not deleted: the spots' component uses it)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    # #3096: the translucency volume (TLM_SURFACE) lights a surface at about 0.3 of an opaque one (#2440): layered paint went nearly black
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    spot = expr(m, u.MaterialExpressionCustom, -400, 300, code=SPOT, description="Lunden spray spot (graffiti.js spotTexture)",
                output_type=u.CustomMaterialOutputType.CMOT_FLOAT1)
    pin = u.CustomInput()
    pin.set_editor_property("input_name", "UV")
    spot.set_editor_property("inputs", [pin])
    uv = expr(m, u.MaterialExpressionTextureCoordinate, -700, 300, coordinate_index=0)
    if not MEL.connect_material_expressions(uv, "", spot, "UV"):
        raise RuntimeError("Cannot wire the spot's UVs")
    colour = expr(m, u.MaterialExpressionAppendVector, -400, 0)
    rg = expr(m, u.MaterialExpressionAppendVector, -600, 0)
    data = [expr(m, u.MaterialExpressionPerInstanceCustomData, -900, i * 120, data_index=i, const_default_value=1.0) for i in range(3)]
    for source, target, pin in ((data[0], rg, "A"), (data[1], rg, "B"), (rg, colour, "A"), (data[2], colour, "B")):
        if not MEL.connect_material_expressions(source, "", target, pin):
            raise RuntimeError("Cannot wire the can's colour")
    rough = expr(m, u.MaterialExpressionConstant, -400, 150, r=0.85)
    for source, prop in ((colour, u.MaterialProperty.MP_BASE_COLOR), (spot, u.MaterialProperty.MP_OPACITY),
                         (rough, u.MaterialProperty.MP_ROUGHNESS)):
        if not MEL.connect_material_property(source, "", prop):
            raise RuntimeError(f"Cannot wire {prop}")
    MEL.recompile_material(m)
    save(m)
    return m


def spots_component(bp, mat):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = by_name.get("Spots")
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=by_name.get("DefaultSceneRoot", handles[0]), new_class=u.InstancedStaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text("Spots")):
            raise RuntimeError(f"Could not add Spots: {reason}")
    spots = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
    spots.set_editor_property("static_mesh", ASSETS.load_asset("/Engine/BasicShapes/Plane"))
    spots.set_editor_property("num_custom_data_floats", 3)
    spots.set_editor_property("cast_shadow", False)
    spots.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    spots.set_material(0, mat)


def number(g, value):  # a promotable operator can drop a literal on its pin (build_drawings.py)
    return g.pure(S + "Conv_StringToDouble", InString=repr(float(value)))


def add_local(bp):
    """AddLocal(Location, Normal, Can, Size): one instance facing along Normal, Size cm across, tinted by the can."""
    g, p = pp.function(bp, "AddLocal", [("Location", pp.VEC), ("Normal", pp.VEC), ("Can", pp.INT), ("Size", pp.REAL)])
    ok = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=p["Can"], B=0),
              B=g.op("Less_IntInt", A=p["Can"], B=g.pure(A + "Array_Length", TargetArray=g.get("CanR"))))
    g.branch(ok)
    scale = g.op("Divide_DoubleDouble", A=p["Size"], B=number(g, 100))
    turn = g.op("MakeRotFromZ", Z=p["Normal"])
    where = g.op("MakeTransform", Location=p["Location"], Rotation=turn, Scale=g.op("MakeVector", X=scale, Y=scale, Z=1.0))
    added = g.node_of(ISM + "AddInstance", g.get("Spots"), InstanceTransform=where, bWorldSpace=True)
    index = pp.out(added, "ReturnValue")
    for i, name in enumerate(("CanR", "CanG", "CanB")):
        g.run(ISM + "SetCustomDataValue", g.get("Spots"), InstanceIndex=index, CustomDataIndex=i,
              CustomDataValue=g.item(g.get(name), p["Can"]), bMarkRenderStateDirty=i == 2)


def read_graffiti(bp):
    g, _ = pp.function(bp, "ReadGraffiti")
    path = g.get("GraffitiFile")
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    table = g.get("TableId")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=path))
    packet = local_value(g, "Packet", pp.STRING, g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastPacket")))
    g.set("LastPacket", packet)
    g.run(ISM + "ClearInstances", g.get("Spots"))
    rows = local_value(g, "Rows", pp.array(pp.STRING), split(g, packet, "\n"))
    row, _, done = g.loop(rows)
    f = local_value(g, "Fields", pp.array(pp.STRING), split(g, row, "\t"))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=8))
    num = lambda k: g.pure(S + "Conv_StringToDouble", InString=g.item(f, k))  # noqa: E731
    g.run(ME + "AddLocal", Location=g.op("MakeVector", X=num(0), Y=num(1), Z=num(2)),
          Normal=g.op("MakeVector", X=num(3), Y=num(4), Z=num(5)),
          Can=g.pure(S + "Conv_StringToInt", InString=g.item(f, 6)), Size=num(7))
    d = g.fork(done, g.y + 400)
    d.set("Count", d.pure(ISM + "GetInstanceCount", d.get("Spots")))


def add_spot(bp):
    """AddSpot(Location, Normal, Can, Size) -> Sent: the painter's spot, drawn now and offered to the launcher."""
    g, p = pp.function(bp, "AddSpot", [("Location", pp.VEC), ("Normal", pp.VEC), ("Can", pp.INT), ("Size", pp.REAL)],
                       [("Sent", pp.BOOL)])
    normal = local_value(g, "Unit", pp.VEC, g.op("Normal", A=p["Normal"], Tolerance=0.0001))
    at = local_value(g, "At", pp.VEC, g.op("Add_VectorVector", A=p["Location"], B=g.op("Multiply_VectorFloat", A=normal, B=number(g, LIFT))))
    g.run(ME + "AddLocal", Location=at, Normal=normal, Can=p["Can"], Size=p["Size"])
    g.set("Count", g.pure(ISM + "GetInstanceCount", g.get("Spots")))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    none = g.branch(g.pure(K + "IsValid", Object=pawn))
    g.fork(none, g.y + 300).ret(Sent=False)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    t = pp.cast_component(g, found, net.COMPONENT)
    n = lambda v: g.pure(S + "Conv_DoubleToString", InDouble=v)  # noqa: E731
    part = lambda vec, axis: g.pure("KismetMathLibrary:BreakVector", result=axis, InVec=vec)  # noqa: E731
    packet = join(g, ["shared", "gf", n(part(at, "X")), n(part(at, "Y")), n(part(at, "Z")), n(part(normal, "X")),
                      n(part(normal, "Y")), n(part(normal, "Z")), g.pure(S + "Conv_IntToString", InInt=p["Can"]),
                      g.pure(S + "Conv_IntToString", InInt=g.op("Round", A=p["Size"]))], "\t")
    g.ret(Sent=g.pure(NET + ":WritePacket", t, result="Written", Packet=packet))


def control(fingerprint):
    template = u.BlueprintFactory()
    template.set_editor_property("parent_class", u.Actor.static_class())
    bp = ensure_asset(CONTROL, u.Blueprint, template)
    if ASSETS.get_metadata_tag(bp, FLAG) == fingerprint and ASSETS.does_asset_exist(TABLE) and ASSETS.does_asset_exist(MATERIAL):
        return bp.generated_class()
    pp.events(bp)
    names = {str(name) for name in BP.list_graph_names(bp)}
    for name in ("ReadGraffiti", "AddLocal", "AddSpot"):
        if name in names:
            BP.remove_function_graph(bp, name)
    spots_component(bp, material())
    pp.variables(bp, {"TableAsset": BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
                      "GraffitiFile": pp.STRING, "LastPacket": pp.STRING, "Count": pp.INT,
                      "CanR": REALS, "CanG": REALS, "CanB": REALS})
    pp.compiled(bp)
    add_local(bp)
    read_graffiti(bp)
    add_spot(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    parse = g.node_of(K + "ParseParamValue", InString=g.pure(K + "GetCommandLine"), InParam="-LundenPlayersBridge=")
    g.branch(pp.out(parse, "ReturnValue"))
    path = replace(g, pp.out(parse, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    g.branch(g.pure("BlueprintPathsLibrary:DirectoryExists", InPath=path))
    g.set("GraffitiFile", join(g, [path, "/graffiti.csv"]))
    g.run(K + "K2_SetTimer", FunctionName="ReadGraffiti", Time=READ, bLooping=True, bMaxOncePerFrame=True)
    pp.compiled(bp)
    table = ensure_asset(TABLE, u.StringTable, u.StringTableFactory())
    save(table)
    r, gr, b = cans()
    u.get_default_object(bp.generated_class()).set_editor_properties(
        {"TableAsset": table, "TableId": u.StringTableLibrary.get_table_id(table), "CanR": r, "CanG": gr, "CanB": b})
    ASSETS.set_metadata_tag(bp, FLAG, fingerprint)
    save(bp)
    return bp.generated_class()


def install(check):
    source = Path(__file__).read_bytes().replace(b"\r\n", b"\n") + (REPO / "src/config.js").read_bytes().replace(b"\r\n", b"\n")
    fingerprint = hashlib.sha256(source).hexdigest()
    if check:
        blueprint = ASSETS.load_asset(CONTROL)
        if not blueprint or ASSETS.get_metadata_tag(blueprint, FLAG) != fingerprint:
            raise RuntimeError(f"The graffiti needs an up-to-date {CONTROL}")
        cls = u.load_class(None, pp.class_path(CONTROL))
    else:
        cls = control(fingerprint)
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not cls or not world:
        raise RuntimeError("The graffiti needs the normal courtyard interaction level")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    mounted = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    if not (len(mounted) == 1 and mounted[0].get_class() == cls):
        if check:
            raise RuntimeError("The interaction level must contain one graffiti actor")
        for actor in mounted:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not remove the previous graffiti actor")
        actor = actors.spawn_actor_from_class(cls, u.Vector(), u.Rotator())
        if not actor:
            raise RuntimeError("Could not mount the graffiti")
        actor.set_actor_label("Shared spray paint")
        actor.tags = [u.Name(TAG)]
        if not levels.save_map(world, LEVEL):
            raise RuntimeError("Could not save the level containing the graffiti")
    if check:
        registry = u.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([FOLDER, LEVEL.rsplit("/", 1)[0]], True)
        hard = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
        for package, required in ((LEVEL, {CONTROL}), (CONTROL, {MATERIAL, TABLE})):
            dependencies = {str(item) for item in registry.get_dependencies(package, hard) or []}
            if not required <= dependencies:
                raise RuntimeError(f"The graffiti cook needs {package} to reference {sorted(required - dependencies)}")
    u.log(f"LUNDEN_GRAFFITI_OK check={check}")


if __name__ == "__main__":
    install("--check" in sys.argv[1:])
