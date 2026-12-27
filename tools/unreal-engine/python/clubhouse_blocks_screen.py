"""Pay the draw cost for the clubhouse computers' monitors only while they are in use (#2353, #2693: every station)."""

import unreal as u
import lime_shared
import pad_input
import player_parts as pp
from clubhouse_blocks_rules import arithmetic, column_row
from build_clubhouse import rgb_linear

RENDER = "KismetRenderingLibrary:"
CANVAS = "Canvas:"
FORMAT = "RTF_RGBA8_SRGB"
MEL = u.MaterialEditingLibrary
SECONDARY_TEXT = 0xB8C6DA          # #2693: lighter than the first Lime picture's 0x9FB0C8, readable from a standing position
PRIMARY_TEXT = 0xF4F8FF
GLOW = 1.7                         # #2693: the canvas's emissive gain, so the screen reads in the room's lighting (*guess*,
                                   # judged in the ordinary game camera; the web's monitor is an unlit canvas texture)


def color(code):
    value = rgb_linear(code)
    return f"(R={value.r},G={value.g},B={value.b},A=1)"


def create_material(package):
    folder, name = package.rsplit("/", 1)
    if pp.ASSETS.does_asset_exist(package):
        return pp.ASSETS.load_asset(package)
    material = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    frame = MEL.create_material_expression(material, u.MaterialExpressionTextureSampleParameter2D, -550, 0)
    frame.set_editor_properties({"parameter_name": "Board",
                                 "texture": u.load_asset("/Engine/EngineResources/DefaultTexture"),
                                 "sampler_type": u.MaterialSamplerType.SAMPLERTYPE_COLOR})
    gain = MEL.create_material_expression(material, u.MaterialExpressionScalarParameter, -550, 250)
    gain.set_editor_properties({"parameter_name": "Glow", "default_value": GLOW})
    times = MEL.create_material_expression(material, u.MaterialExpressionMultiply, -250, 0)
    if not (MEL.connect_material_expressions(frame, "RGB", times, "A") and MEL.connect_material_expressions(gain, "", times, "B")
            and MEL.connect_material_property(times, "", u.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("Could not bind the clubhouse monitor canvas material")
    MEL.recompile_material(material)
    if not pp.ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save the Lime monitor material")
    return material


def vector2(g, x, y):
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return f"(X={x},Y={y})"
    return g.op("MakeVector2D", X=x, Y=y)


def rectangle(g, canvas, x, y, w, h, shade):
    g.run(CANVAS + "K2_DrawTexture", canvas, ScreenPosition=vector2(g, x, y),
          ScreenSize=vector2(g, w, h), RenderColor=shade)


def text(g, canvas, words, x, y, size, shade=PRIMARY_TEXT):
    g.run(CANVAS + "K2_DrawText", canvas, RenderFont=g.get("Font"), RenderText=words,
          ScreenPosition=vector2(g, x, y), Scale=vector2(g, size, size),
          RenderColor=color(shade) if isinstance(shade, int) else shade)


def accent(g):
    """#2693: the station's own colour (COMPUTER_MEDIA color: Lime, Turkos, Rosa, Guld)."""
    return g.get("Accent")


def coordinate(g, value, cell, offset):
    scaled = g.op("Multiply_DoubleDouble", A=value, B=cell)
    return g.op("Add_DoubleDouble", A=scaled, B=offset)


def tinted(g, index, alpha=1):
    tint = g.item(g.get("Palette"), index)
    if alpha == 1:
        return tint
    channels = g.node_of("KismetMathLibrary:BreakColor", InColor=tint)
    return g.op("MakeColor", R=pp.out(channels, "R"), G=pp.out(channels, "G"), B=pp.out(channels, "B"), A=alpha)


def caption(g, label, value):
    digits = g.pure("KismetStringLibrary:Conv_IntToString", InInt=value)
    return g.pure("KismetStringLibrary:Concat_StrStr", A=label, B=digits)


def notice(g, canvas, w, h):
    """#2691: the room's notice (a refusal, another player's control) along the monitor's foot while it lasts."""
    now = g.pure("GameplayStatics:GetTimeSeconds")
    shown = g.op("Less_DoubleDouble", A=now, B=g.get("NoticeUntil"))
    band = g.op("MakeColor", R=.004, G=.006, B=.014, A=g.op("SelectFloat", A=.92, B=0, bPickA=shown))
    rectangle(g, canvas, 0, round(h * .87), w, h - round(h * .87), band)
    text(g, canvas, g.op("SelectString", A=g.get("Notice"), B="", bPickA=shown), round(w * .04), round(h * .895), 1.8, 0xFFD25E)


def shared_title(g):
    """#2691: the shared computer's app as its card's title (lime_shared.TITLES), KLOSSAR for the local Lime."""
    title = "KLOSSAR"
    for app, words in lime_shared.TITLES.items():
        title = g.op("SelectString", A=words, B=title, bPickA=g.op("BooleanAND", A=g.get("Shared"),
                                                                     B=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("RoomApp"), B=app)))
    return title


def install(bp, spec, method):
    w, h = spec["canvas"]
    cols, rows = spec["rules"]["cols"], spec["rules"]["rows"]
    cell = int(h * .92 / rows)
    bw, bh = cell * cols, cell * rows
    ox, oy = round(w * .36 - bw / 2), round((h - bh) / 2)
    sidebar = ox + bw + round(w * .05)

    g, _ = pp.function(bp, "InitMonitor")
    target = g.pure(RENDER + "CreateRenderTarget2D", Width=w, Height=h, Format=FORMAT)
    g.set("RenderTarget", target)
    component = g.pure("Actor:GetComponentByClass", g.get("Surface"), ComponentClass="/Script/Engine.StaticMeshComponent")
    picked = g.cast(component, ("CastToActorComponent",), u.ActorComponent.static_class(), u.StaticMeshComponent.static_class())
    mid = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", picked, ElementIndex=0)
    g.run("MaterialInstanceDynamic:SetTextureParameterValue", mid, ParameterName="Board", Value=g.get("RenderTarget"))

    g, _ = pp.function(bp, "DrawMonitor")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("RenderTarget")))
    drawing = g.node_of(RENDER + "BeginDrawCanvasToRenderTarget", TextureRenderTarget=g.get("RenderTarget"))
    canvas = pp.out(drawing, "Canvas")
    # #2724: without a renderer (-nullrhi) the target has no resource and Begin gives no canvas: close the draw, nothing more
    blank = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=canvas))
    g.fork(blank, 500).run(RENDER + "EndDrawCanvasToRenderTarget", Context=pp.out(drawing, "Context"))
    rectangle(g, canvas, 0, 0, w, h, color(0x0A1220))
    # #3221: Laptopen without the room: the Klipp feed while it plays, else the dark screen (src/laptop.js offMat)
    feed = g.op("BooleanAND", A=g.pure(method + "IsLaptop", result="Laptop"), B=g.op("Not_PreBool", A=g.get("Shared")))
    clubhouse = g.branch(feed)
    feeding = g.branch(g.get("FeedOn"))
    g.run(method + "DrawFeed", Canvas=canvas)
    g.run(RENDER + "EndDrawCanvasToRenderTarget", Context=pp.out(drawing, "Context"))
    dark = g.fork(feeding, g.y + 300)
    rectangle(dark, canvas, 0, 0, w, h, color(0x07080A))
    dark.run(RENDER + "EndDrawCanvasToRenderTarget", Context=pp.out(drawing, "Context"))
    g = g.fork(clubhouse, 600)
    # #2691: switched off through the room: the dark monitor glass (COMPUTER_MEDIA.offColor, ComputerHub.syncPower)
    lit = g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.get("Shared"), B=g.op("Not_PreBool", A=g.get("RoomPower")))))
    dark = g.fork(lit, 700)
    rectangle(dark, canvas, 0, 0, w, h, color(0x030407))
    notice(dark, canvas, w, h)
    dark.run(RENDER + "EndDrawCanvasToRenderTarget", Context=pp.out(drawing, "Context"))
    rectangle(g, canvas, 0, 0, w, max(4, h // 36), accent(g))
    # #3221: the room's YouTube film over the monitor for everybody in the room (lime_youtube.DrawFilm), but the
    # controller's own start page while it chooses
    film = g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("Shared"), B=g.op("Not_PreBool", A=g.get("Session"))),
                B=g.op("BooleanAND", A=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("RoomApp"), B="youtube"),
                       B=g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=g.get("RoomVideo")))))
    tube = g.fork(g.branch(g.op("Not_PreBool", A=film)), 900)
    tube.run(method + "DrawFilm", Canvas=canvas)
    notice(tube, canvas, w, h)
    tube.run(RENDER + "EndDrawCanvasToRenderTarget", Context=pp.out(drawing, "Context"))
    idle = g.branch(g.op("BooleanOR", A=g.get("Session"), B=g.get("Watching")))
    rested = g.fork(idle, 1100)
    # (shared: the room's app and who uses the computer, as drawComputerMenu / drawArcadeCard)
    other = rested.op("BooleanAND", A=rested.get("Shared"), B=rested.op("EqualEqual_IntInt", A=rested.get("RoomOwner"), B=2))
    klossar = rested.op("BooleanOR", A=rested.pure("KismetStringLibrary:EqualEqual_StrStr", A=rested.get("RoomApp"), B="blocks"),
                        B=rested.pure("KismetStringLibrary:EqualEqual_StrStr", A=rested.get("RoomApp"), B="meteors"))  # (#2695: a game)
    user = rested.pure("KismetStringLibrary:Concat_StrStr", A=rested.get("RoomName"),
                       B=rested.op("SelectString", A=" spelar.", B=lime_shared.IN_USE, bPickA=klossar))
    # #2693: larger, lighter words: the station's name and the key, readable from where one stands
    text(rested, canvas, shared_title(rested), round(w * .12), round(h * .2), 5.4, accent(rested))
    name = rested.pure("KismetStringLibrary:Replace", SourceString=rested.get("Label"), From=" · ", To=" ", SearchCase="CaseSensitive")
    station = rested.pure("KismetStringLibrary:Concat_StrStr", A="Tryck E · ", B=rested.pure("KismetStringLibrary:ToUpper", SourceString=name))
    text(rested, canvas, rested.op("SelectString", A=user, B=station, bPickA=other), round(w * .12), round(h * .56), 2.8)
    notice(rested, canvas, w, h)
    rested.run(RENDER + "EndDrawCanvasToRenderTarget", Context=pp.out(drawing, "Context"))

    # #2694: a Meteoriter session (lime_meteors.MDraw), local or the room's app
    # (#2695: also another controller's Meteoriter, drawn from their picture)
    watched = g.op("BooleanAND", A=g.get("Watching"), B=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("FeedApp"), B="meteors"))
    klossar = g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.op("BooleanOR", A=g.get("Session"), B=watched), B=g.pure(
        "KismetStringLibrary:EqualEqual_StrStr", A=g.pure(method + "ActiveApp", result="App"), B="meteors"))))
    meteors = g.fork(klossar, 1300)
    meteors.run(method + "MDraw", Canvas=canvas)
    notice(meteors, canvas, w, h)
    meteors.run(RENDER + "EndDrawCanvasToRenderTarget", Context=pp.out(drawing, "Context"))
    # #2691: in control of the shared computer with another app than Klossar: its card and the app keys
    menu = g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("Session"), B=g.get("Shared")),
                                                B=g.pure("KismetStringLibrary:NotEqual_StrStr", A=g.get("RoomApp"), B="blocks"))))
    start = g.fork(menu, 1500)
    text(start, canvas, shared_title(start), round(w * .1), round(h * .12), 3.4, accent(start))
    text(start, canvas, "Du styr datorn. Välj YouTube eller Spel.", round(w * .1), round(h * .3), 1.9)  # (ComputerHub's status)
    for row, keyboard, pad in lime_shared.KEYS:
        text(start, canvas, pad_input.words(start, method, keyboard, pad), round(w * .1), round(h * row), 1.8, SECONDARY_TEXT)
    notice(start, canvas, w, h)
    start.run(RENDER + "EndDrawCanvasToRenderTarget", Context=pp.out(drawing, "Context"))

    rectangle(g, canvas, ox - 2, oy - 2, bw + 4, bh + 4, accent(g))
    rectangle(g, canvas, ox, oy, bw, bh, color(0x111C2E))
    i, done = g.count(0, cols * rows - 1)
    value = g.item(g.get("Cells"), i)
    g.branch(arithmetic(g, "Greater", value, 0))
    x, y = arithmetic(g, "Percent", i, cols), arithmetic(g, "Divide", i, cols)
    rectangle(g, canvas, coordinate(g, x, cell, ox + 1), coordinate(g, y, cell, oy + 1),
              cell - 2, cell - 2, tinted(g, arithmetic(g, "Subtract", value, 1)))

    g = g.fork(done, 1800)
    stopped = g.branch(g.get("Running"))
    running = g
    ghost = running.pure(method + "FindDrop", result="LandingY")
    i, ghosts_done = running.count(0, 3)
    x, y = column_row(running, running.get("Piece"), running.get("Turn"), i, running.get("PieceX"), ghost)
    running.branch(arithmetic(running, "GreaterEqual", y, 0))
    rectangle(running, canvas, coordinate(running, x, cell, ox + 1), coordinate(running, y, cell, oy + 1),
              cell - 2, cell - 2, tinted(running, running.get("Piece"), .25))
    running = running.fork(ghosts_done, 2600)
    i, piece_done = running.count(0, 3)
    x, y = column_row(running, running.get("Piece"), running.get("Turn"), i, running.get("PieceX"), running.get("PieceY"))
    running.branch(arithmetic(running, "GreaterEqual", y, 0))
    rectangle(running, canvas, coordinate(running, x, cell, ox + 1), coordinate(running, y, cell, oy + 1),
              cell - 2, cell - 2, tinted(running, running.get("Piece")))
    running = running.fork(piece_done, 3400)
    text(running, canvas, "Nästa", sidebar, oy, 1.9, SECONDARY_TEXT)
    i, preview_done = running.count(0, 3)
    x, y = column_row(running, running.get("Next"), 0, i, 0, 0)
    # #3025: a whole number: the promotable multiply takes its type from the int column/row pin, so a fractional cell
    # size became 0 and drew all four cells of the next piece on top of each other
    preview_cell = round(cell * .8)
    rectangle(running, canvas, coordinate(running, x, preview_cell, sidebar), coordinate(running, y, preview_cell, oy + round(h / 12)),
              preview_cell - 2, preview_cell - 2, tinted(running, running.get("Next")))
    running = running.fork(preview_done, 4200)
    for row, name, label in ((.36, "Score", "Poäng  "), (.57, "Lines", "Rader  "), (.76, "Level", "Nivå  ")):
        text(running, canvas, caption(running, label, running.get(name)), sidebar, oy + h * row, 2.1)
    # #2691: another player's game: whose it is
    text(running, canvas, running.op("SelectString", A=running.pure("KismetStringLibrary:Concat_StrStr", A=running.get("RoomName"), B=" spelar"),
                                     B="", bPickA=running.get("Watching")), sidebar, oy + h * .84, 1.6, SECONDARY_TEXT)
    notice(running, canvas, w, h)
    running.run(RENDER + "EndDrawCanvasToRenderTarget", Context=pp.out(drawing, "Context"))

    # #2353: the web's overlay on a stopped Klossar (drawBlocks / overlay): the board dimmed, the words on the left and
    # "Topplista" (DrawRounds: the shared list, else the profile's own rounds) on the right
    paused = g.fork(stopped, 5000)
    rectangle(paused, canvas, 0, max(4, h // 36), w, h - max(4, h // 36), color(0x050912).replace("A=1)", "A=0.94)"))  # (the web blends .72 in sRGB; this canvas blends linear)
    left = round(w * .06)
    text(paused, canvas, "KLOSSAR", left, h * .1, 4.2, accent(paused))
    over = paused.get("GameOver")
    ended = paused.pure("KismetStringLibrary:Concat_StrStr", A=caption(paused, "Slut! ", paused.get("Score")), B=" poäng")
    fresh = pad_input.words(paused, method, "Starta med mellanslag", "Starta med A")
    theirs = paused.pure("KismetStringLibrary:Concat_StrStr", A=paused.get("RoomName"), B=" spelar")
    first = paused.op("SelectString", A=ended, B=paused.op("SelectString", A=theirs, B=fresh, bPickA=paused.get("Watching")),
                      bPickA=over)
    text(paused, canvas, first, left, h * .33, 1.9)
    # #2818: the pad's buttons while the pad was used last (build_clubhouse_blocks.py CONTROLS)
    second = paused.op("SelectString", A=pad_input.words(paused, method, "Mellanslag: spela igen", "A: spela igen"),
                       B=pad_input.words(paused, method, "Pilar: flytta och vrid", "Spaken: flytta och vrid"), bPickA=over)
    text(paused, canvas, second, left, h * .44, 1.9)
    text(paused, canvas, paused.op("SelectString", A="", B=caption(paused, "Rekord  ", paused.get("BestScore")),
                                   bPickA=paused.get("Watching")), left, h * .58, 1.95)
    text(paused, canvas, pad_input.words(paused, method, "E · lämna", "X · lämna"), left, h * .76, 1.65, SECONDARY_TEXT)
    # #2691: the shared computer's other keys while we control it
    shared_keys = paused.op("BooleanAND", A=paused.get("Shared"), B=paused.get("Session"))
    text(paused, canvas, paused.op("SelectString", A=pad_input.words(paused, method, "1 · startsida   3 · Meteoriter   0 · stäng av",
                                                                     "Styrkors · startsida / Meteoriter / av"),
                                   B=pad_input.words(paused, method, "3 · Meteoriter", "Styrkors ned · Meteoriter"),  # #2694
                                   bPickA=shared_keys), left, h * .87, 1.45, SECONDARY_TEXT)
    paused.run(method + "DrawRounds", Canvas=canvas, Board="klossar", X=round(w * .58, 2), Y=round(h * .08, 2), W=round(w * .38, 2),
               H=round(h * .84, 2))
    notice(paused, canvas, w, h)
    paused.run(RENDER + "EndDrawCanvasToRenderTarget", Context=pp.out(drawing, "Context"))
