"""Build the stock-Blueprint viewer for shared drawings (#2340)."""
import json
from pathlib import Path
import struct
import sys
import tempfile
import zlib

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp
import drawing_hand
import drawing_panel
import paper_ball
import poster_panel
import say_hud


# #3336: build_network(_peers) is imported when a graph is built, not when this module loads: build_stats imports this
# module, and build_network -> network_events -> build_network_peers -> peer_swim -> river_frame -> build_stats -> here
# would otherwise close a cycle that fails with ImportError for whichever of them a builder imports first.
# tools/unreal-engine/tests/test_builder_imports.py imports every builder to catch such cycles.


def join(*args, **kwargs):
    import build_network
    return build_network.join(*args, **kwargs)


def replace(*args, **kwargs):
    import build_network
    return build_network.replace(*args, **kwargs)


def local_value(*args, **kwargs):
    import build_network_peers
    return build_network_peers.local_value(*args, **kwargs)


def split(*args, **kwargs):
    import build_network_peers
    return build_network_peers.split(*args, **kwargs)


ROOT = "/Game/Lunden/Drawings"
VIEWER = ROOT + "/BPC_LundenDrawings"
DRAWING = ROOT + "/BP_LundenDrawing"
MATERIAL = ROOT + "/M_LundenDrawing"
GHOST_MATERIAL = ROOT + "/M_LundenDrawingGhost"
GHOST_OPACITY = 0.55  # posters.js ghostMat
DAB = ROOT + "/T_LundenCrayonDab"
ASSETS = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
S = "KismetStringLibrary:"
T = "KismetStringTableLibrary:"
K = "KismetSystemLibrary:"
A = "KismetArrayLibrary:"
M = "BlueprintMapLibrary:"
VIEW = pp.class_path(VIEWER) + ":"
IMAGE = pp.class_path(DRAWING) + ":"
STRINGS = pp.array(pp.STRING)
FUNCTIONS = ("Configure", "Request", "TickBridge", "ApplySnapshot", "ApplyRow", "FindOrSpawn", "RemoveMissing",
             "DoorActor") + drawing_hand.FUNCTIONS
REPO = Path(__file__).resolve().parents[3]
FIELDS = 15  # DrawingSnapshot.cs DrawingPose.ToWire: id, image, pos, right, normal, updated, revision, surface, time


def door_tags(measurements):
    """#2638: the fridge's and the freezer's door pivots (interaction.carry.stores fronts, #2814) by poster surface."""
    stores = {s["id"]: s["front"] for s in measurements["interaction"]["carry"].get("stores", [])}
    missing = {"fridge", "freezer"} - stores.keys()
    if missing:
        raise RuntimeError(f"measurements.json has no {sorted(missing)} store: re-export with #2814 or later")
    return {surface: stores[surface] for surface in ("fridge", "freezer")}


def ensure_asset(path, asset_type, factory):
    existing = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if existing:
        return existing
    folder, name = path.rsplit("/", 1)
    asset = TOOLS.create_asset(name, folder, asset_type, factory)
    if not asset:
        raise RuntimeError(f"Could not create {path}")
    return asset


def save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_name()}")


# #2638: src/posters.js paintPoster. A taped drawing is ONE plane showing the paper with a strip of tape over each
# corner on a slightly bigger, transparent canvas (TW x TH px): PPM = 600 / DRAWING.w px per metre, a MARGIN of 26 px.
# The four strips come from the web's seeded generator (Park-Miller, seed = the record's `time`), so a drawing has the
# same tape on the web and here. Canvas colours are sRGB and the canvas blends in sRGB, so the shader does too.
PAPER_PX = (600, 424)  # PW = round(DRAWING.w * PPM), PH = round(DRAWING.h * PPM)
MARGIN_PX = 26
TAPED_CM = tuple((PAPER_PX[i] + 2 * MARGIN_PX) / 600 * 42.0 for i in (0, 1))  # TW / PPM, TH / PPM (cm)
SHEET_CM = (42.0, 29.7)  # DRAWING.w, DRAWING.h
PAPER_UV = """
float2 px = Taped > 0.5 ? UV * float2(TW, TH) : M + UV * float2(PW, PH);
return saturate((px - M) / float2(PW, PH));
"""
POSTER = """
float2 px = Taped > 0.5 ? UV * float2(TW, TH) : M + UV * float2(PW, PH);
float3 col = 0;
float a = 0;
if (px.x >= M && px.x <= M + PW && px.y >= M && px.y <= M + PH) {
  float3 picture = pow(saturate(Image.rgb), 1.0 / 2.2);
  col = lerp(float3(251.0, 250.0, 245.0) / 255.0, picture, Image.a);
  float edge = min(min(px.x - M, M + PW - px.x), min(px.y - M, M + PH - px.y));
  if (edge < 1.0) col *= 0.92;  // strokeRect rgba(0,0,0,0.08), 2 px on the edge
  a = 1;
}
if (Taped > 0.5) {
  int s = (int)SeedHi * 65536 + (int)SeedLo;
  float2 corners[4] = { float2(M, M), float2(M + PW, M), float2(M + PW, M + PH), float2(M, M + PH) };
  float turns[4] = { -1, 1, -1, 1 };
  for (int c = 0; c < 4; c++) {
    float r[15];
    for (int k = 0; k < 15; k++) {
      int hi = s / 127773, lo = s - hi * 127773;
      s = 16807 * lo - 2836 * hi;
      if (s <= 0) s += 2147483647;
      r[k] = s / 2147483647.0;
    }
    float2 t = corners[c] + (float2(r[0], r[1]) - 0.5) * 6.0;
    float ang = turns[c] * (0.78539816 + (r[2] - 0.5) * 0.35);
    float w = 62.0 + r[3] * 16.0, h = 20.0 + r[4] * 4.0;
    float2 d = px - t;
    float cs = cos(ang), sn = sin(ang);
    float2 l = float2(cs * d.x + sn * d.y, -sn * d.x + cs * d.y);
    if (abs(l.y) <= h / 2) {
      float f = clamp((l.y + h / 2) / h * 4.0, 0.0, 4.0);
      int k0 = min((int)floor(f), 3);
      float u = f - k0;
      // torn short ends: the right end's points k = 0..4 (r[5..9]), the left end's k = 4..0 (r[10..14])
      float right = w / 2 + (lerp(r[5 + k0], r[6 + k0], u) - 0.5) * 3.0;
      float left = -w / 2 + (lerp(r[14 - k0], r[13 - k0], u) - 0.5) * 3.0;
      if (l.x >= left && l.x <= right) {
        float3 tape = float3(250.0, 246.0, 226.0) / 255.0;
        col = a > 0 ? lerp(col, tape, 0.62) : tape;
        a = a + 0.62 * (1 - a);
        if (abs(l.y - (-h / 2 + 1.0)) < 0.75 && abs(l.x) <= w / 2) {  // the light upper edge
          col = lerp(col, float3(1, 1, 1), 0.35);
          a = a + 0.35 * (1 - a);
        }
      }
    }
  }
}
// the strips' overhang is translucent (alpha 0.62): dithered over the masked material's 0.5 clip, moving with TSR
float2 sp = Parameters.SvPosition.xy + View.StateFrameIndexMod8 * 5.588238;
float noise = frac(52.9829189 * frac(dot(sp, float2(0.06711056, 0.00583715))));
return float4(pow(col, 2.2), a >= 0.999 ? 1.0 : (a > noise ? 1.0 : 0.0));
"""


def custom(asset, x, y, code, output, names):
    node = u.MaterialEditingLibrary.create_material_expression(asset, u.MaterialExpressionCustom, x, y)
    constants = f"const float TW = {PAPER_PX[0] + 2 * MARGIN_PX}.0, TH = {PAPER_PX[1] + 2 * MARGIN_PX}.0, " \
                f"PW = {PAPER_PX[0]}.0, PH = {PAPER_PX[1]}.0, M = {MARGIN_PX}.0;\n"
    node.set_editor_property("code", constants + code)
    node.set_editor_property("output_type", output)
    pins = []
    for name in names:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    return node


def dab_texture():
    """#2854: one crayon dab, the web's filled canvas arc: a white disc, its edge antialiased over a pixel (64 px)."""
    size = 64

    def alpha(x, y):
        r = ((x + .5 - size / 2) ** 2 + (y + .5 - size / 2) ** 2) ** .5
        return round(255 * max(0.0, min(1.0, size / 2 - r)))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    rows = b"".join(b"\x00" + b"".join(bytes((255, 255, 255, alpha(x, y))) for x in range(size)) for y in range(size))
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    folder = Path(tempfile.mkdtemp(prefix="lunden-dab-"))
    source = folder / (DAB.rsplit("/", 1)[1] + ".png")
    source.write_bytes(data)
    task = u.AssetImportTask()
    for name, value in {"filename": str(source), "destination_path": ROOT, "automated": True, "replace_existing": True,
                        "save": False}.items():
        task.set_editor_property(name, value)
    TOOLS.import_asset_tasks([task])
    texture = ASSETS.load_asset(DAB)
    if not texture:
        raise RuntimeError("Could not import " + DAB)
    texture.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    texture.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property("srgb", True)
    save(texture)
    source.unlink()
    folder.rmdir()
    return texture


def material(ghost=False):
    """The poster canvas. `ghost` (#2340, posters.js ghostMat): the same picture unlit at 55 % for the preview."""
    asset = ensure_asset(GHOST_MATERIAL if ghost else MATERIAL, u.Material, u.MaterialFactoryNew())
    edit = u.MaterialEditingLibrary
    edit.delete_all_material_expressions(asset)
    asset.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT if ghost else u.BlendMode.BLEND_MASKED)
    asset.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT if ghost else u.MaterialShadingModel.MSM_DEFAULT_LIT)
    asset.set_editor_property("opacity_mask_clip_value", 0.5)
    uv = edit.create_material_expression(asset, u.MaterialExpressionTextureCoordinate, -1100, 0)
    taped = edit.create_material_expression(asset, u.MaterialExpressionScalarParameter, -1100, 120)
    taped.set_editor_property("parameter_name", u.Name("Taped"))
    taped.set_editor_property("default_value", 0.0)
    seeds = []
    for k, name in enumerate(("SeedHi", "SeedLo")):
        seed = edit.create_material_expression(asset, u.MaterialExpressionScalarParameter, -1100, 240 + 120 * k)
        seed.set_editor_property("parameter_name", u.Name(name))
        seed.set_editor_property("default_value", 1.0 if k else 0.0)
        seeds.append(seed)
    paper_uv = custom(asset, -800, 0, PAPER_UV, u.CustomMaterialOutputType.CMOT_FLOAT2, ("UV", "Taped"))
    image = edit.create_material_expression(asset, u.MaterialExpressionTextureSampleParameter2D, -550, 0)
    image.set_editor_property("parameter_name", u.Name("DrawingImage"))
    image.set_editor_property("texture", ASSETS.load_asset("/Engine/EngineResources/DefaultTexture"))
    code = POSTER
    if ghost:  # true alpha: a translucent material needs no dither
        code = POSTER[:POSTER.index("// the strips' overhang")] + "return float4(pow(col, 2.2), a);\n"
    poster = custom(asset, -300, 0, code, u.CustomMaterialOutputType.CMOT_FLOAT4, ("UV", "Image", "Taped", "SeedHi", "SeedLo"))
    rgb = edit.create_material_expression(asset, u.MaterialExpressionComponentMask, -100, 0)
    alpha = edit.create_material_expression(asset, u.MaterialExpressionComponentMask, -100, 120)
    for mask, channels in ((rgb, "rgb"), (alpha, "a")):
        for c in "rgba":
            mask.set_editor_property(c, c in channels)
    roughness = edit.create_material_expression(asset, u.MaterialExpressionConstant, -100, 260)
    roughness.set_editor_property("r", 0.92)
    links = [edit.connect_material_expressions(uv, "", paper_uv, "UV"), edit.connect_material_expressions(taped, "", paper_uv, "Taped"),
             edit.connect_material_expressions(paper_uv, "", image, "UVs"), edit.connect_material_expressions(uv, "", poster, "UV"),
             edit.connect_material_expressions(image, "RGBA", poster, "Image"), edit.connect_material_expressions(taped, "", poster, "Taped"),
             edit.connect_material_expressions(seeds[0], "", poster, "SeedHi"), edit.connect_material_expressions(seeds[1], "", poster, "SeedLo"),
             edit.connect_material_expressions(poster, "", rgb, ""), edit.connect_material_expressions(poster, "", alpha, "")]
    if ghost:
        faded = edit.create_material_expression(asset, u.MaterialExpressionMultiply, 80, 120)
        faded.set_editor_property("const_b", GHOST_OPACITY)
        links += [edit.connect_material_expressions(alpha, "", faded, "A"),
                  edit.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR),
                  edit.connect_material_property(faded, "", u.MaterialProperty.MP_OPACITY)]
    else:
        links += [edit.connect_material_property(rgb, "", u.MaterialProperty.MP_BASE_COLOR),
                  edit.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY_MASK),
                  edit.connect_material_property(roughness, "", u.MaterialProperty.MP_ROUGHNESS)]
    if not all(links):
        raise RuntimeError(f"Could not connect drawing material: {links}")
    edit.recompile_material(asset)
    save(asset)
    return asset


def figure(drawing_material):
    if ASSETS.does_asset_exist(DRAWING):
        bp = pp.fresh_component(DRAWING, ("SetDrawing", "ShowTexture", "SetTaped", "ShowGhost", "Picture"))
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        bp = ensure_asset(DRAWING, u.Blueprint, factory)
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = by_name.get("Paper")
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=by_name.get("DefaultSceneRoot", handles[0]), new_class=u.StaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text("Paper")):
            raise RuntimeError(f"Could not add Paper: {reason}")
    paper = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
    paper.set_editor_property("static_mesh", ASSETS.load_asset("/Engine/BasicShapes/Plane"))
    paper.set_editor_property("relative_scale3d", u.Vector(.42, .297, 1))
    paper.set_editor_property("cast_shadow", False)
    paper.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    paper.set_material(0, drawing_material)
    pp.compiled(bp)
    pp.variables(bp, {"SourceImage": pp.STRING, "TapeSeed": pp.REAL})

    def number(g, value):  # a promotable operator drops a literal on its pin (docs: Blueprint pitfalls)
        return g.pure(S + "Conv_StringToDouble", InString=repr(float(value)))

    # #2638: SetTaped(Taped, Seed): taped up, the plane is the web's poster canvas (paper, margin and four strips of
    # tape seeded by the record's time); in the hand or on the desk only the sheet.
    g, p = pp.function(bp, "SetTaped", [("Taped", pp.BOOL), ("Seed", pp.REAL)])
    # #2854: the taped seed is kept, so a drawing taken down and put back at a busy desk goes up again unchanged
    g.set("TapeSeed", g.op("SelectFloat", A=p["Seed"], B=g.get("TapeSeed"), bPickA=p["Taped"]))
    paper = g.get("Paper")
    size = [g.op("SelectFloat", A=number(g, TAPED_CM[i] / 100), B=number(g, SHEET_CM[i] / 100), bPickA=p["Taped"]) for i in (0, 1)]
    g.run("SceneComponent:SetRelativeScale3D", target=paper, NewScale3D=g.op("MakeVector", X=size[0], Y=size[1], Z=1.0))
    dynamic = pp.out(g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=g.get("Paper"), ElementIndex=0),
                     "ReturnValue")
    g.branch(g.pure(K + "IsValid", Object=dynamic))
    # src/posters.js paintPoster: s = (|seed| % 2147483646) + 1, split so that a float parameter keeps it exactly
    rest = pp.out(g.node_of("KismetMathLibrary:FMod", Dividend=g.op("Abs", A=p["Seed"]), Divisor=number(g, 2147483646)), "Remainder")
    seed = g.op("Add_DoubleDouble", A=rest, B=number(g, 1))
    high = g.op("FFloor", A=g.op("Divide_DoubleDouble", A=seed, B=number(g, 65536)))
    low = g.op("Subtract_DoubleDouble", A=seed, B=g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=high), B=number(g, 65536)))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=dynamic, ParameterName="SeedHi", Value=g.op("Conv_IntToDouble", InInt=high))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=dynamic, ParameterName="SeedLo", Value=low)
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=dynamic, ParameterName="Taped",
          Value=g.op("SelectFloat", A=number(g, 1), B=number(g, 0), bPickA=p["Taped"]))
    pp.compiled(bp)
    me = pp.class_path(DRAWING) + ":"

    g, p = pp.function(bp, "SetDrawing", [("ImagePath", pp.STRING), ("Location", pp.VEC),
                                            ("Right", pp.VEC), ("Normal", pp.VEC), ("Seed", pp.REAL)])
    g.run("Actor:K2_SetActorLocationAndRotation", NewLocation=p["Location"],
          NewRotation=g.op("MakeRotFromXZ", X=p["Right"], Z=p["Normal"]), bSweep=False, bTeleport=True)
    g.run(me + "SetTaped", Taped=True, Seed=p["Seed"])
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("SourceImage"), B=p["ImagePath"]))
    image = pp.out(g.run("KismetRenderingLibrary:ImportFileAsTexture2D", Filename=p["ImagePath"]), "ReturnValue")
    invalid = g.branch(g.pure(K + "IsValid", Object=image))
    g.fork(invalid, 560).run("Actor:SetActorHiddenInGame", bNewHidden=True)
    dynamic = pp.out(g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=g.get("Paper"), ElementIndex=0),
                     "ReturnValue")
    g.branch(g.pure(K + "IsValid", Object=dynamic))
    g.run("MaterialInstanceDynamic:SetTextureParameterValue", target=dynamic, ParameterName="DrawingImage", Value=image)
    g.run("Actor:SetActorHiddenInGame", bNewHidden=False)
    g.set("SourceImage", p["ImagePath"])
    # #2637: a sheet in the view or on the desk shows a render target, not a file.
    g, p = pp.function(bp, "ShowTexture", [("Texture", pp.BP.get_object_reference_type(u.Texture.static_class()))])
    g.run(me + "SetTaped", Taped=False, Seed=0.0)
    dynamic = pp.out(g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=g.get("Paper"), ElementIndex=0),
                     "ReturnValue")
    g.branch(g.pure(K + "IsValid", Object=dynamic))
    g.run("MaterialInstanceDynamic:SetTextureParameterValue", target=dynamic, ParameterName="DrawingImage", Value=p["Texture"])
    g.run("Actor:SetActorHiddenInGame", bNewHidden=False)
    g.set("SourceImage", "")
    pp.compiled(bp)
    # #2340: the picture this figure shows, and a preview of it: the taped canvas (tape seed 1, as paintPoster(img, 1))
    g, _ = pp.function(bp, "Picture", [], [("Texture", pp.BP.get_object_reference_type(u.Texture.static_class()))])
    dynamic = pp.out(g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=g.get("Paper"), ElementIndex=0),
                     "ReturnValue")
    g.ret(Texture=g.pure("MaterialInstanceDynamic:K2_GetTextureParameterValue", target=dynamic, ParameterName="DrawingImage"))
    g, p = pp.function(bp, "ShowGhost", [("Ghost", pp.BP.get_object_reference_type(u.MaterialInterface.static_class())),
                                          ("Texture", pp.BP.get_object_reference_type(u.Texture.static_class()))])
    g.run("PrimitiveComponent:SetMaterial", target=g.get("Paper"), ElementIndex=0, Material=p["Ghost"])
    g.run(me + "SetTaped", Taped=True, Seed=1.0)
    dynamic = pp.out(g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=g.get("Paper"), ElementIndex=0),
                     "ReturnValue")
    g.branch(g.pure(K + "IsValid", Object=dynamic))
    g.run("MaterialInstanceDynamic:SetTextureParameterValue", target=dynamic, ParameterName="DrawingImage", Value=p["Texture"])
    g.run("Actor:SetActorHiddenInGame", bNewHidden=False)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def install_exchange(bp):
    g, p = pp.function(bp, "Configure", [("CommandLine", pp.STRING)])
    parsed = g.node_of(K + "ParseParamValue", InString=p["CommandLine"], InParam="-LundenDrawingsBridge=")
    g.branch(pp.out(parsed, "ReturnValue"))
    path = replace(g, pp.out(parsed, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    g.set("BridgePath", path)
    g.set("Sequence", g.op("RandomIntegerInRange", Min=1, Max=1000000000))

    g, _ = pp.function(bp, "Request")
    number = g.pure(S + "Conv_IntToString", InInt=g.get("Sequence"))
    request = local_value(g, "RequestPath", pp.STRING, join(g, [g.get("BridgePath"), "/drawing-request-", number, ".csv"]))
    response = local_value(g, "ResponsePath", pp.STRING, join(g, [g.get("BridgePath"), "/drawing-response-", number, ".csv"]))
    g.set("Sequence", g.op("Add_IntInt", A=g.get("Sequence"), B=1))
    exists = g.op("BooleanOR", A=g.pure("BlueprintPathsLibrary:FileExists", InPath=request),
                  B=g.pure("BlueprintPathsLibrary:FileExists", InPath=response))
    g.branch(g.op("Not_PreBool", A=exists))
    table = g.get("RequestTableId")
    csv = 'Key,SourceString\n"Packet","snapshot"\n'
    g.branch(g.pure(T + "ImportTableFromCSVString", TableId=table, CSVString=csv))
    g.branch(g.pure(T + "ExportTableToCSVFile", TableId=table, Filename=request))
    g.set("PendingResponse", response)
    g.set("WaitTicks", 44)

    g, _ = pp.function(bp, "TickBridge")
    pending = g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("PendingResponse"))))
    later = g.fork(pending, 870)
    delay = later.branch(later.op("Greater_IntInt", A=later.get("DelayTicks"), B=0))
    later.set("DelayTicks", later.op("Subtract_IntInt", A=later.get("DelayTicks"), B=1))
    later.fork(delay, 1060).run(VIEW + "Request")

    g.set("WaitTicks", g.op("Subtract_IntInt", A=g.get("WaitTicks"), B=1))
    exists = g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("PendingResponse")))
    timeout = g.fork(exists, 570)
    timeout.branch(timeout.op("LessEqual_IntInt", A=timeout.get("WaitTicks"), B=0))
    timeout.set("PendingResponse", "")
    timeout.set("DelayTicks", 40)
    table = g.get("ResponseTableId")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=g.get("PendingResponse")))
    g.set("PendingResponse", "")
    packet = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet")
    g.run(VIEW + "ApplySnapshot", Packet=packet)


def install_doors(bp, tags):
    """DoorActor(Surface) -> Door: the fridge's or the freezer's door pivot (BP_LundenSwingDoor), else none."""
    g, p = pp.function(bp, "DoorActor", [("Surface", pp.STRING)], [("Door", pp.BP.get_object_reference_type(u.Actor.static_class()))])
    for k, (surface, front) in enumerate(tags.items()):
        other = g.branch(g.pure(S + "EqualEqual_StrStr", A=p["Surface"], B=surface))
        found = local_value(g, "Found" + surface.title(), pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())),
                            g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag="interact:" + front))
        none = g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=found), B=0))
        g.ret(Door=g.item(found, 0))
        g.fork(none, 300 + 600 * k).ret()
        g = g.fork(other, 600 + 600 * k)
    g.ret()


def install_viewer(bp, drawing_class):
    drawing_type = pp.BP.get_object_reference_type(drawing_class)
    g, p = pp.function(bp, "FindOrSpawn", [("Id", pp.STRING)], [("Figure", drawing_type)])
    found = g.node_of(M + "Map_Find", TargetMap=g.get("Drawings"), Key=p["Id"])
    existing = pp.out(found, "Value")
    present = g.branch(g.pure(K + "IsValid", Object=existing))
    g.ret(Figure=existing)
    new = g.fork(present, 430)
    action = next(str(node) for node in new.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = new.named(action)
    pp.feed(spawn, "Class", pp.class_path(DRAWING))
    pp.feed(spawn, "SpawnTransform", new.op("MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    new.step(spawn)
    figure = pp.out(spawn, "ReturnValue")
    new.branch(new.pure(K + "IsValid", Object=figure))
    new.run("Actor:SetActorHiddenInGame", figure, bNewHidden=True)
    new.run(M + "Map_Add", TargetMap=new.get("Drawings"), Key=p["Id"], Value=figure)
    new.ret(Figure=figure)

    g, p = pp.function(bp, "ApplyRow", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=FIELDS))
    key = g.item(fields, 0)
    image = g.item(fields, 1)
    g.branch(g.pure(S + "StartsWith", SourceString=image, InPrefix="drawing-cache-"))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "Contains", SearchIn=image, Substring="/")))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "Contains", SearchIn=image, Substring="\\")))
    # #2637: the drawing in the player's view, one thrown away here, or an older placement than the one taped up
    # here (local first) is not put back by a snapshot taken before the launcher sent the change.
    held = g.op("BooleanAND", A=g.get("Holding"), B=g.pure(S + "EqualEqual_StrStr", A=key, B=g.get("HeldId")))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanOR", A=held, B=g.pure(A + "Array_Contains", TargetArray=g.get("Removed"), ItemToFind=key))))
    local = g.node_of(M + "Map_Find", TargetMap=g.get("LocalUpdated"), Key=key)
    known = g.branch(pp.out(local, "ReturnValue"))
    older = g.op("Less_DoubleDouble", A=g.pure(S + "Conv_StringToDouble", InString=g.item(fields, 11)), B=pp.out(local, "Value"))
    confirmed = g.branch(older)
    g.run(A + "Array_AddUnique", TargetArray=g.get("Seen"), NewItem=key)
    g = g.fork(confirmed, 700)
    g.run(M + "Map_Remove", TargetMap=g.get("LocalUpdated"), Key=key)
    joined = g.g.add_branch_node()
    pp.feed(joined, "Condition", True)
    pp.link(g.exec, pp.inp(joined, "execute"))
    pp.link(known, pp.inp(joined, "execute"))
    g.exec = pp.out(joined, "then")
    figure = pp.out(g.run(VIEW + "FindOrSpawn", Id=key), "Figure")
    g.branch(g.pure(K + "IsValid", Object=figure))

    def vector(start):
        numbers = [g.pure(S + "Conv_StringToDouble", InString=g.item(fields, i)) for i in range(start, start + 3)]
        return g.op("MakeVector", **dict(zip(("X", "Y", "Z"), numbers, strict=True)))

    path = join(g, [g.get("BridgePath"), "/", image])
    seed = g.pure(S + "Conv_StringToDouble", InString=g.item(fields, 14))
    # #2638: a fridge or freezer poster is in its door's frame and rides on the door's pivot (src/posters.js build)
    surface = g.item(fields, 13)
    walled = g.branch(g.pure(S + "NotEqual_StrStr", A=surface, B="wall"))
    door = local_value(g, "Door", pp.BP.get_object_reference_type(u.Actor.static_class()),
                       g.pure(VIEW + "DoorActor", result="Door", Surface=surface))
    g.branch(g.pure(K + "IsValid", Object=door))  # a door that isn't there: not shown (the web skips it too)
    frame = g.pure("Actor:GetTransform", target=door)
    g.run(IMAGE + "SetDrawing", target=figure, ImagePath=path, Location=g.op("TransformLocation", T=frame, Location=vector(2)),
          Right=g.op("TransformDirection", T=frame, Direction=vector(5)),
          Normal=g.op("TransformDirection", T=frame, Direction=vector(8)), Seed=seed)
    g.run("Actor:K2_AttachToActor", target=figure, ParentActor=door, LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run(A + "Array_AddUnique", TargetArray=g.get("Seen"), NewItem=key)
    w = g.fork(walled, 1000)
    w.run("Actor:K2_DetachFromActor", target=figure, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    w.run(IMAGE + "SetDrawing", target=figure, ImagePath=path, Location=vector(2), Right=vector(5), Normal=vector(8), Seed=seed)
    w.run(A + "Array_AddUnique", TargetArray=g.get("Seen"), NewItem=key)

    g, _ = pp.function(bp, "RemoveMissing")
    keys = g.node_of(M + "Map_Keys", TargetMap=g.get("Drawings"))
    old = local_value(g, "OldIds", STRINGS, pp.out(keys, "Keys"))
    key, _, _ = g.loop(old)
    g.branch(g.op("Not_PreBool", A=g.pure(A + "Array_Contains", TargetArray=g.get("Seen"), ItemToFind=key)))
    g.branch(g.op("Not_PreBool", A=g.pure(M + "Map_Contains", TargetMap=g.get("LocalUpdated"), Key=key)))
    found = g.node_of(M + "Map_Find", TargetMap=g.get("Drawings"), Key=key)
    actor = pp.out(found, "Value")
    g.run("Actor:K2_DestroyActor", actor)
    g.run(M + "Map_Remove", TargetMap=g.get("Drawings"), Key=key)


def install_snapshot(bp):
    """ApplySnapshot(Packet), built after drawing_hand (it calls ApplyPaper, #2854)."""
    g, p = pp.function(bp, "ApplySnapshot", [("Packet", pp.STRING)])
    lines = local_value(g, "Lines", STRINGS, split(g, p["Packet"], "\n"))
    header = g.item(lines, 0)
    full = g.pure(S + "EqualEqual_StrStr", A=header, B="ok")
    more = g.pure(S + "EqualEqual_StrStr", A=header, B="more")
    g.set("DelayTicks", g.op("SelectInt", A=4, B=40, bPickA=more))
    g.branch(g.op("BooleanOR", A=full, B=more))
    g.branch(g.pure(S + "NotEqual_StrStr", A=p["Packet"], B=g.get("LastSnapshot")))
    g.run(A + "Array_Clear", TargetArray=g.get("Seen"))
    row, index, done = g.loop(lines)
    g.branch(g.op("Greater_IntInt", A=index, B=0))
    fields = split(g, row, "\t")
    g.run(VIEW + "ApplyRow", Fields=fields)
    g.run(VIEW + "ApplyPaper", Fields=fields)  # #2854: the snapshot's last row is the shared desk paper
    after = g.fork(done, 850)
    after.run(VIEW + "RemoveMissing")
    after.set("LastSnapshot", p["Packet"])


def main(args=()):
    m = json.loads((Path(args[0]) if args else REPO / "unreal/Lunden/Import/measurements.json").read_text(encoding="utf-8"))
    tags = door_tags(m)
    drawing_class = figure(material())
    ghost_material = material(ghost=True)
    dab = dab_texture()
    panel_class = drawing_panel.build(drawing_hand.CRAYONS)
    poster_class = poster_panel.build()  # #3068: the reading panel
    ball_class, waves = paper_ball.build()  # #3068: a thrown drawing's paper ball
    bp = pp.fresh_component(VIEWER, FUNCTIONS)
    drawing_type = pp.BP.get_object_reference_type(drawing_class)
    table_type = pp.BP.get_object_reference_type(u.Object.static_class())
    pp.variables(bp, {"BridgePath": pp.STRING, "PendingResponse": pp.STRING, "LastSnapshot": pp.STRING,
                      "Sequence": pp.INT, "DelayTicks": pp.INT, "WaitTicks": pp.INT, "Seen": STRINGS,
                      "Drawings": pp.BP.get_map_type(pp.STRING, drawing_type),
                      "RequestTableAsset": table_type, "ResponseTableAsset": table_type,
                      "RequestTableId": pp.NAME, "ResponseTableId": pp.NAME, **drawing_hand.variables(drawing_type, panel_class, poster_class, ball_class)})
    for name in ("WallA", "WallB", "WallGap", "MaxPosted", "CeilingKeys", "LevelFloors"):  # #2855 (tests vary them)
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    install_doors(bp, tags)
    install_viewer(bp, drawing_class)
    from build_stats import count_function  # build_stats reuses this module's asset helpers
    count_function(bp)
    say_hud.build(bp)  # #2340: the full-wall text on the badge line
    drawing_hand.build(bp, VIEW, DRAWING, tags, drawing_panel.WIDGET, poster_panel.WIDGET, paper_ball.BALL)
    install_snapshot(bp)
    install_exchange(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(VIEW + "Configure", CommandLine=g.pure(K + "GetCommandLine"))
    drawing_hand.desk_sheet(g, DRAWING)
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("BridgePath"))))
    g.run(K + "K2_SetTimer", FunctionName="TickBridge", Time=.25, bLooping=True, bMaxOncePerFrame=True)
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 550)
    g.run(A + "Array_Clear", TargetArray=g.get("Seen"))
    g.run(VIEW + "RemoveMissing")
    # #2637: the use key (E, pad X) while playing, not in a menu.
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 1100)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pc))
    # #2854: the desk's drawing mode takes the input while it is on
    playing = g.branch(g.get("Drawing"))
    g.run(VIEW + "DrawTick")
    g = g.fork(playing, 1500)
    # #3068: the reading panel takes the input while it is open
    reading = g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Viewing"))))
    g.run(VIEW + "PosterTick")
    g = g.fork(reading, 1900)
    g.run(VIEW + "Preview")  # #2340: where the sheet in the hand would be taped
    pressed = g.op("BooleanOR", A=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="E"),
                   B=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="Gamepad_FaceButton_Left"))
    g.branch(drawing_hand.both(g, pressed, g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")),
                               g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc))))
    g.run(VIEW + "TryUse")
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    for name in ("Request", "Response"):
        table = ensure_asset(ROOT + "/ST_LundenDrawing" + name, u.StringTable, u.StringTableFactory())
        save(table)
        defaults.set_editor_property(name + "TableAsset", table)
        defaults.set_editor_property(name + "TableId", u.StringTableLibrary.get_table_id(table))
    # #2855: the poster rules the geometry does not carry (export-scene.js interaction.drawings, plan.levels)
    rules = m["interaction"].get("drawings")
    if not rules:
        raise RuntimeError("measurements.json has no interaction.drawings: re-export with #2855 or later")
    ends = [(seg, level) for level, segs in enumerate(rules["walls"]) for seg in segs]
    defaults.set_editor_property("WallA", [u.Vector(s[0], s[1], level) for s, level in ends])
    defaults.set_editor_property("WallB", [u.Vector(s[2], s[3], level) for s, level in ends])
    defaults.set_editor_property("WallGap", float(rules["wallGap"]))
    defaults.set_editor_property("MaxPosted", int(rules["maxPosted"]))
    defaults.set_editor_property("CeilingKeys", list(rules["ceilingKeys"]))
    defaults.set_editor_property("LevelFloors", [float(l["unreal"]["floorZ"]) for l in m["plan"]["levels"]])
    defaults.set_editor_property("Dab", dab)  # #2854
    defaults.set_editor_property("GhostMaterial", ghost_material)
    defaults.set_editor_property("CrayonSounds", [waves[f"Crayon{i}"] for i in range(5)])
    defaults.set_editor_property("PaperSound", waves["Paper"])  # #3068: sfx.paper when the reading panel opens
    defaults.set_editor_property("PaperAttenuation", ASSETS.load_asset(paper_ball.ATTENUATION))
    save(bp)
    u.log("LUNDEN_DRAWINGS_VIEWER_OK")


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if not a.startswith("-")])
