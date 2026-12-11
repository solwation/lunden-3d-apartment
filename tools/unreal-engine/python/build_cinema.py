"""#2677: the BIO's film choice in the clubhouse: the physical screen, the six film posters and the film dialog.

    run-python.ps1 tools/unreal-engine/python/build_cinema.py [--check]

Runs after build_clubhouse.py on the same Interaction level (its own tag `cinema:2677`, so neither builder removes the
other's actors). Reads `interaction.cinema` (tools/unreal-engine/export-cinema.js) and the web's baked canvases in
tools/unreal-engine/cinema-textures/ (export-cinema-textures.mjs): the screen at rest ("BION / Vad vill du se?"), the
generic "Snart på bion" posters and the film poster's own frame and overlay.

BP_LundenCinema (a BP_LundenInteractionListener) talks to the launcher's CinemaBridge (-LundenCinemaBridge=, the
same file exchange as the boards): on entering the BIO it asks for the day's posters (GET /cinema/posters), E on the
screen opens WBP_LundenCinema (cinema_widget.py) with the web's suggestions and search (GET /youtube-search), and E
on a film poster or a picked result asks the launcher to check that film. A playable film's picture (its YouTube
thumbnail, 16:9 in the middle of the wide screen) and title show on the screen; an unavailable one shows the web's
YouTube error text on a dark screen. The dialog always gives the controls back (Tillbaka till rummet, Escape, a
choice). Shared playback, pause and control are #2678's. Without the launcher (a plain editor run) the posters stay
generic and the dialog says that the search is not available. Ends with LUNDEN_CINEMA_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import cinema_widget as widget
from build_clubhouse import LEVEL, PROJECT
from build_drawings import ensure_asset, save
from build_interaction import DOOR, LISTENER, KIND_BUTTON, interactable, visibility_pick, yaw
from build_network import empty, join, replace
from build_network_peers import local_value, split, string_eq

FOLDER = widget.FOLDER
ACTOR = FOLDER + "/BP_LundenCinema"
SCREEN_MATERIAL = FOLDER + "/M_LundenCinemaScreen"
POSTER_MATERIAL = FOLDER + "/M_LundenCinemaPoster"
TABLE_ASSET = FOLDER + "/ST_LundenCinema"
TEXTURES = Path(__file__).resolve().parents[1] / "cinema-textures"
FLAG = "Lunden.Cinema"
TAG = "cinema:2677"
SCREEN_ID = "cinema-screen"
POSTER_ID = "cinema-poster-"
ME = pp.class_path(ACTOR) + ":"
DIALOG = pp.class_path(widget.WIDGET)
SYS = "KismetSystemLibrary:"
S = "KismetStringLibrary:"
TABLE = "KismetStringTableLibrary:"
ARRAY = "KismetArrayLibrary:"
MID = "MaterialInstanceDynamic:"
TEXT_ACTOR = "/Script/Engine.TextRenderActor"
MESH_ACTOR = "/Script/Engine.StaticMeshActor"
PC = "/Script/Engine.PlayerController"
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
# the web's thumbnail crop: hqdefault (480 × 360) has the 16:9 picture in its middle band (cinemaposters.js film,
# cinemasurface.js); a poster draws a portrait slice of that band into its top 62 % (round(384 × .62) = 238 px)
POSTER_IMAGE = 238 / 384
POSTER_CROP = (480 - 270 * 256 / 238) / 2 / 480
# what the dialog and the screen say (src/cinemaplayer.js; launcher CinemaBridge.cs for the answers it gives)
NO_SEARCH = "Filmsökningen är inte tillgänglig just nu."
NO_CHOICE = "Filmvalet är inte tillgängligt just nu."
SEARCH_LOST = "Filmsökningen kunde inte nås. Försök igen."
FILM_LOST = "YouTube kunde inte nås. Försök igen."
SEARCHING = "Söker på YouTube…"
SUGGESTED = "Förslag för filmkvällen"
ANSWER_SECONDS = 12.0   # one search or film check (the launcher's own timeouts are 8 s)


# Local position on an Engine Plane (100 × 100, normal +Z) turned by Rotator(pitch=-90, yaw): local X runs down and
# local -Y to the viewer's right, so the picture's (u, v) from the top left corner is (0.5 - y / 100, 0.5 + x / 100).
UV_CODE = "return float2(0.5 - Local.y / 100.0, 0.5 + Local.x / 100.0);"
SCREEN_THUMB_UV = ("float k = Aspect / (16.0 / 9.0);\n"
                   "return float2((UV.x - 0.5) * k + 0.5, 0.125 + UV.y * 0.75);")
SCREEN_CODE = ("float k = Aspect / (16.0 / 9.0);\nfloat x = (UV.x - 0.5) * k + 0.5;\n"
               "float3 picture = (HasThumb > 0.5 && x >= 0.0 && x <= 1.0) ? Thumb : float3(0, 0, 0);\n"
               "return lerp(Idle, picture, saturate(Show)) * Brightness;")
POSTER_THUMB_UV = f"return float2({POSTER_CROP:.6f} + UV.x * {1 - 2 * POSTER_CROP:.6f}, 0.125 + UV.y / {POSTER_IMAGE:.6f} * 0.75);"
POSTER_CODE = ("if (Mode < 0.5) return Generic * Brightness;\nif (Mode < 1.5) return Film * Brightness;\n"
               f"float3 picture = UV.y < {POSTER_IMAGE:.6f} ? Thumb : float3(0, 0, 0);\n"
               "return lerp(picture, Overlay.rgb, Overlay.a) * Brightness;")


def texture(name):
    path = FOLDER + "/T_" + name
    source = TEXTURES / (name + ".png")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    asset = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if isinstance(asset, u.Texture2D) and ASSETS.get_metadata_tag(asset, FLAG) == digest:
        return asset
    task = u.AssetImportTask()
    task.filename = str(source)
    task.destination_path = FOLDER
    task.destination_name = "T_" + name
    task.automated = True
    task.replace_existing = True
    task.save = False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = ASSETS.load_asset(path)
    if not isinstance(asset, u.Texture2D):
        raise RuntimeError("Expected an imported Texture2D at " + path)
    asset.set_editor_property("srgb", True)
    for axis in ("address_x", "address_y"):
        asset.set_editor_property(axis, u.TextureAddress.TA_CLAMP)
    ASSETS.set_metadata_tag(asset, FLAG, digest)
    save(asset)
    return asset


def custom(material, code, inputs, output, x, y):
    node = MEL.create_material_expression(material, u.MaterialExpressionCustom, x, y)
    node.set_editor_property("code", code)
    node.set_editor_property("output_type", output)
    pins = []
    for name in inputs:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    return node


def wire(material, source, output, target, name):
    if not MEL.connect_material_expressions(source, output, target, name):
        raise RuntimeError(f"Could not wire {name} in {material.get_name()}")


def scalar(material, name, value, x, y):
    node = MEL.create_material_expression(material, u.MaterialExpressionScalarParameter, x, y)
    node.set_editor_property("parameter_name", name)
    node.set_editor_property("default_value", value)
    return node


def sample(material, name, default, uv, x, y):
    node = MEL.create_material_expression(material, u.MaterialExpressionTextureSampleParameter2D, x, y)
    node.set_editor_property("parameter_name", name)
    node.set_editor_property("texture", default)
    if uv is not None:
        wire(material, uv, "", node, "UVs")
    return node


def local_uv(material):
    world = MEL.create_material_expression(material, u.MaterialExpressionWorldPosition, -1400, 0)
    local = MEL.create_material_expression(material, u.MaterialExpressionTransformPosition, -1200, 0)
    local.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    local.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    wire(material, world, "", local, "")
    uv = custom(material, UV_CODE, ["Local"], u.CustomMaterialOutputType.CMOT_FLOAT2, -1000, 0)
    wire(material, local, "", uv, "Local")
    return uv


def fresh_material(path, stamp):
    material = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if isinstance(material, u.Material) and ASSETS.get_metadata_tag(material, FLAG) == stamp:
        return material, False
    if material is None:
        material = ensure_asset(path, u.Material, u.MaterialFactoryNew())
    else:
        MEL.delete_all_material_expressions(material)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    return material, True


def finish(material, stamp):
    MEL.recompile_material(material)
    ASSETS.set_metadata_tag(material, FLAG, stamp)
    save(material)
    return material


def screen_material(idle, aspect, stamp):
    material, build = fresh_material(SCREEN_MATERIAL, stamp)
    if not build:
        return material
    uv = local_uv(material)
    aspect_node = scalar(material, "Aspect", aspect, -1000, 300)
    thumb_uv = custom(material, SCREEN_THUMB_UV, ["UV", "Aspect"], u.CustomMaterialOutputType.CMOT_FLOAT2, -760, 200)
    wire(material, uv, "", thumb_uv, "UV")
    wire(material, aspect_node, "", thumb_uv, "Aspect")
    idle_sample = sample(material, "Idle", idle, uv, -500, -200)
    thumb = sample(material, "Thumb", idle, thumb_uv, -500, 200)
    code = custom(material, SCREEN_CODE, ["UV", "Idle", "Thumb", "Show", "HasThumb", "Aspect", "Brightness"],
                  u.CustomMaterialOutputType.CMOT_FLOAT3, -200, 0)
    for name, node in (("UV", uv), ("Idle", idle_sample), ("Thumb", thumb), ("Aspect", aspect_node),
                       ("Show", scalar(material, "Show", 0, -500, 500)), ("HasThumb", scalar(material, "HasThumb", 0, -500, 650)),
                       ("Brightness", scalar(material, "Brightness", 1, -500, 800))):
        wire(material, node, "", code, name)
    if not MEL.connect_material_property(code, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the cinema screen")
    return finish(material, stamp)


def poster_material(generic, film, overlay, stamp):
    material, build = fresh_material(POSTER_MATERIAL, stamp)
    if not build:
        return material
    uv = local_uv(material)
    thumb_uv = custom(material, POSTER_THUMB_UV, ["UV"], u.CustomMaterialOutputType.CMOT_FLOAT2, -760, 300)
    wire(material, uv, "", thumb_uv, "UV")
    code = custom(material, POSTER_CODE, ["UV", "Generic", "Film", "Overlay", "Thumb", "Mode", "Brightness"],
                  u.CustomMaterialOutputType.CMOT_FLOAT3, -200, 0)
    wire(material, uv, "", code, "UV")
    for name, default, uvs, y in (("Generic", generic, uv, -400), ("Film", film, uv, -150), ("Thumb", film, thumb_uv, 350)):
        wire(material, sample(material, name, default, uvs, -500, y), "", code, name)
    wire(material, sample(material, "Overlay", overlay, uv, -500, 100), "RGBA", code, "Overlay")
    wire(material, scalar(material, "Mode", 0, -500, 600), "", code, "Mode")
    wire(material, scalar(material, "Brightness", 1, -500, 750), "", code, "Brightness")
    if not MEL.connect_material_property(code, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire the cinema posters")
    return finish(material, stamp)


def poster_instance(index, parent, stamp):
    path = f"{FOLDER}/MI_LundenCinemaPoster{index}"
    mi = ensure_asset(path, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for name, key in (("Generic", f"CinemaPosterGeneric{index}"), ("Film", f"CinemaPosterFilm{index}"),
                      ("Overlay", f"CinemaPosterOverlay{index}"), ("Thumb", f"CinemaPosterFilm{index}")):
        MEL.set_material_instance_texture_parameter_value(mi, name, texture(key))
    MEL.update_material_instance(mi)
    ASSETS.set_metadata_tag(mi, FLAG, stamp)
    save(mi)
    return mi


# Blueprint ----------------------------------------------------------------------------------------------------------

def text_of(g, actor):
    return g.get("TextRender", TEXT_ACTOR, actor)


def say(g, actor, words):
    g.run("TextRenderComponent:K2_SetText", text_of(g, actor), Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))


def material_at(g, index):
    return g.item(g.get("Materials"), index)


def thumbnail(g, file):
    """The film's picture from the launcher's file (an invalid texture when it cannot be read)."""
    return g.pure("KismetRenderingLibrary:ImportFileAsTexture2D", Filename=file)


def functions(bp, spec):
    # Setup: the bridge directory (the launcher's argument, else BridgeOverride from a test) and one MID per face
    g, _ = pp.function(bp, "Setup")
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("Materials"))
    face, _, done = g.loop(g.get("Faces"))
    mesh = g.cast(face, ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    component = g.get("StaticMeshComponent", MESH_ACTOR, mesh)
    made = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=component, ElementIndex=0)
    g.run(ARRAY + "Array_Add", TargetArray=g.get("Materials"), NewItem=made)
    g = g.fork(done, 500)
    g.set("Bridge", g.get("BridgeOverride"))
    parsed = g.node_of(SYS + "ParseParamValue", InString=g.pure(SYS + "GetCommandLine"), InParam="-LundenCinemaBridge=")
    g.branch(pp.out(parsed, "ReturnValue"))
    g.set("Bridge", replace(g, pp.out(parsed, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")]))

    # Send(Packet, Kind) -> Sent: write the request table for the launcher, as BoardsBridge / the players' bridge
    g, p = pp.function(bp, "Send", [("Packet", pp.STRING), ("Kind", pp.STRING)], [("Sent", pp.BOOL)])
    offline = g.branch(g.op("Not_PreBool", A=empty(g, g.get("Bridge"))))
    g.fork(offline, 400).ret(Sent=False)
    table = g.get("TableId")
    escaped = replace(g, p["Packet"], [("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"),
                                         ("'", "\\'"), ('"', '\\"'), ('"', '""')])
    bad = g.branch(g.pure(TABLE + "ImportTableFromCSVString", TableId=table,
                          CSVString=join(g, ['Key,SourceString\n"Packet","', escaped, '"\n'])))
    g.fork(bad, 700).ret(Sent=False)
    key = g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=g.pure("KismetGuidLibrary:NewGuid"))
    ident = local_value(g, "RequestId", pp.STRING, key)
    failed = g.branch(g.pure(TABLE + "ExportTableToCSVFile", TableId=g.get("TableId"),
                             Filename=join(g, [g.get("Bridge"), "/cinema-", ident, ".csv"])))
    g.fork(failed, 1000).ret(Sent=False)
    g.set("Pending", join(g, [g.get("Bridge"), "/result-", ident, ".csv"]))
    g.set("PendingKind", p["Kind"])
    g.set("NextPoll", 0)
    g.set("Deadline", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetRealTimeSeconds"), B=ANSWER_SECONDS))
    g.ret(Sent=True)

    # Row(Index) -> Parts: the launcher's row I<n> split at tabs, padded so that every field exists
    g, p = pp.function(bp, "Row", [("Index", pp.INT)], [("Parts", pp.array(pp.STRING))])
    row = g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"),
                 Key=g.pure(S + "Concat_StrStr", A="I", B=g.pure(S + "Conv_IntToString", InInt=p["Index"])))
    g.ret(Parts=split(g, g.pure(S + "Concat_StrStr", A=row, B="\t\t\t\t\t"), "\t"))

    # ShowNotice(Words): the web's error on the dark screen (cinemasurface.js loading(true, text, true))
    g, p = pp.function(bp, "ShowNotice", [("Words", pp.STRING)])
    g.set("Notice", p["Words"])
    g.set("Chosen", "")
    screen = material_at(g, 0)
    g.run(MID + "SetScalarParameterValue", target=screen, ParameterName="Show", Value=1)
    g.run(MID + "SetScalarParameterValue", target=screen, ParameterName="HasThumb", Value=0)
    say(g, g.get("Caption"), p["Words"])
    say(g, g.get("FilmTitle"), "")
    dialog = g.get("Dialog")
    g.branch(g.pure(SYS + "IsValid", Object=dialog))
    g.run(DIALOG + ":SetStatus", target=dialog, Words=p["Words"])

    # ShowFilm(Parts): the chosen film's picture (16:9 in the middle of the wide screen) and its title
    g, p = pp.function(bp, "ShowFilm", [("Parts", pp.array(pp.STRING))])
    g.set("Chosen", g.item(p["Parts"], 0))
    g.set("ChosenTitle", g.item(p["Parts"], 1))
    g.set("Notice", "")
    screen = material_at(g, 0)
    g.run(MID + "SetScalarParameterValue", target=screen, ParameterName="Show", Value=1)
    g.run(MID + "SetScalarParameterValue", target=screen, ParameterName="HasThumb", Value=0)
    say(g, g.get("Caption"), "")
    say(g, g.get("FilmTitle"), g.item(p["Parts"], 1))
    picture = thumbnail(g, g.item(p["Parts"], 3))
    g.branch(g.pure(SYS + "IsValid", Object=picture))
    g.run(MID + "SetTextureParameterValue", target=material_at(g, 0), ParameterName="Thumb", Value=picture)
    g.run(MID + "SetScalarParameterValue", target=material_at(g, 0), ParameterName="HasThumb", Value=1)

    # ApplyPoster(Index, Parts): the film's poster (its thumbnail under the web's frame) with title and channel
    g, p = pp.function(bp, "ApplyPoster", [("Index", pp.INT), ("Parts", pp.array(pp.STRING))])
    g.run(ARRAY + "Array_Set", TargetArray=g.get("PosterIds"), Index=p["Index"], Item=g.item(p["Parts"], 0), bSizeToFit=True)
    face = g.item(g.get("Materials"), g.op("Add_IntInt", A=p["Index"], B=1))
    g.run(MID + "SetScalarParameterValue", target=face, ParameterName="Mode", Value=1)
    say(g, g.item(g.get("Titles"), p["Index"]), g.item(p["Parts"], 4))
    say(g, g.item(g.get("Channels"), p["Index"]), g.item(p["Parts"], 2))
    picture = thumbnail(g, g.item(p["Parts"], 3))
    g.branch(g.pure(SYS + "IsValid", Object=picture))
    face = g.item(g.get("Materials"), g.op("Add_IntInt", A=p["Index"], B=1))
    g.run(MID + "SetTextureParameterValue", target=face, ParameterName="Thumb", Value=picture)
    g.run(MID + "SetScalarParameterValue", target=face, ParameterName="Mode", Value=2)

    # Answer(): read the launcher's result table and show it
    g, _ = pp.function(bp, "Answer")
    kind = g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key="Kind")
    ok = string_eq(g, g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key="Packet"), "ok")
    words = g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key="Message")
    count = g.pure(S + "Conv_StringToInt", InString=g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key="Count"))
    kind = local_value(g, "AnswerKind", pp.STRING, kind)
    n = local_value(g, "AnswerCount", pp.INT, count)
    good = local_value(g, "AnswerOk", pp.BOOL, ok)
    said = local_value(g, "AnswerWords", pp.STRING, words)
    not_posters = g.branch(string_eq(g, kind, "posters"))
    g.branch(good)
    g.set("Live", True)
    g.branch(g.op("Greater_IntInt", A=n, B=0))
    index, _ = g.count(0, g.op("Min", A=g.op("Subtract_IntInt", A=n, B=1), B=len(spec["posters"]) - 1))
    g.run(ME + "ApplyPoster", Index=index, Parts=g.pure(ME + "Row", result="Parts", Index=index))

    g = g.fork(not_posters, 1400)
    not_film = g.branch(string_eq(g, kind, "film"))
    refused = g.branch(good)
    g.branch(g.op("Greater_IntInt", A=n, B=0))
    g.run(ME + "ShowFilm", Parts=g.pure(ME + "Row", result="Parts", Index=0))
    g.fork(refused, 1700).run(ME + "ShowNotice", Words=said)

    g = g.fork(not_film, 2000)
    g.branch(string_eq(g, kind, "search"))
    dialog = g.get("Dialog")
    g.branch(g.pure(SYS + "IsValid", Object=dialog))
    for name in ("Ids", "Captions", "Thumbs"):
        g.run(ARRAY + "Array_Clear", TargetArray=g.get(name))
    i, done = g.count(0, spec["search"]["results"] - 1)
    parts = local_value(g, "Parts", pp.array(pp.STRING), g.pure(ME + "Row", result="Parts", Index=i))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("Ids"), NewItem=g.item(parts, 0))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("Captions"), NewItem=join(g, [g.item(parts, 1), " · ", g.item(parts, 2)]))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("Thumbs"), NewItem=g.item(parts, 3))
    g = g.fork(done, 2400)
    g.run(DIALOG + ":ShowResults", target=g.get("Dialog"), Words=said, Count=n, Ids=g.get("Ids"),
          Captions=g.get("Captions"), Thumbs=g.get("Thumbs"))

    # Lost(): no answer in time
    g, _ = pp.function(bp, "Lost")
    g.set("Pending", "")
    film = g.branch(string_eq(g, g.get("PendingKind"), "search"))
    dialog = g.get("Dialog")
    g.branch(g.pure(SYS + "IsValid", Object=dialog))
    g.run(DIALOG + ":SetStatus", target=dialog, Words=SEARCH_LOST)
    g = g.fork(film, 800)
    g.branch(string_eq(g, g.get("PendingKind"), "film"))
    g.run(ME + "ShowNotice", Words=FILM_LOST)

    # Poll(): the launcher's result file
    g, _ = pp.function(bp, "Poll")
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("Pending"))))
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextPoll")))
    g.set("NextPoll", g.op("Add_DoubleDouble", A=now, B=.15))
    waiting = g.fork(g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("Pending"))), 500)
    waiting.branch(waiting.op("GreaterEqual_DoubleDouble", A=waiting.pure("GameplayStatics:GetRealTimeSeconds"), B=waiting.get("Deadline")))
    waiting.run(ME + "Lost")
    unread = g.branch(g.pure(TABLE + "ImportTableFromCSVFile", TableId=g.get("TableId"), Filename=g.get("Pending")))
    g.fork(unread, 800).run(ME + "Lost")
    g.set("Pending", "")
    g.run(ME + "Answer")

    # Choose(Id): ask the launcher to check the film (the web's select; its picture or its error comes back)
    g, p = pp.function(bp, "Choose", [("Id", pp.STRING)])
    g.branch(g.op("Not_PreBool", A=empty(g, p["Id"])))
    sent = g.pure(ME + "Send", result="Sent", Packet=join(g, ["film\t", p["Id"]]), Kind="film")
    g.fork(g.branch(sent), 600).run(ME + "ShowNotice", Words=NO_CHOICE)

    # Relay(): a request from the open dialog
    g, _ = pp.function(bp, "Relay")
    dialog = g.get("Dialog")
    g.branch(g.pure(SYS + "IsValid", Object=dialog))
    asked = local_value(g, "Asked", pp.STRING, g.get("Request", DIALOG, dialog))
    g.branch(g.op("Not_PreBool", A=empty(g, asked)))
    g.set("Request", "", DIALOG, g.get("Dialog"))
    film = g.pure(S + "StartsWith", SourceString=asked, InPrefix="film\t")
    kind = g.op("SelectString", A="film", B="search", bPickA=film)
    sent = g.pure(ME + "Send", result="Sent", Packet=asked, Kind=kind)
    g.branch(g.op("Not_PreBool", A=sent))
    search = g.branch(film)
    g.run(ME + "ShowNotice", Words=NO_CHOICE)
    g.fork(search, 900).run(DIALOG + ":SetStatus", target=g.get("Dialog"), Words=NO_SEARCH)

    # OpenDialog(): E on the screen opens the film dialog with the web's suggestions
    g, _ = pp.function(bp, "OpenDialog")
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(SYS + "IsValid", Object=player))
    g.branch(g.op("Not_PreBool", A=g.get("bShowMouseCursor", PC, player)))
    g.branch(g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")))
    view = g.named("UserInterface|CreateWidget")
    pp.feed(view, "Class", DIALOG)
    pp.feed(view, "OwningPlayer", player)
    g.step(view)
    g.branch(g.pure(SYS + "IsValid", Object=pp.out(view, "ReturnValue")))
    g.set("Dialog", pp.out(view, "ReturnValue"))
    g.run("/Script/UMG.UserWidget:AddToViewport", g.get("Dialog"), ZOrder=8)
    g.run(DIALOG + ":Ask", target=g.get("Dialog"), Packet="search\t" + spec["search"]["defaultQuery"],
          Heading=SUGGESTED, Words=SEARCHING)

    # Visit(): entering the BIO asks for the day's posters (never at start-up, cinemaposters.js refresh); a failed list
    # is asked again on the next visit
    g, _ = pp.function(bp, "Visit")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure(SYS + "IsValid", Object=pawn))
    # (a literal .5 on a vector multiply becomes a zero vector: the builder stores the box's centre and half size)
    inside = g.op("IsPointInBox", Point=g.pure("Actor:K2_GetActorLocation", pawn), BoxOrigin=g.get("RoomCentre"), BoxExtent=g.get("RoomExtent"))
    away = g.branch(inside)
    g.branch(g.op("Not_PreBool", A=g.get("Visited")))
    g.set("Visited", True)
    g.branch(g.op("Not_PreBool", A=g.get("Live")))
    g.pure(ME + "Send", result="Sent", Packet="posters", Kind="posters")
    g.fork(away, 900).set("Visited", False)

    # the interaction change event: the screen opens the dialog, a film poster chooses its film
    graph = pp.GRAPH.get_graph_editor(BP.add_function_override(bp, "OnInteractableChanged"))
    entry = next(n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    graph.remove_nodes([n for n in graph.list_all_nodes() if n != entry])
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    ident = pp.out(entry, "Id")
    poster = g.fork(g.branch(string_eq(g, ident, SCREEN_ID)), 500)
    g.run(ME + "OpenDialog")
    poster.branch(poster.pure(S + "StartsWith", SourceString=ident, InPrefix=POSTER_ID))
    index = poster.pure(S + "Conv_StringToInt", InString=poster.pure(S + "RightChop", SourceString=ident, Count=len(POSTER_ID)))
    ids = poster.get("PosterIds")
    poster.branch(poster.op("Less_IntInt", A=index, B=poster.pure(ARRAY + "Array_Length", TargetArray=ids)))
    poster.run(ME + "Choose", Id=poster.item(ids, index))


def events(bp):
    g = pp.events(bp)
    pp.event(g, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(ME + "Setup")
    pp.event(g, bp, "Event Tick", "ReceiveTick", 500)
    g.run(ME + "Visit")
    g.run(ME + "Relay")
    g.run(ME + "Poll")


def receiver(spec, stamp, dialog):
    bp = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if bp and ASSETS.get_metadata_tag(bp, FLAG) == stamp:
        return bp.generated_class()
    if not bp:
        bp = BP.create_blueprint_asset_with_parent(ACTOR, u.load_class(None, pp.class_path(LISTENER)))
        if not bp:
            raise RuntimeError("Could not create " + ACTOR)
    else:
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for name in ("Setup", "Send", "Row", "ShowNotice", "ShowFilm", "ApplyPoster", "Answer", "Lost", "Poll", "Choose",
                     "Relay", "OpenDialog", "Visit", "OnInteractableChanged"):
            if BP.find_graph(bp, name):
                BP.remove_function_graph(bp, name)
    strings = pp.array(pp.STRING)
    pp.variables(bp, {
        "Faces": pp.array(BP.get_object_reference_type(u.StaticMeshActor.static_class())),
        "Titles": pp.array(BP.get_object_reference_type(u.TextRenderActor.static_class())),
        "Channels": pp.array(BP.get_object_reference_type(u.TextRenderActor.static_class())),
        "Caption": BP.get_object_reference_type(u.TextRenderActor.static_class()),
        "FilmTitle": BP.get_object_reference_type(u.TextRenderActor.static_class()),
        "Materials": pp.array(BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())),
        "Dialog": BP.get_object_reference_type(dialog),
        "RoomCentre": pp.VEC, "RoomExtent": pp.VEC, "BridgeOverride": pp.STRING, "Bridge": pp.STRING,
        "TableAsset": BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
        "Pending": pp.STRING, "PendingKind": pp.STRING, "NextPoll": pp.REAL, "Deadline": pp.REAL,
        "Visited": pp.BOOL, "Live": pp.BOOL, "PosterIds": strings, "Chosen": pp.STRING, "ChosenTitle": pp.STRING,
        "Notice": pp.STRING, "Ids": strings, "Captions": strings, "Thumbs": strings,
    })
    for name in ("Faces", "Titles", "Channels", "Caption", "FilmTitle", "RoomCentre", "RoomExtent", "BridgeOverride"):
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    functions(bp, spec)
    events(bp)
    pp.compiled(bp)
    table = ensure_asset(TABLE_ASSET, u.StringTable, u.StringTableFactory())
    save(table)
    defaults = u.get_default_object(bp.generated_class())
    defaults.set_editor_property("TableAsset", table)
    defaults.set_editor_property("TableId", u.StringTableLibrary.get_table_id(table))
    ASSETS.set_metadata_tag(bp, FLAG, stamp)
    save(bp)
    return bp.generated_class()


# Level ----------------------------------------------------------------------------------------------------------------

def mark(actor, label, role):
    if not actor:
        raise RuntimeError("Could not create cinema actor " + label)
    actor.set_actor_label(label)
    actor.tags = list(actor.tags) + [u.Name(TAG), u.Name(TAG + ":" + role)]
    return actor


def facing(yaw_deg):
    import math
    r = math.radians(yaw_deg)
    return u.Vector(math.cos(r), math.sin(r), 0)


def plane(actors, label, role, centre, yaw_deg, size, material, out):
    at = u.Vector(*centre) + facing(yaw_deg) * out
    actor = mark(actors.spawn_actor_from_class(u.StaticMeshActor, at, u.Rotator(pitch=-90, yaw=yaw_deg, roll=0)), label, role)
    component = actor.static_mesh_component
    component.set_mobility(u.ComponentMobility.MOVABLE)
    component.set_static_mesh(ASSETS.load_asset("/Engine/BasicShapes/Plane"))
    component.set_material(0, material)
    component.set_collision_profile_name("NoCollision")
    component.set_editor_property("cast_shadow", False)
    actor.set_actor_scale3d(u.Vector(size[1] / 100, size[0] / 100, 1))
    return actor


def words(actors, label, role, centre, yaw_deg, out, up, size, colour, vertical):
    at = u.Vector(*centre) + facing(yaw_deg) * out + u.Vector(0, 0, up)
    actor = mark(actors.spawn_actor_from_class(u.TextRenderActor, at, yaw(yaw_deg)), label, role)
    text = actor.get_component_by_class(u.TextRenderComponent)
    text.set_mobility(u.ComponentMobility.MOVABLE)
    text.set_text(u.Text(""))
    text.set_horizontal_alignment(u.HorizTextAligment.EHTA_CENTER)
    text.set_vertical_alignment(vertical)
    text.set_world_size(size)
    text.set_text_render_color(colour)
    return actor


def still(centre, yaw_deg):
    """A button that never moves: its open and closed poses are where it stands (as the clubhouse portals)."""
    at, turn = u.Vector(*centre), yaw(yaw_deg)
    return {"TargetOpen": False, "OpenLocation": at, "ClosedLocation": at, "OpenRotation": turn, "ClosedRotation": turn}


def install(actors, spec, cls, screen_mat, poster_mats):
    door = u.load_class(None, pp.class_path(DOOR))
    sc = spec["screen"]
    screen = plane(actors, "Bioduken", "screen", sc["centre"], sc["yaw"], sc["sizeCm"], screen_mat, .3)
    caption = words(actors, "Biodukens text", "caption", sc["centre"], sc["yaw"], 1.2, 0, 10, u.Color(r=255, g=255, b=255, a=255),
                    u.VerticalTextAligment.EVRTA_TEXT_CENTER)
    title = words(actors, "Biodukens filmtitel", "film-title", sc["centre"], sc["yaw"], 1.2, -sc["sizeCm"][1] / 2 + 14, 9,
                  u.Color(r=255, g=255, b=255, a=255), u.VerticalTextAligment.EVRTA_TEXT_CENTER)
    target = mark(interactable(actors, door, SCREEN_ID, KIND_BUTTON, sc["centre"], yaw(sc["yaw"]), **still(sc["centre"], sc["yaw"])),
                  "Välj film på bioduken", "use")
    mark(visibility_pick(actors, target, "Bioduken use", TAG + ":pick", sc["centre"],
                         (2, sc["sizeCm"][0] / 2, sc["sizeCm"][1] / 2), yaw(sc["yaw"])), "Bioduken use", "pick")
    faces, titles, channels = [screen], [], []
    w, h = spec["posterSizeCm"]
    for i, row in enumerate(spec["posters"]):
        faces.append(plane(actors, f"Bioaffisch {i + 1}", "poster", row["centre"], row["yaw"], (w, h), poster_mats[i], .4))
        # cinemaposters.js film(): the title's first line at 70.5 % of the height (bold, 6.2 %), the channel near the foot (3.4 %)
        titles.append(words(actors, f"Bioaffisch {i + 1} titel", "poster-title", row["centre"], row["yaw"], .6, h / 2 - .66 * h,
                            h * .062, u.Color(r=255, g=255, b=255, a=255), u.VerticalTextAligment.EVRTA_TEXT_TOP))
        channels.append(words(actors, f"Bioaffisch {i + 1} kanal", "poster-channel", row["centre"], row["yaw"], .6,
                              h / 2 - .945 * h, h * .034, u.Color(r=158, g=158, b=158, a=255), u.VerticalTextAligment.EVRTA_TEXT_CENTER))
        use = mark(interactable(actors, door, f"{POSTER_ID}{i}", KIND_BUTTON, row["centre"], yaw(row["yaw"]), **still(row["centre"], row["yaw"])),
                   f"Bioaffisch {i + 1} use", "use")
        mark(visibility_pick(actors, use, f"Bioaffisch {i + 1} pick", TAG + ":pick", row["centre"], (2, w / 2 + 3.5, h / 2 + 3.5),
                             yaw(row["yaw"])), f"Bioaffisch {i + 1} pick", "pick")
    cinema = mark(actors.spawn_actor_from_class(cls, u.Vector(*sc["centre"]) + facing(sc["yaw"]) * 200), "Bion", "listener")
    cinema.set_editor_properties({"Faces": faces, "Titles": titles, "Channels": channels, "Caption": caption, "FilmTitle": title,
                                  "RoomCentre": (u.Vector(*spec["room"]["min"]) + u.Vector(*spec["room"]["max"])) / 2,
                                  "RoomExtent": (u.Vector(*spec["room"]["max"]) - u.Vector(*spec["room"]["min"])) / 2})
    return cinema


def validate(actors, spec, cls):
    mine = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    count = lambda role: sum(a.actor_has_tag(TAG + ":" + role) for a in mine)
    posters = len(spec["posters"])
    expected = {"screen": 1, "caption": 1, "film-title": 1, "poster": posters, "poster-title": posters,
                "poster-channel": posters, "use": posters + 1, "pick": posters + 1, "listener": 1}
    actual = {role: count(role) for role in expected}
    if actual != expected:
        raise RuntimeError(f"The cinema actors differ: {actual} != {expected}")
    listener, = [a for a in mine if a.actor_has_tag(TAG + ":listener")]
    if listener.get_class() != cls or len(listener.get_editor_property("Faces")) != posters + 1:
        raise RuntimeError("The cinema listener must be BP_LundenCinema with the screen and every poster")
    ids = sorted(a.get_editor_property("Id") for a in mine if a.actor_has_tag(TAG + ":use"))
    if ids != sorted([SCREEN_ID] + [f"{POSTER_ID}{i}" for i in range(posters)]):
        raise RuntimeError(f"Unexpected cinema interactables {ids}")
    return actual


def main(check):
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"].get("cinema")
    if not spec:
        u.log("LUNDEN_CINEMA skipped, not part of this export")
        return
    stamp = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    for module in (Path(__file__), Path(widget.__file__)):
        stamp.update(module.read_bytes().replace(b"\r\n", b"\n"))
    for png in sorted(TEXTURES.glob("*.png")):
        stamp.update(png.read_bytes())
    stamp = stamp.hexdigest()
    if check:
        bp = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
        if not bp or ASSETS.get_metadata_tag(bp, FLAG) != stamp:
            raise RuntimeError("The generated cinema needs a rebuild")
        cls = bp.generated_class()
    else:
        dialog = widget.build(spec["search"]["suggestions"])
        aspect = spec["screen"]["sizeCm"][0] / spec["screen"]["sizeCm"][1]
        screen_mat = screen_material(texture("CinemaIdle"), aspect, stamp)
        posters = poster_material(texture("CinemaPosterGeneric0"), texture("CinemaPosterFilm0"), texture("CinemaPosterOverlay0"), stamp)
        poster_mats = [poster_instance(i, posters, stamp) for i in range(len(spec["posters"]))]
        cls = receiver(spec, stamp, dialog)
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the clubhouse's Interaction level first")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not check:
        for actor in actors.get_all_level_actors():
            if actor.actor_has_tag(TAG) and not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace " + actor.get_actor_label())
        install(actors, spec, cls, screen_mat, poster_mats)
        if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError("Could not save the Interaction level with the cinema")
    counts = validate(actors, spec, cls)
    u.log("LUNDEN_CINEMA_OK " + json.dumps({"check": check, **counts}))


if __name__ == "__main__":
    main("--check" in sys.argv[1:])
