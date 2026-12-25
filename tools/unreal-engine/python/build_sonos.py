"""Build L1007's SYMFONISK music (#2689): the six channels of licensed recordings in the three speakers, with the web's
volume steps, room levels and panel (src/sonos.js Sonos, src/music.js, src/keep.js sonos, main.js behindWall).

    run-python.ps1 tools/unreal-engine/python/build_sonos.py [--force] [--check]

Inputs: tools/unreal-engine/sonos-contract.json (sonos-contract.mjs: channels, recordings, gain law, panner, room rule
and L1007's wall segments), the recordings under music/ (each channel's .ogg, the web's first choice; CC BY 4.0, credits
in music/CREDITS.md) and the speakers' furniture ids in the #2245 export (measurements.json furnishing.items).
Everything it writes is generated (Content/Lunden/Generated/Sonos, ignored by Git):

  SW_<basename>      one SoundWave per recording, in SC_LundenMusic (the menu's Musik) and the submix SM_LundenSonos
  SM_LundenSonos     the speakers' own submix: the tests record it alone (tests/test_sonos.py)
  ATT_LundenSonos    the web's PannerNode: inverse distance, refDistance 1 m, rolloff 1.1 (UE's inverse law with the
                     radius and falloff that give the same curve, as peer_audio.py), spatialised by Unreal (#2952)
  WBP_LundenSonos    the panel: channel, now playing, volume, the web's help line; and the aim line
  BP_LundenSonos     in Level_Sonos (world-levels.json): one voice per speaker at the speaker's actor, all three
                     started together; each voice's level = masterGain x SONOS.gain x (volume / steps)^1.5 x the room
                     factor (SONOS.floor on another level than the listener, SONOS.wall behind a wall or slab), as
                     Sonos.update, a tenth of a second at a time. E on a speaker plays and opens the panel (the web's
                     reading mode: walking stops); A D change channel, W S the volume, Space plays or pauses, E closes
                     (the music plays on). A finished recording gives the channel's next one. Playing, channel and
                     volume are kept per profile in the save (src/keep.js sonos).
                     #3017: the speakers' status lights turn white while the music plays (Sonos.update sonosLed; the
                     LED nodes of l1007.glb); main.js setDuck in the web's order, eased over 0.3 s: Kaffeturbo 0.3,
                     the car radio (CarDuck, #3229), the running vacuum (BP_LundenMess Running) within 600 cm of a
                     speaker 0.45 (#3218), a smart speaker talking within 600 cm of the eye 0.45 (#2354; Tilly's
                     laptop clips have no source in the game); every play and
                     channel change while playing bumps the statistics counter `songs` (sonos.onPlay); on our flat's
                     roof, and on any other roof or in the air outdoors (the feet more than ROOFS.aloft over the
                     ground: the site's ground collision under them, not in a stairwell or visited flat), every speaker is
                     on another level and behind it (player.aloft, behindWall); in a visited
                     flat (L1004, L1201: world.unitAt) the listener is on level 0 and its own slabs, ours and its walls
                     on the visitor's level muffle (behindWall with player.unit); a channel whose recordings cannot
                     be loaded stays quiet and says so.
Ends with LUNDEN_SONOS_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pad_input  # noqa: E402
import player_parts as pp  # noqa: E402
import river_fishing_input as inputs  # noqa: E402
from build_drawings import ensure_asset, save  # noqa: E402
from build_interaction import visibility_pick  # noqa: E402
from build_pilot_doors import blueprint  # noqa: E402
from build_stats import local, lget, lset  # noqa: E402

FOLDER = "/Game/Lunden/Generated/Sonos"
PATH = FOLDER + "/BP_LundenSonos"
WIDGET = FOLDER + "/WBP_LundenSonos"
LEVEL = FOLDER + "/Level_Sonos"
SUBMIX = FOLDER + "/SM_LundenSonos"
ATTENUATION = FOLDER + "/ATT_LundenSonos"
MUSIC_CLASS = "/Game/Lunden/Audio/SC_LundenMusic"
ME = pp.class_path(PATH) + ":"
UMG = "/Script/UMG."
PC = "/Script/Engine.PlayerController"
CHARACTER = "/Script/Engine.Character"
MOVE = "/Script/Engine.CharacterMovementComponent"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
ARR = "KismetArrayLibrary:"
TAG = "lunden:sonos"
BODY = "sonos-speaker:"  # + the speaker's index: the box the view ray meets
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
CONTRACT = REPO / "tools/unreal-engine/sonos-contract.json"
DISK = PROJECT / "Content" / FOLDER.removeprefix("/Game/")
STAMP = DISK / "sonos-stamp.json"
SETTLE = .25  # s between opening and closing the panel (a key read twice; as build_outdoor_gym.py)
ROOM_STEP = .1  # s between room updates (the web eases each speaker's gain over 0.15 s, Sonos.update)
EASE = .15  # s: AdjustVolume's fade, the web's setTargetAtTime(k, t, 0.15)
REACH = 220.0  # cm: HOLD.reach, how far the view picks a speaker (main.js raycaster.far)
AIM_MARGIN = 1.5  # cm round the speaker's own box (*guess*), so its edge is easy to aim at
EYE = 162.0  # cm: the standing eye over the feet (src/config.js PLAYER), for the listener's level
METHODS = ("Edge", "GuardRest", "InputAllowed", "ClearSight", "Gain", "ListenerLevel", "ThroughSlab", "BehindWall", "FindSpeakers",
           "AimSpeaker", "StopVoices", "StartTrack", "ApplyGains", "UpdateRooms", "Play", "Pause", "Toggle", "Next",
           "SetVolume", "OpenPanel", "ClosePanel", "Refresh", "SaveSonos", "RestoreSonos", "PanelKeys", "TickSonos",
           "SetLed", "DuckNow", "CountSong", "UnitAt", "VacuumNear", "FindGround", "GroundUnder", "AwayAloft", "DiscoMusic",
           pad_input.FUNCTION)
STATS = "/Game/Lunden/Stats/BPC_LundenStats"  # (only its Bump: the Stats assets are not changed, #3017)
TURBO = "/Game/Lunden/Generated/Turbo/BP_LundenTurbo"  # (its Active: the Kaffeturbo is running)
STEP = "/Game/Lunden/Player/BPC_LundenStepSurface"  # (its FeetInfo Where: core = a stairwell, src/core.js contains)
GROUND_TAG = "derived:site-collision"  # build_site.py: the walkable ground's collision copies
GROUND_UP, GROUND_DOWN = 3000.0, 100000.0  # cm over and under the feet the ground is looked for (the garage under the deck)
NEST = "/Game/Lunden/Generated/Nest/BP_LundenNest"  # (its Talking: a smart speaker speaks, #2354; only read)
MESS = "/Game/Lunden/Kitchen/BP_LundenMess"  # (its Running and Vacuum: the stick vacuum's motor and actor, #2900; only read)
LED_MATERIAL = "bas_4a4a4a_r100_m0"  # src/furniture.js sonosLed (MeshBasicMaterial 0x4a4a4a) as the export names it
KEYS = {"Playing": "sonos:playing", "Channel": "sonos:channel", "Volume": "sonos:volume"}


def srgb(c):
    v = c / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def num(g, a, op, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


EDGES = {"A": 0, "D": 1, "W": 2, "S": 3, "SpaceBar": 4, "E": 5}


def pressed(g, keys):
    """True in the one frame the first of `keys` goes down (any of them held = down): Edge() keeps each control's last
    state, as the TV's latch does. WasInputKeyJustPressed can read one press in several of the actor's frames."""
    pc = inputs.controller(g)
    down = None
    for key in keys:
        held = g.pure("PlayerController:IsInputKeyDown", target=pc, Key=key)
        down = held if down is None else g.op("BooleanOR", A=down, B=held)
    return pp.out(g.node_of(ME + "Edge", Index=EDGES[keys[0]], Down=down), "Pulse")


def edge_graph(bp):
    g, p = pp.function(bp, "Edge", [("Index", pp.INT), ("Down", pp.BOOL)], [("Pulse", pp.BOOL)])
    was = g.item(g.get("Held"), p["Index"])
    # (a local keeps the pulse: the pure reads would otherwise run after the Array_Set below)
    local(g, "Rising", pp.BOOL)
    lset(g, "Rising", g.op("BooleanAND", A=p["Down"], B=g.op("Not_PreBool", A=was)))
    g.run(ARR + "Array_Set", TargetArray=g.get("Held"), Index=p["Index"], Item=p["Down"], bSizeToFit=True)
    g.ret(Pulse=lget(g, "Rising"))


def merge(g, *execs):
    """A pass-through Branch that every `execs` (and g's own chain) continue into."""
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for e in execs:
        pp.link(e, pp.inp(node, "execute"))
    return node


def split(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


# assets -------------------------------------------------------------------------------------------------------------------

def import_waves(contract):
    """One SoundWave per recording from its .ogg (the web's first choice), in the Musik class and the speakers' submix."""
    submix = ensure_asset(SUBMIX, u.SoundSubmix, u.SoundSubmixFactory())
    save(submix)
    music = u.load_asset(MUSIC_CLASS)
    if not music:
        raise RuntimeError("Build the audio classes first (build_audio.py: SC_LundenMusic)")
    waves = []
    for channel in contract["channels"]:
        for track in channel["tracks"]:
            name, ogg = "SW_" + track["basename"].replace("-", "_"), REPO / track["files"][0]
            path = f"{FOLDER}/{name}"
            wave = u.load_asset(path) if pp.ASSETS.does_asset_exist(path) else None
            if not wave or pp.ASSETS.get_metadata_tag(wave, "Lunden.Source") != digest(ogg):
                task = u.AssetImportTask()
                task.set_editor_property("filename", str(ogg))
                task.set_editor_property("destination_path", FOLDER)
                task.set_editor_property("destination_name", name)
                task.set_editor_property("automated", True)
                task.set_editor_property("replace_existing", True)
                task.set_editor_property("save", False)
                u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
                wave = u.load_asset(path)
                if not isinstance(wave, u.SoundWave):
                    raise RuntimeError(f"Could not import {ogg}")
                pp.ASSETS.set_metadata_tag(wave, "Lunden.Source", digest(ogg))
            wave.set_editor_property("sound_class_object", music)
            wave.set_editor_property("sound_submix_object", submix)
            wave.set_editor_property("looping", False)
            # the three voices of one recording stay in step: a far, quiet one keeps playing instead of being culled and
            # restarted (the web's three panners share one stream)
            wave.set_editor_property("virtualization_mode", u.VirtualizationMode.PLAY_WHEN_SILENT)
            save(wave)
            waves.append(wave)
    return waves


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def attenuation(contract):
    """The web's PannerNode (inverse, refDistance, rolloffFactor) as UE's inverse law (see peer_audio.py)."""
    panner = contract["panner"]
    att = ensure_asset(ATTENUATION, u.SoundAttenuation, u.SoundAttenuationFactory())
    settings = att.get_editor_property("attenuation")
    numerator = 100.0 * panner["refDistance"] / panner["rolloff"]
    for name, value in {"spatialize": True, "distance_algorithm": u.AttenuationDistanceModel.INVERSE,
                        "attenuation_shape_extents": u.Vector(100.0 * panner["refDistance"] - numerator, 0, 0),
                        "falloff_distance": numerator / 0.02, "enable_occlusion": False}.items():
        settings.set_editor_property(name, value)
    att.set_editor_property("attenuation", settings)
    save(att)
    return att


def make_panel():
    """The web's #sonos-panel at the bottom centre: the channel, now playing, the volume and the help line."""
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Title"):
        add(bp, u.CanvasPanel, "Root", "")
        frame = add(bp, u.Border, "Panel", "Root")
        slot = frame.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 1), maximum=u.Vector2D(.5, 1)))
        slot.set_alignment(u.Vector2D(.5, 1))
        slot.set_position(u.Vector2D(0, -16))
        slot.set_auto_size(True)
        frame.set_padding(u.Margin(14, 10, 14, 8))
        frame.set_brush_color(u.LinearColor(srgb(20), srgb(35), srgb(45), .82))
        add(bp, u.VerticalBox, "Body", "Panel")
        for name, size in (("Title", 18), ("Track", 14), ("Meter", 0), ("Help", 12)):
            wrapper = add(bp, u.InvalidationBox, name, "Body")
            wrapper.set_editor_property("can_cache", False)
            if name == "Meter":
                add(bp, u.ProgressBar, "MeterBar", name)
                continue
            line = add(bp, u.TextBlock, name + "Text", name)
            font = line.get_editor_property("font")
            font.set_editor_property("size", size)
            line.set_editor_property("font", font)
            line.set_editor_property("justification", u.TextJustify.CENTER)
            line.set_editor_property("min_desired_width", 330.0)
            line.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
    # the volume meter: index.html .vol, a white fill on a dark track
    meter = lookup(bp, "MeterBar")
    meter.set_fill_color_and_opacity(u.LinearColor(1, 1, 1, 1))
    style = meter.get_editor_property("widget_style")
    track = style.get_editor_property("background_image")
    track.set_editor_property("tint_color", u.SlateColor(specified_color=u.LinearColor(.02, .03, .04, 1)))
    style.set_editor_property("background_image", track)
    meter.set_editor_property("widget_style", style)
    inputs_ = (("Title", pp.STRING), ("Track", pp.STRING), ("Percent", pp.REAL), ("Help", pp.STRING), ("Panel", pp.BOOL))
    if "ShowSonos" in map(str, pp.BP.list_graph_names(bp)):
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "ShowSonos")
        entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
        g = pp.Graph(editor, pp.out(entry, "then"), bp)
        p = {name: pp.out(entry, name) for name, _ in inputs_}
    else:
        g, p = pp.function(bp, "ShowSonos", inputs_)
    for key in ("Title", "Track", "Help"):
        block = g.pure(UMG + "ContentWidget:GetContent", g.get(key))
        label = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
        g.run(UMG + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p[key]))
    bar = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Meter")), ["CastToProgressBar"], u.ProgressBar.static_class())
    g.run(UMG + "ProgressBar:SetPercent", bar, InPercent=p["Percent"])
    for key in ("Track", "Meter", "Help"):
        off = g.fork(g.branch(p["Panel"]), g.y + 300)  # (an enum pin: one visibility call per case)
        g.run(UMG + "Widget:SetVisibility", g.get(key), InVisibility="SelfHitTestInvisible")
        off.run(UMG + "Widget:SetVisibility", off.get(key), InVisibility="Collapsed")
        merge(g, off.exec)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


# the room rule (main.js throughSlab, behindWall; Sonos.update) --------------------------------------------------------------

def ground_graphs(bp, c):
    """#3017: player.aloft away from our flat: GroundUnder(Feet) gives GroundCm, the highest of the site's walkable ground
    copies (build_site.py, tagged derived:site-collision: terrain, streets, paths, the courtyard deck, the bridges; never a
    building or roof) on the vertical through the feet, as src/surroundings.js groundY; AwayAloft(Feet) sets Aloft when the
    feet are outside our footprint, not in a visited flat (Unit) or a stairwell (BPC_LundenStepSurface Where core) and more
    than ROOFS.aloft over that ground (or over no ground at all)."""
    g, _ = pp.function(bp, "FindGround")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(ARR + "Array_Length", TargetArray=g.get("Ground")), B=0))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=GROUND_TAG, result="OutActors")
    actor, _, _ = g.loop(found)
    mesh = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent")
    typed = g.cast(mesh, ["CastToPrimitiveComponent"], u.PrimitiveComponent.static_class())
    g.run(ARR + "Array_Add", TargetArray=g.get("Ground"), NewItem=typed)

    g, p = pp.function(bp, "GroundUnder", [("Feet", pp.VEC)])
    g.run(ME + "FindGround")
    g.set("GroundHit", False)
    g.set("GroundCm", -1e9)
    top = g.op("Add_VectorVector", A=p["Feet"], B=g.op("MakeVector", X=0, Y=0, Z=GROUND_UP))
    bottom = g.op("Subtract_VectorVector", A=p["Feet"], B=g.op("MakeVector", X=0, Y=0, Z=GROUND_DOWN))
    piece, _, _ = g.loop(g.get("Ground"))
    g.branch(inputs.valid(g, piece))
    trace = g.node_of("PrimitiveComponent:K2_LineTraceComponent", target=piece, TraceStart=top, TraceEnd=bottom,
                      bTraceComplex=True, bShowTrace=False, bPersistentShowTrace=False)
    _, _, z = split(g, pp.out(trace, "HitLocation"))
    g.branch(g.op("BooleanAND", A=pp.out(trace, "ReturnValue"), B=num(g, z, "Greater", g.get("GroundCm"))))
    g.set("GroundCm", z)
    g.set("GroundHit", True)

    g, p = pp.function(bp, "AwayAloft", [("Feet", pp.VEC)])
    g.set("Aloft", False)
    fx, fy, fz = split(g, p["Feet"])
    over = g.op("BooleanAND", A=g.op("InRange_FloatFloat", Value=fx, Min=0, Max=100.0 * c["size"]["x"], InclusiveMin=False, InclusiveMax=False),
                B=g.op("InRange_FloatFloat", Value=fy, Min=0, Max=100.0 * c["size"]["z"], InclusiveMin=False, InclusiveMax=False))
    # (the web's order: the stairwell, then a visited flat's rooms, then the height; over our footprint ListenerLevel decides)
    g.branch(g.op("Not_PreBool", A=over))
    g.branch(g.op("Less_IntInt", A=g.get("Unit"), B=0))
    step = inputs.typed_component(g, inputs.pawn(g), pp.class_path(STEP))
    info = g.node_of(pp.class_path(STEP) + ":FeetInfo", step)
    g.branch(g.op("NotEqual_NameName", A=pp.out(info, "Where"), B="core"))
    g.run(ME + "GroundUnder", Feet=p["Feet"])
    high = num(g, fz, "Greater", g.op("Add_DoubleDouble", A=g.get("GroundCm"), B=100.0 * c["roof"]["aloft"]))
    g.set("Aloft", g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("GroundHit")), B=high))


def room_graphs(bp, c):
    floor1 = 100.0 * c["levels"][1]["floor"]
    ground_graphs(bp, c)
    g, _ = pp.function(bp, "ListenerLevel", [], [("Level", pp.INT)], pure=True)
    ex, ey, ez = split(g, inputs.eye(g))
    feet = g.op("Subtract_DoubleDouble", A=ez, B=EYE)
    level = g.op("SelectInt", A=1, B=0, bPickA=num(g, feet, "GreaterEqual", floor1 - 50))
    # #3017: main.js sonos.update(player.aloft ? -1 : ...): up on our flat's roof (player.aloft over its footprint: the
    # feet within the margin of UNIT_TOP) every speaker is on another level
    top = 100.0 * (c["roof"]["unitTop"] - c["roof"]["margin"])
    over = g.op("BooleanAND", A=g.op("InRange_FloatFloat", Value=ex, Min=0, Max=100.0 * c["size"]["x"], InclusiveMin=False, InclusiveMax=False),
                B=g.op("InRange_FloatFloat", Value=ey, Min=0, Max=100.0 * c["size"]["z"], InclusiveMin=False, InclusiveMax=False))
    # (away from it: AwayAloft, the feet over the ground + ROOFS.aloft, on another building's roof or in the air)
    aloft = g.op("BooleanOR", A=g.op("BooleanAND", A=over, B=num(g, feet, "Greater", top)),
                 B=g.op("BooleanAND", A=g.op("Not_PreBool", A=over), B=g.get("Aloft")))
    # (player.level: 0 outside our footprint, as in a visited flat)
    g.ret(Level=g.op("SelectInt", A=-1, B=g.op("SelectInt", A=level, B=0, bPickA=over), bPickA=aloft))

    # #3017: world.unitAt(feet): the visited flat whose rooms the feet are in (VisitUnit.contains: its lowest level's
    # footprint, the feet from 1 m under its floor to 0.3 m under its roof, on its upper storey inside that one's
    # footprint; the stair's own test is left out, the stair is inside both), else -1
    g, p = pp.function(bp, "UnitAt", [("Feet", pp.VEC)], [("Index", pp.INT)])
    fx, fy, fz = split(g, p["Feet"])
    lo, index, done = g.loop(g.get("UnitMin"))
    hi = g.item(g.get("UnitMax"), index)
    up_lo, up_hi = g.item(g.get("UnitUpMin"), index), g.item(g.get("UnitUpMax"), index)
    lx, ly, bottom = split(g, lo)
    hx, hy, roof_top = split(g, hi)
    ux0, uy0, up_floor = split(g, up_lo)
    ux1, uy1, _ = split(g, up_hi)
    def in_rect(x0, x1, y0, y1):
        return g.op("BooleanAND", A=g.op("InRange_FloatFloat", Value=fx, Min=x0, Max=x1, InclusiveMin=False, InclusiveMax=False),
                    B=g.op("InRange_FloatFloat", Value=fy, Min=y0, Max=y1, InclusiveMin=False, InclusiveMax=False))
    height = g.op("BooleanAND", A=num(g, fz, "GreaterEqual", g.op("Subtract_DoubleDouble", A=bottom, B=100)),
                  B=num(g, fz, "LessEqual", g.op("Subtract_DoubleDouble", A=roof_top, B=30)))
    storey = g.op("BooleanOR", A=num(g, fz, "Less", g.op("Subtract_DoubleDouble", A=up_floor, B=30)), B=in_rect(ux0, ux1, uy0, uy1))
    g.branch(g.op("BooleanAND", A=in_rect(lx, hx, ly, hy), B=g.op("BooleanAND", A=height, B=storey)))
    g.ret(Index=index)
    g.fork(done, 900).ret(Index=-1)

    g, p = pp.function(bp, "ThroughSlab", [("A", pp.VEC), ("B", pp.VEC), ("Owner", pp.INT)], [("Through", pp.BOOL)])
    ax, ay, az = split(g, p["A"])
    bx, by, bz = split(g, p["B"])
    face, index, done = g.loop(g.get("Faces"))
    # (#3017: -1 our flat's faces, main.js throughSlab; else a visited flat's, VisitUnit.throughSlab)
    g.branch(g.op("EqualEqual_IntInt", A=g.item(g.get("FaceOwner"), index), B=p["Owner"]))
    sides = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=az, B=face),
                 B=g.op("Subtract_DoubleDouble", A=bz, B=face))
    g.branch(num(g, sides, "Less", 0))
    t = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=face, B=az), B=g.op("Subtract_DoubleDouble", A=bz, B=az))
    x = g.op("Add_DoubleDouble", A=ax, B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=bx, B=ax), B=t))
    y = g.op("Add_DoubleDouble", A=ay, B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=by, B=ay), B=t))
    f0x, f0y, _ = split(g, g.item(g.get("FaceMin"), index))
    f1x, f1y, _ = split(g, g.item(g.get("FaceMax"), index))
    inside = g.op("BooleanAND", A=g.op("InRange_FloatFloat", Value=x, Min=f0x, Max=f1x, InclusiveMin=False, InclusiveMax=False),
                  B=g.op("InRange_FloatFloat", Value=y, Min=f0y, Max=f1y, InclusiveMin=False, InclusiveMax=False))
    g.branch(inside)
    h0x, h0y, _ = split(g, g.item(g.get("HoleMin"), index))
    h1x, h1y, _ = split(g, g.item(g.get("HoleMax"), index))
    in_hole = g.op("BooleanAND", A=g.op("InRange_FloatFloat", Value=x, Min=h0x, Max=h1x, InclusiveMin=False, InclusiveMax=False),
                   B=g.op("InRange_FloatFloat", Value=y, Min=h0y, Max=h1y, InclusiveMin=False, InclusiveMax=False))
    opening = g.op("BooleanAND", A=g.item(g.get("FaceHole"), index), B=in_hole)
    g.branch(g.op("Not_PreBool", A=opening))
    g.ret(Through=True)
    tail = g.fork(done, 900)
    tail.ret(Through=False)

    g, p = pp.function(bp, "BehindWall", [("Eye", pp.VEC), ("Level", pp.INT), ("P", pp.VEC)], [("Behind", pp.BOOL)])
    # #3017: behindWall's first rule: up on the roof, a point of our flat (under UNIT_TOP, inside its footprint) is behind it
    px, py, pz = split(g, p["P"])
    inside = g.op("BooleanAND", A=g.op("InRange_FloatFloat", Value=px, Min=0, Max=100.0 * c["size"]["x"], InclusiveMin=False, InclusiveMax=False),
                  B=g.op("InRange_FloatFloat", Value=py, Min=0, Max=100.0 * c["size"]["z"], InclusiveMin=False, InclusiveMax=False))
    roof = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=p["Level"], B=-1),
                B=g.op("BooleanAND", A=inside, B=num(g, pz, "Less", 100.0 * c["roof"]["unitTop"])))
    g.fork(g.branch(g.op("Not_PreBool", A=roof)), g.y + 300).ret(Behind=True)
    # #3017: in a visited flat (Unit, UnitLevel: UpdateRooms) its own slabs first, then ours, then its walls on that level
    unit = g.get("Unit")
    in_unit = g.op("GreaterEqual_IntInt", A=unit, B=0)
    own = pp.out(g.node_of(ME + "ThroughSlab", A=p["Eye"], B=p["P"], Owner=unit), "Through")
    g.fork(g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=in_unit, B=own))), g.y + 300).ret(Behind=True)
    slab = g.fork(g.branch(g.op("Not_PreBool", A=pp.out(g.node_of(ME + "ThroughSlab", A=p["Eye"], B=p["P"], Owner=-1), "Through"))), 300)
    slab.ret(Behind=True)
    # (the walls' level code: ours 0 / 1 (main.js: Math.max(0, player.level)), a visited flat's 10 + 2 x its index + its level)
    unit_code = g.op("Add_IntInt", A=g.op("Add_IntInt", A=10, B=g.op("Multiply_IntInt", A=2, B=unit)), B=g.get("UnitLevel"))
    code = g.op("SelectInt", A=unit_code, B=g.op("Max", A=p["Level"], B=0), bPickA=in_unit)
    ax, az, _ = split(g, p["Eye"])
    bx, bz, _ = split(g, p["P"])
    a, index, done = g.loop(g.get("WallA"))
    b = g.item(g.get("WallB"), index)
    cx, cz, lv = split(g, a)
    dx, dz, _ = split(g, b)
    g.branch(g.op("EqualEqual_IntInt", A=g.op("FTrunc", A=lv), B=code))
    sub = lambda m, n: g.op("Subtract_DoubleDouble", A=m, B=n)  # noqa: E731
    mul = lambda m, n: g.op("Multiply_DoubleDouble", A=m, B=n)  # noqa: E731
    d = sub(mul(sub(bx, ax), sub(dz, cz)), mul(sub(bz, az), sub(dx, cx)))
    g.branch(num(g, g.op("Abs", A=d), "GreaterEqual", 1e-5))
    t = g.op("Divide_DoubleDouble", A=sub(mul(sub(cx, ax), sub(dz, cz)), mul(sub(cz, az), sub(dx, cx))), B=d)
    w = g.op("Divide_DoubleDouble", A=sub(mul(sub(cx, ax), sub(bz, az)), mul(sub(cz, az), sub(bx, ax))), B=d)
    crosses = g.op("BooleanAND", A=g.op("InRange_FloatFloat", Value=t, Min=0, Max=.98, InclusiveMin=False, InclusiveMax=False),
                   B=g.op("InRange_FloatFloat", Value=w, Min=0, Max=1, InclusiveMin=False, InclusiveMax=False))
    g.branch(crosses)
    g.ret(Behind=True)
    tail = g.fork(done, 1100)
    tail.ret(Behind=False)


# the music -----------------------------------------------------------------------------------------------------------------

def music_graphs(bp, c):
    g, _ = pp.function(bp, "Gain", [], [("Gain", pp.REAL)], pure=True)
    steps = float(c["steps"])
    share = g.op("MultiplyMultiply_FloatFloat", Base=g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("Volume")),
                                                                                    B=steps), Exp=1.5)
    level = g.op("Multiply_DoubleDouble", A=c["masterGain"] * c["gain"], B=share)
    level = g.op("Multiply_DoubleDouble", A=level, B=g.get("Duck"))  # (Sonos.gain: x this.duck)
    g.ret(Gain=g.op("SelectFloat", A=level, B=0, bPickA=g.get("Playing")))

    g, _ = pp.function(bp, "FindSpeakers")
    ident, index, done = g.loop(g.get("SpeakerIds"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=g.pure("KismetStringLibrary:Conv_StringToName", InString=ident),
                   result="OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure(ARR + "Array_Length", TargetArray=found), B=0))
    where = g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=g.item(found, 0)),
                 B=g.op("MakeVector", X=0, Y=0, Z=100.0 * c["panner"]["lift"]))
    g.run(ARR + "Array_Set", TargetArray=g.get("SpeakerAt"), Index=index, Item=where, bSizeToFit=True)

    g, _ = pp.function(bp, "StopVoices")
    voice, index, done = g.loop(g.get("Voices"))
    g.branch(inputs.valid(g, voice))
    g.run("AudioComponent:Stop", target=voice)
    g.run("ActorComponent:K2_DestroyComponent", target=voice)
    tail = g.fork(done, 600)
    tail.run(ARR + "Array_Clear", TargetArray=tail.get("Voices"))

    g, _ = pp.function(bp, "StartTrack")
    g.run(ME + "StopVoices")
    g.run(ME + "FindSpeakers")
    count = g.item(g.get("ChannelCount"), g.get("Channel"))
    # #3017: Composer.startTrack: a recording that cannot be loaded gives the next one; when none of the channel's can,
    # the channel stays quiet with the status line (trackName 'Musiken kunde inte laddas')
    g.set("Unavailable", False)
    local(g, "Found", pp.INT, "-1")
    i, looked = g.count(0, g.op("Subtract_IntInt", A=count, B=1))
    idx = g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("TrackNo"), B=i), B=count)
    g.branch(g.op("Less_IntInt", A=lget(g, "Found"), B=0))
    g.branch(inputs.valid(g, g.item(g.get("Waves"), g.op("Add_IntInt", A=g.item(g.get("ChannelFirst"), g.get("Channel")), B=idx))))
    lset(g, "Found", idx)
    g = g.fork(looked, 1300)
    none = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=lget(g, "Found"), B=0)), g.y + 300)
    none.set("Unavailable", True)
    k = lget(g, "Found")
    g.set("TrackNo", k)
    g.set("Wave", g.op("Add_IntInt", A=g.item(g.get("ChannelFirst"), g.get("Channel")), B=k))
    g.set("TrackStarted", inputs.game_time(g))
    g.set("Starts", g.op("Add_IntInt", A=g.get("Starts"), B=1))
    sound = g.item(g.get("Waves"), g.get("Wave"))
    point, index, done = g.loop(g.get("SpeakerAt"))
    level = g.op("Multiply_DoubleDouble", A=g.pure(ME + "Gain", result="Gain"), B=g.item(g.get("K"), index))
    spawned = g.node_of("GameplayStatics:SpawnSoundAtLocation", Sound=sound, Location=point, VolumeMultiplier=level,
                        PitchMultiplier=1.0, StartTime=0.0, AttenuationSettings=ATTENUATION + "." + ATTENUATION.rsplit("/", 1)[1],
                        bAutoDestroy=False)
    g.run(ARR + "Array_Add", TargetArray=g.get("Voices"), NewItem=pp.out(spawned, "ReturnValue"))

    g, _ = pp.function(bp, "ApplyGains")
    voice, index, done = g.loop(g.get("Voices"))
    g.branch(inputs.valid(g, voice))
    level = g.op("Multiply_DoubleDouble", A=g.pure(ME + "Gain", result="Gain"), B=g.item(g.get("K"), index))
    g.run(ARR + "Array_Set", TargetArray=g.get("Levels"), Index=index, Item=level, bSizeToFit=True)
    g.run("AudioComponent:AdjustVolume", target=voice, AdjustVolumeDuration=g.get("Fade"), AdjustVolumeLevel=level, FadeCurve="Linear")

    g, _ = pp.function(bp, "UpdateRooms")
    g.set("RoomUpdates", g.op("Add_IntInt", A=g.get("RoomUpdates"), B=1))  # (the tests count them)
    eye = inputs.eye(g)
    feet = g.op("Subtract_VectorVector", A=eye, B=g.op("MakeVector", X=0, Y=0, Z=EYE))
    g.set("Unit", pp.out(g.node_of(ME + "UnitAt", Feet=feet), "Index"))
    _, _, fz = split(g, feet)
    _, _, bottom = split(g, g.item(g.get("UnitMin"), g.op("Max", A=g.get("Unit"), B=0)))
    unit_level = g.op("SelectInt", A=1, B=0, bPickA=num(g, fz, "Greater", g.op("Add_DoubleDouble", A=bottom, B=160)))  # (levelAt)
    g.set("UnitLevel", g.op("SelectInt", A=unit_level, B=-1, bPickA=g.op("GreaterEqual_IntInt", A=g.get("Unit"), B=0)))
    g.run(ME + "AwayAloft", Feet=feet)
    g.set("Level", g.pure(ME + "ListenerLevel", result="Level"))
    point, index, done = g.loop(g.get("SpeakerAt"))
    other = g.op("NotEqual_IntInt", A=g.item(g.get("SpeakerLevel"), index), B=g.get("Level"))
    behind = pp.out(g.node_of(ME + "BehindWall", Eye=eye, Level=g.get("Level"), P=point), "Behind")
    k = g.op("Multiply_DoubleDouble", A=g.op("SelectFloat", A=c["floor"], B=1, bPickA=other),
             B=g.op("SelectFloat", A=c["wall"], B=1, bPickA=behind))
    g.run(ARR + "Array_Set", TargetArray=g.get("K"), Index=index, Item=k, bSizeToFit=True)
    tail = g.fork(done, 800)
    tail.run(ME + "ApplyGains")

    g, _ = pp.function(bp, "CountSong")
    # #3017: main.js sonos.onPlay -> bump('songs', 1, ch): the counter (the score's first-time id has no Windows score)
    g.set("Songs", g.op("Add_IntInt", A=g.get("Songs"), B=1))
    found = g.pure("Actor:GetComponentByClass", target=inputs.controller(g), ComponentClass=pp.class_path(STATS))
    stats = pp.cast_component(g, found, STATS)
    g.run(pp.class_path(STATS) + ":Bump", stats, Key=c["counter"], Amount=1)

    g, p = pp.function(bp, "Play", [("Quiet", pp.BOOL)])
    counted = g.fork(g.branch(g.op("Not_PreBool", A=p["Quiet"])), g.y + 300)  # (a restored play: keep.js, no count again)
    g.run(ME + "CountSong")
    merge(g, counted.exec)
    g.set("Playing", True)
    g.set("Plays", g.op("Add_IntInt", A=g.get("Plays"), B=1))
    g.set("TrackNo", 0)
    g.run(ME + "UpdateRooms")
    g.run(ME + "StartTrack")
    g.run(ME + "ApplyGains")
    g.run(ME + "SaveSonos")

    g, _ = pp.function(bp, "Pause")
    g.set("Playing", False)
    g.run(ME + "StopVoices")
    g.run(ME + "SaveSonos")

    g, _ = pp.function(bp, "Toggle")
    off = g.fork(g.branch(g.get("Playing")), 300)
    g.run(ME + "Pause")
    off.run(ME + "Play", Quiet=False)

    g, p = pp.function(bp, "Next", [("Step", pp.INT)])
    n = len(c["channels"])
    g.set("Channel", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("Channel"), B=p["Step"]), B=n), B=n))
    g.set("TrackNo", 0)
    g.run(ME + "SaveSonos")
    g.branch(g.get("Playing"))
    g.run(ME + "StartTrack")
    g.run(ME + "ApplyGains")
    g.run(ME + "CountSong")

    g, p = pp.function(bp, "SetVolume", [("Volume", pp.INT)])
    g.set("Volume", g.op("Clamp", Value=p["Volume"], Min=0, Max=int(c["steps"])))
    g.run(ME + "ApplyGains")
    g.run(ME + "SaveSonos")


def save_graph(bp):
    """src/keep.js sonos: { p, ch, vol } in the profile's save (the shared number map, as bedcare and watering)."""
    g, _ = pp.function(bp, "SaveSonos")
    g.branch(g.get("Restored"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(inputs.valid(g, saved))
    row = g.get("KitchenValues", SAVE, saved)
    g.run(MAP + "Map_Add", TargetMap=row, Key=KEYS["Playing"], Value=g.op("SelectFloat", A=1, B=0, bPickA=g.get("Playing")))
    g.run(MAP + "Map_Add", TargetMap=row, Key=KEYS["Channel"], Value=g.op("Conv_IntToDouble", InInt=g.get("Channel")))
    g.run(MAP + "Map_Add", TargetMap=row, Key=KEYS["Volume"], Value=g.op("Conv_IntToDouble", InInt=g.get("Volume")))
    g.run(LIBRARY + ":WriteSave", Save=saved)


def restore_graph(bp):
    g, _ = pp.function(bp, "RestoreSonos")
    g.set("Restored", True)
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(inputs.valid(g, saved))
    row = g.get("KitchenValues", SAVE, saved)
    found = {}
    for name, key in KEYS.items():
        node = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key)
        found[name] = node
    g.branch(pp.out(found["Channel"], "ReturnValue"))
    g.set("Channel", g.op("Clamp", Value=g.op("FTrunc", A=pp.out(found["Channel"], "Value")), Min=0, Max=99))
    g.set("Volume", g.op("Clamp", Value=g.op("FTrunc", A=pp.out(found["Volume"], "Value")), Min=0, Max=99))
    g.branch(num(g, pp.out(found["Playing"], "Value"), "Greater", .5))
    g.run(ME + "Play", Quiet=True)  # (keep.js: no points again)


def led_duck_graphs(bp, c, turbo, mess, nest):
    """#3017: SetLed() (Sonos.update: sonosLed white while playing, else 0x4a4a4a; the unlit LED's BaseColorFactor, set
    only when it changes) and DuckNow() (main.js setDuck, in the web's order: Kaffeturbo 0.3, the car radio's CarDuck, a
    smart speaker talking near (#2354), the running vacuum within duck.vacuumRadiusCm of a speaker 0.45 (#3218), else 1; a change eases over 0.3 s)."""
    g, _ = pp.function(bp, "SetLed")
    g.branch(g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("LedKnown")),
                  B=g.op("NotEqual_BoolBool", A=g.get("LedOn"), B=g.get("Playing"))))
    g.set("LedKnown", True)
    g.set("LedOn", g.get("Playing"))
    colour = g.op("SelectVector", A=g.get("LedWhite"), B=g.get("LedDim"), bPickA=g.get("LedOn"))
    ident, _, done = g.loop(g.get("LedIds"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=g.pure("KismetStringLibrary:Conv_StringToName", InString=ident),
                   result="OutActors")
    actor, _, _ = g.loop(found)
    mesh = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent")
    typed = g.cast(mesh, ["CastToMeshComponent"], u.MeshComponent.static_class())
    g.run("MeshComponent:SetVectorParameterValueOnMaterials", typed, ParameterName="BaseColorFactor", ParameterValue=colour)
    g.set("LedSets", g.op("Add_IntInt", A=g.get("LedSets"), B=1))

    # VacuumNear(At): src/vacuum.js nearSonos: a speaker's model origin (its actor, where it stands now) within the radius
    g, p = pp.function(bp, "VacuumNear", [("At", pp.VEC)], [("Near", pp.BOOL)])
    ident, _, done = g.loop(g.get("SpeakerIds"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=g.pure("KismetStringLibrary:Conv_StringToName", InString=ident),
                   result="OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure(ARR + "Array_Length", TargetArray=found), B=0))
    far = g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=g.item(found, 0)), V2=p["At"])
    g.branch(num(g, far, "Less", float(c["duck"]["vacuumRadiusCm"])))
    g.ret(Near=True)
    g.fork(done, 600).ret(Near=False)

    g, _ = pp.function(bp, "DuckNow")
    g.set("VacuumClose", False)
    if mess:
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=mess.get_path_name())
        none = g.branch(inputs.valid(g, found))
        typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), mess)
        vacuum = g.get("Vacuum", pp.class_path(MESS), typed)
        off = g.branch(g.op("BooleanAND", A=g.get("Running", pp.class_path(MESS), typed), B=inputs.valid(g, vacuum)))
        g.set("VacuumClose", pp.out(g.node_of(ME + "VacuumNear", At=g.pure("Actor:K2_GetActorLocation", target=vacuum)), "Near"))
        merge(g, none, off)
    # (#2354: main.js nests.talkingNear(camera): a talking smart speaker within NEST.near of the eye)
    g.set("NestClose", False)
    if nest:
        found = g.pure("GameplayStatics:GetAllActorsOfClass", ActorClass=nest.get_path_name(), result="OutActors")
        speaker, _, done = g.loop(found)
        typed = g.cast(speaker, ["CastToActor"], u.Actor.static_class(), nest)
        g.branch(g.get("Talking", pp.class_path(NEST), typed))
        # (FaceAt follows nothing: the actor is attached to the speaker's own, so its location is the speaker's)
        far = g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=typed), V2=inputs.eye(g))
        g.branch(num(g, far, "Less", float(c["duck"]["nestRadiusCm"])))
        g.set("NestClose", True)
        g = g.fork(done, g.y + 700)
    # (#3229: CarDuck is 0.3 while one sits in the car with its radio on, build_car_radio.py; else 1)
    below = g.op("SelectFloat", A=c["duck"]["vacuum"], B=1.0, bPickA=g.get("VacuumClose"))
    below = g.op("SelectFloat", A=c["duck"]["nest"], B=below, bPickA=g.get("NestClose"))
    want = g.op("SelectFloat", A=g.get("CarDuck"), B=below, bPickA=num(g, g.get("CarDuck"), "Less", 1))
    g.set("DuckTarget", want)
    if turbo:
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=turbo.get_path_name())
        on = g.branch(inputs.valid(g, found))
        typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), turbo)
        active = g.get("Active", pp.class_path(TURBO), typed)
        g.set("DuckTarget", g.op("SelectFloat", A=c["duck"]["turbo"], B=g.get("DuckTarget"), bPickA=active))
        merge(g, on)
    g.branch(num(g, g.op("Abs", A=g.op("Subtract_DoubleDouble", A=g.get("DuckTarget"), B=g.get("Duck"))), "Greater", 1e-6))
    g.set("Duck", g.get("DuckTarget"))
    g.set("Fade", c["duck"]["ease"])
    g.run(ME + "ApplyGains")
    g.set("Fade", EASE)

    # DiscoMusic(): the smart speakers' disco (#2354, src/lightmodes.js startDisco / stopDisco) asks through its keeper's
    # MusicAsk: 1 plays its channel if the music is quiet (and remembers the channel before), 2 pauses and puts that channel
    # back while the music is still the disco's (no play or channel change since: Songs unchanged, the web's Sonos.rev)
    g, _ = pp.function(bp, "DiscoMusic")
    if nest:
        N = pp.class_path(NEST)
        found = g.pure("GameplayStatics:GetAllActorsOfClass", ActorClass=nest.get_path_name(), result="OutActors")
        speaker, _, _ = g.loop(found)
        typed = g.cast(speaker, ["CastToActor"], u.Actor.static_class(), nest)
        g.branch(g.get("IsHub", N, typed))
        stop = g.fork(g.branch(g.op("EqualEqual_IntInt", A=g.get("MusicAsk", N, typed), B=1)), g.y + 500)
        g.set("MusicAsk", 0, N, typed)
        g.branch(g.op("Not_PreBool", A=g.get("Playing")))
        g.set("MusicWas", g.get("Channel"), N, typed)
        g.set("Channel", g.get("DiscoChannel", N, typed))
        g.run(ME + "Play", Quiet=False)
        g.set("MusicSongs", g.get("Songs"), N, typed)
        g.set("MusicOurs", True, N, typed)
        stop.branch(stop.op("EqualEqual_IntInt", A=stop.get("MusicAsk", N, typed), B=2))
        stop.set("MusicAsk", 0, N, typed)
        ours = stop.op("BooleanAND", A=stop.get("MusicOurs", N, typed), B=stop.get("Playing"))
        same = stop.op("EqualEqual_IntInt", A=stop.get("Songs"), B=stop.get("MusicSongs", N, typed))
        mine = stop.fork(stop.branch(stop.op("BooleanAND", A=ours, B=same)), stop.y + 300)
        mine.set("MusicOurs", False, N, typed)
        stop.set("MusicOurs", False, N, typed)
        stop.run(ME + "Pause")
        stop.set("Channel", stop.get("MusicWas", N, typed))
        stop.set("TrackNo", 0)
        stop.run(ME + "SaveSonos")


# input, panel and frame ------------------------------------------------------------------------------------------------------

def panel_graphs(bp, c, texts):
    g, _ = pp.function(bp, "AimSpeaker", [], [("Index", pp.INT)])
    g.set("BestIndex", -1)
    if not g.g.add_local_variable("Ignore", pp.array(inputs.ACTOR), ""):
        raise RuntimeError("Could not add the speaker trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run(ARR + "Array_Add", TargetArray=ignored, NewItem=inputs.pawn(g))
    # #3018: the speaker the view ray meets, as the web's raycast. Its box (build_level) also stops the use ray, so one E
    # does not work the blind behind the speaker as well.
    eye = inputs.eye(g)
    end = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorVector", A=inputs.forward(g),
                                                        B=g.op("MakeVector", X=REACH, Y=REACH, Z=REACH)))
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=eye, End=end, TraceChannel="TraceTypeQuery1",
                      bTraceComplex=False, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    hit = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(trace, "OutHit"), pp.inp(hit, "Hit"))
    tag, index, done = g.loop(g.get("SpeakerTags"))
    g.branch(inputs.valid(g, pp.out(hit, "HitActor")))
    g.branch(g.pure("Actor:ActorHasTag", target=pp.out(hit, "HitActor"), Tag=tag))
    g.set("BestIndex", index)
    tail = g.fork(done, 900)
    tail.ret(Index=tail.get("BestIndex"))

    g, _ = pp.function(bp, "OpenPanel")
    g.set("Open", True)
    g.set("SwitchedAt", inputs.game_time(g))
    pc = inputs.controller(g)
    g.run("Controller:SetIgnoreMoveInput", pc, bNewMoveInput=True)
    move = g.get("CharacterMovement", CHARACTER, inputs.pawn(g))
    g.run("MovementComponent:StopMovementImmediately", move)
    g.set("SavedJump", g.get("JumpZVelocity", MOVE, move))
    g.set("JumpZVelocity", 0, MOVE, move)

    g, _ = pp.function(bp, "ClosePanel")
    g.branch(g.get("Open"))
    g.set("Open", False)
    g.set("SwitchedAt", inputs.game_time(g))
    g.run("Controller:SetIgnoreMoveInput", inputs.controller(g), bNewMoveInput=False)
    g.set("JumpZVelocity", g.get("SavedJump"), MOVE, g.get("CharacterMovement", CHARACTER, inputs.pawn(g)))

    g, _ = pp.function(bp, "PanelKeys")
    pad = pad_input.PAD
    actions = ((("A", "Left", pad["Left"]), ME + "Next", {"Step": -1}), (("D", "Right", pad["Right"]), ME + "Next", {"Step": 1}),
               (("W", "Up", pad["Up"]), ME + "SetVolume", "up"), (("S", "Down", pad["Down"]), ME + "SetVolume", "down"),
               (("SpaceBar", pad["SpaceBar"]), ME + "Toggle", {}))
    for keys, method, args in actions:
        skip = g.fork(g.branch(pressed(g, keys)), g.y + 300)
        if args == "up" or args == "down":
            args = {"Volume": g.op("Add_IntInt", A=g.get("Volume"), B=1 if args == "up" else -1)}
        g.run(method, **args)
        merge(g, skip.exec)
    settled = num(g, g.op("Subtract_DoubleDouble", A=inputs.game_time(g), B=g.get("SwitchedAt")), "Greater", SETTLE)
    g.branch(g.op("BooleanAND", A=pressed(g, ("E", pad["E"])), B=settled))
    g.run(ME + "ClosePanel")

    g, p = pp.function(bp, "Refresh", [("Aimed", pp.INT)])
    board = g.get("Board")
    once = g.fork(g.branch(inputs.valid(g, board)), 700)
    widget = once.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(WIDGET))
    pp.feed(widget, "OwningPlayer", inputs.controller(once))
    once.step(widget)
    once.set("Board", pp.out(widget, "ReturnValue"))
    once.run(UMG + "UserWidget:AddToViewport", once.get("Board"), ZOrder=1)
    merge(g, once.exec)
    g.branch(inputs.valid(g, g.get("Board")))
    show = g.op("BooleanOR", A=g.get("Open"), B=g.op("GreaterEqual_IntInt", A=p["Aimed"], B=0))
    hide = g.fork(g.branch(show), g.y + 300)
    hide.run(UMG + "Widget:SetVisibility", hide.get("Board"), InVisibility="Collapsed")
    hide.set("Line", "")
    g.run(UMG + "Widget:SetVisibility", g.get("Board"), InVisibility="HitTestInvisible")
    use = pad_input.words(g, ME, " · E", " · X")
    aim = g.pure("KismetStringLibrary:Concat_StrStr", A=g.op("SelectString", A=texts["steer"], B=texts["play"], bPickA=g.get("Playing")), B=use)
    name = g.item(g.get("ChannelNames"), g.get("Channel"))
    title = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A=name, B="  ·  "),
                   B=g.op("SelectString", A="spelar", B="pausad", bPickA=g.get("Playing")))
    wave = g.get("Wave")
    track = g.pure("KismetStringLibrary:Concat_StrStr", A=texts["now"],
                   B=g.pure("KismetStringLibrary:Concat_StrStr", A=g.item(g.get("Titles"), wave),
                            B=g.pure("KismetStringLibrary:Concat_StrStr", A=" – ", B=g.item(g.get("Artists"), wave))))
    # #3017: trackName: a channel that cannot be loaded says so ('Spelas nu: Musiken kunde inte laddas', as render)
    track = g.op("SelectString", A=g.pure("KismetStringLibrary:Concat_StrStr", A=texts["now"], B=texts["failed"]), B=track,
                 bPickA=g.get("Unavailable"))
    track = g.op("SelectString", A=track, B="", bPickA=g.get("Playing"))
    volume = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr",
                    A="Volym ", B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.get("Volume"))),
                    B=f" av {c['steps']}")
    help_line = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A=volume, B="\n"),
                       B=pad_input.words(g, ME, texts["help"], texts["helpPad"]))
    title = g.op("SelectString", A=title, B=aim, bPickA=g.get("Open"))
    percent = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("Volume")), B=float(c["steps"]))
    key = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A=title, B=track),
                 B=g.pure("KismetStringLibrary:Concat_StrStr", A=help_line, B=g.pure("KismetStringLibrary:Conv_BoolToString", InBool=g.get("Open"))))
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=key, B=g.get("Line")))
    g.set("Line", key)
    g.run(pp.class_path(WIDGET) + ":ShowSonos", g.get("Board"), Title=title, Track=track, Percent=percent, Help=help_line,
          Panel=g.get("Open"))


REST = "/Game/Lunden/Player/BPC_LundenRest"


def rest_guard_graph(bp):
    """GuardRest(Quiet): while the panel is open or a speaker is aimed at, the player's rest picks no seat. E also reaches
    BPC_LundenRest.Use through the controller's one use dispatcher (#2917), and the sofa beside the lamp speaker would
    take the press that opens or closes the panel; on the web the focused speaker owns E (main.js use)."""
    g, p = pp.function(bp, "GuardRest", [("Quiet", pp.BOOL)])
    g.branch(inputs.valid(g, inputs.pawn(g)))  # (none at the end of play)
    found = g.pure("Actor:GetComponentByClass", target=inputs.pawn(g), ComponentClass=pp.class_path(REST))
    rest = pp.cast_component(g, found, REST)
    loud = g.fork(g.branch(p["Quiet"]), 400)
    g.branch(num(g, g.get("SavedPick"), "Less", 0))
    g.set("SavedPick", g.get("PickRadius", pp.class_path(REST), rest))
    g.set("PickRadius", 0.0, pp.class_path(REST), rest)
    loud.branch(num(loud, loud.get("SavedPick"), "GreaterEqual", 0))
    loud.set("PickRadius", loud.get("SavedPick"), pp.class_path(REST), rest)
    loud.set("SavedPick", -1.0)


def tick_graph(bp):
    g, p = pp.function(bp, "TickSonos", [("DeltaSeconds", pp.REAL)])
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    g.branch(g.pure("Pawn:IsLocallyControlled", target=who))
    restore = g.fork(g.branch(g.get("Restored")), 300)
    restore.run(ME + "RestoreSonos")
    merge(g, restore.exec)
    g.run(ME + "SetLed")
    g.run(ME + "DiscoMusic")  # #2354
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    rooms = g.fork(pp.out(seq, "then_1"), 1200)
    # then_0: the panel's keys, or E on a speaker; then the panel / aim line
    panel = g.fork(g.branch(g.op("Not_PreBool", A=g.get("Open"))), 600)
    panel.run(ME + "GuardRest", Quiet=True)
    panel.run(ME + "PanelKeys")
    panel.run(ME + "Refresh", Aimed=-1)
    aimed = pp.out(g.node_of(ME + "AimSpeaker"), "Index")
    allowed = pp.out(g.node_of(ME + "InputAllowed", CheckHandUse=False), "Allowed")
    target = g.op("SelectInt", A=aimed, B=-1, bPickA=allowed)
    g.set("Aimed", target)
    g.run(ME + "GuardRest", Quiet=g.op("GreaterEqual_IntInt", A=g.get("Aimed"), B=0))
    g.run(ME + "Refresh", Aimed=g.get("Aimed"))
    settled = num(g, g.op("Subtract_DoubleDouble", A=inputs.game_time(g), B=g.get("SwitchedAt")), "Greater", SETTLE)
    use = g.op("BooleanAND", A=g.op("BooleanAND", A=pressed(g, ("E", pad_input.PAD["E"])), B=settled),
               B=g.op("GreaterEqual_IntInt", A=g.get("Aimed"), B=0))
    g.branch(use)
    playing = g.fork(g.branch(g.op("Not_PreBool", A=g.get("Playing"))), g.y + 300)
    g.run(ME + "Play", Quiet=False)
    merge(g, playing.exec)
    g.run(ME + "OpenPanel")
    g.run(ME + "Refresh", Aimed=-1)
    # then_1: the rooms a tenth of a second at a time; a finished recording gives the next
    r = rooms
    r.branch(r.get("Playing"))
    now = inputs.game_time(r)
    r.branch(num(r, now, "GreaterEqual", r.get("NextRoom")))
    r.set("NextRoom", r.op("Add_DoubleDouble", A=now, B=ROOM_STEP))
    r.run(ME + "DuckNow")
    r.run(ME + "UpdateRooms")
    r.branch(r.op("Greater_IntInt", A=r.pure(ARR + "Array_Length", TargetArray=r.get("Voices")), B=0))
    # (by the recording's own length: a far, quiet voice can be virtual and then says it is not playing)
    length = r.item(r.get("Durations"), r.get("Wave"))
    r.branch(num(r, r.op("Subtract_DoubleDouble", A=now, B=r.get("TrackStarted")), "GreaterEqual", length))
    r.set("TrackNo", r.op("Add_IntInt", A=r.get("TrackNo"), B=1))
    r.run(ME + "StartTrack")
    r.run(ME + "ApplyGains")


def build_blueprint(c, waves, measurements, board, leds):
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in METHODS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    items = {i["webId"]: i for i in measurements["furnishing"]["items"]}
    speakers = [items[s["webId"]] for s in c["speakers"]]
    first, counts = [], []
    for channel in c["channels"]:
        first.append(sum(counts))
        counts.append(len(channel["tracks"]))
    tracks = [t for channel in c["channels"] for t in channel["tracks"]]
    # the slabs' faces: our flat's (owner -1: its footprint, the stair hole + 5 cm, main.js throughSlab) and each visited
    # flat's (its owner index: each level's own footprint, the upper level's hole on the lower level's faces)
    faces = {"Faces": [], "FaceHole": [], "FaceOwner": [], "FaceMin": [], "FaceMax": [], "HoleMin": [], "HoleMax": []}
    def face(y, owner, rect, hole, margin):
        faces["Faces"].append(100.0 * y)
        faces["FaceOwner"].append(owner)
        faces["FaceMin"].append(u.Vector(100 * rect["x0"], 100 * rect["z0"], 0))
        faces["FaceMax"].append(u.Vector(100 * rect["x1"], 100 * rect["z1"], 0))
        faces["FaceHole"].append(hole is not None)
        h = hole or {"x0": 0, "x1": 0, "z0": 0, "z1": 0}
        faces["HoleMin"].append(u.Vector(100 * h["x0"] - margin, 100 * h["z0"] - margin, 0))
        faces["HoleMax"].append(u.Vector(100 * h["x1"] + margin, 100 * h["z1"] + margin, 0))
    ours = {"x0": 0, "x1": c["size"]["x"], "z0": 0, "z1": c["size"]["z"]}
    for i, level in enumerate(c["levels"]):
        for y in (level["floor"] + level["ceiling"], level["top"]):
            face(y, -1, ours, c["stairHole"] if i == 0 else None, 5)
    units = {"UnitMin": [], "UnitMax": [], "UnitUpMin": [], "UnitUpMax": []}
    codes = [(li, segs) for li, segs in enumerate(c["walls"])]
    for ui, unit in enumerate(c["units"]):
        levels = unit["levels"]
        for i, level in enumerate(levels):
            for y in (level["floor"] + level["ceiling"], level["top"]):
                face(y, ui, level["rect"], unit["hole"] if i == 0 else None, 0)
        r0, r1 = levels[0]["rect"], levels[-1]["rect"]
        units["UnitMin"].append(u.Vector(100 * r0["x0"], 100 * r0["z0"], 100 * levels[0]["floor"]))
        units["UnitMax"].append(u.Vector(100 * r0["x1"], 100 * r0["z1"], 100 * levels[-1]["top"]))
        units["UnitUpMin"].append(u.Vector(100 * r1["x0"], 100 * r1["z0"], 100 * levels[1]["floor"] if len(levels) > 1 else 1e9))
        units["UnitUpMax"].append(u.Vector(100 * r1["x1"], 100 * r1["z1"], 0))
        codes += [(10 + 2 * ui + li, segs) for li, segs in enumerate(unit["walls"])]
    # (each wall's z: its level code, BehindWall)
    wall_a = [u.Vector(100 * s[0], 100 * s[1], code) for code, segs in codes for s in segs]
    wall_b = [u.Vector(100 * s[2], 100 * s[3], code) for code, segs in codes for s in segs]
    lift = 100.0 * c["panner"]["lift"]
    defaults = {
        "Waves": waves, "Durations": [float(w.get_editor_property("duration")) for w in waves], "Titles": [t["title"] for t in tracks], "Artists": [t["artist"] for t in tracks],
        "ChannelNames": [ch["name"] for ch in c["channels"]], "ChannelFirst": first, "ChannelCount": counts,
        "SpeakerIds": [s["id"] for s in speakers], "SpeakerLevel": [s["level"] for s in speakers],
        "SpeakerAt": [u.Vector(*s["unreal"]["location"]) + u.Vector(0, 0, lift) for s in speakers],
        "SpeakerTags": [u.Name(f"{BODY}{i}") for i in range(len(speakers))],
        "K": [1.0] * len(speakers), "Levels": [0.0] * len(speakers),
        **faces, **units, "WallA": wall_a, "WallB": wall_b, "Unit": -1, "UnitLevel": -1,
        "Volume": int(c["start"]), "Channel": 0, "SwitchedAt": -1e9, "Aimed": -1, "Held": [False] * len(EDGES), "SavedPick": -1.0,
        "LedIds": leds, "LedWhite": u.Vector(*(srgb(c["led"]["on"] >> s_ & 255) for s_ in (16, 8, 0))),
        "LedDim": u.Vector(*(srgb(c["led"]["off"] >> s_ & 255) for s_ in (16, 8, 0))), "Duck": 1.0, "DuckTarget": 1.0, "CarDuck": 1.0, "Fade": EASE,
    }
    kinds = {"Waves": pp.array(pp.BP.get_object_reference_type(u.SoundBase.static_class())), "Titles": pp.array(pp.STRING), "Durations": pp.array(pp.REAL),
             "Artists": pp.array(pp.STRING), "ChannelNames": pp.array(pp.STRING), "ChannelFirst": pp.array(pp.INT),
             "ChannelCount": pp.array(pp.INT), "SpeakerIds": pp.array(pp.STRING), "SpeakerLevel": pp.array(pp.INT),
             "SpeakerAt": pp.array(pp.VEC), "K": pp.array(pp.REAL), "Levels": pp.array(pp.REAL), "Faces": pp.array(pp.REAL),
             "FaceHole": pp.array(pp.BOOL), "WallA": pp.array(pp.VEC), "WallB": pp.array(pp.VEC),
             "FaceOwner": pp.array(pp.INT), "FaceMin": pp.array(pp.VEC), "FaceMax": pp.array(pp.VEC), "HoleMin": pp.array(pp.VEC),
             "HoleMax": pp.array(pp.VEC), "UnitMin": pp.array(pp.VEC), "UnitMax": pp.array(pp.VEC), "UnitUpMin": pp.array(pp.VEC),
             "UnitUpMax": pp.array(pp.VEC), "Unit": pp.INT, "UnitLevel": pp.INT, "VacuumClose": pp.BOOL, "NestClose": pp.BOOL,
             "Ground": pp.array(pp.BP.get_object_reference_type(u.PrimitiveComponent.static_class())), "GroundCm": pp.REAL,
             "GroundHit": pp.BOOL, "Aloft": pp.BOOL,
             "Voices": pp.array(pp.BP.get_object_reference_type(u.AudioComponent.static_class())),
             "Playing": pp.BOOL, "Channel": pp.INT, "Volume": pp.INT, "TrackNo": pp.INT, "Wave": pp.INT, "Level": pp.INT,
             "Plays": pp.INT, "Open": pp.BOOL, "Restored": pp.BOOL, "Ordered": pp.BOOL, "Aimed": pp.INT,
             "SwitchedAt": pp.REAL, "TrackStarted": pp.REAL, "NextRoom": pp.REAL, "SavedJump": pp.REAL,
             "BestIndex": pp.INT, "SpeakerTags": pp.array(pp.NAME), "Line": pp.STRING, "Held": pp.array(pp.BOOL), "RoomUpdates": pp.INT, "Starts": pp.INT, "SavedPick": pp.REAL,
             "Board": pp.BP.get_object_reference_type(board),
             "LedIds": pp.array(pp.STRING), "LedWhite": pp.VEC, "LedDim": pp.VEC, "LedKnown": pp.BOOL, "LedOn": pp.BOOL,
             "LedSets": pp.INT, "Duck": pp.REAL, "CarDuck": pp.REAL, "DuckTarget": pp.REAL, "Fade": pp.REAL, "Songs": pp.INT, "Unavailable": pp.BOOL}
    pp.variables(bp, kinds)
    for name in ("Playing", "Channel", "Volume", "TrackNo", "Wave", "Level", "Plays", "Open", "K", "Levels", "Voices",
                 "SpeakerAt", "SpeakerTags", "Line", "Aimed", "RoomUpdates", "Starts", "NextRoom", "TrackStarted",
                 "Waves", "Duck", "CarDuck", "Songs", "Unavailable", "LedOn", "LedSets", "LedIds", "Unit", "UnitLevel",
                 "VacuumClose", "NestClose", "DuckTarget", "Aloft", "GroundCm", "GroundHit"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)  # (the PIE test reads the state)
    texts = dict(c["texts"])
    texts["helpPad"] = "Spak vänster/höger byter kanal · upp/ned volym · A spelar/pausar · X stänger (musiken spelar vidare)"
    pad_input.add_pad_active(bp)
    edge_graph(bp)
    inputs.input_allowed(bp)
    room_graphs(bp, c)
    save_graph(bp)
    music_graphs(bp, c)
    restore_graph(bp)
    led_duck_graphs(bp, c, u.load_class(None, pp.class_path(TURBO)), u.load_class(None, pp.class_path(MESS)),
                    u.load_class(None, pp.class_path(NEST)))
    panel_graphs(bp, c, texts)
    rest_guard_graph(bp)
    tick_graph(bp)
    g = pp.events(bp)
    tick_event = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    play = g.fork(pp.out(seq, "then_1"), 800)
    # once there is a player controller: it reads its keys before this actor's frame (as build_outdoor_gym.py)
    g.branch(g.op("Not_PreBool", A=g.get("Ordered")))
    g.branch(inputs.valid(g, inputs.controller(g)))
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=inputs.controller(g))
    g.set("Ordered", True)
    play.run(ME + "TickSonos", DeltaSeconds=pp.out(tick_event, "DeltaSeconds"))
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 1100)
    g.run(ME + "StopVoices")
    g.run(ME + "GuardRest", Quiet=False)
    g.branch(inputs.valid(g, g.get("Board")))
    g.run(UMG + "Widget:RemoveFromParent", g.get("Board"))
    pp.compiled(bp)
    default = u.get_default_object(bp.generated_class())
    for name, value in defaults.items():
        default.set_editor_property(name, value)
    save(bp)
    return bp.generated_class()


def build_level(cls, boxes):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if pp.ASSETS.does_asset_exist(LEVEL):
        world = maps.load_map(LEVEL)
        for old in actors.get_all_level_actors():
            if (old.actor_has_tag(TAG) or old.actor_has_tag(BODY)) and not actors.destroy_actor(old):
                raise RuntimeError("Could not replace the previous Sonos actor")
    else:
        world = maps.new_blank_map(False)
    sonos = actors.spawn_actor_from_class(cls, u.Vector(450, 600, 150))
    sonos.set_actor_label("L1007 SYMFONISK music")
    sonos.tags = [u.Name(TAG)]
    for i, (foot, (w, h, d)) in enumerate(boxes):
        body = visibility_pick(actors, None, f"SYMFONISK {i}", f"{BODY}{i}", (foot + u.Vector(0, 0, 50 * h)).to_tuple(),
                               [50 * side + AIM_MARGIN for side in (w, d, h)], None)
        body.tags = [u.Name(f"{BODY}{i}"), u.Name(BODY)]
    if not world or not maps.save_map(world, LEVEL):
        raise RuntimeError(f"Could not save {LEVEL}")


def packages():
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(DISK.iterdir()) if path.suffix in (".uasset", ".umap")} if DISK.is_dir() else {}


def led_ids(glb, speakers):
    """The node ids of the speakers' LED spheres in the export: a speaker's own primitives (`<id>__<n>`) with the LED's
    material (src/furniture.js sonosLed); one per speaker."""
    data = glb.read_bytes()
    size = int.from_bytes(data[12:16], "little")
    doc = json.loads(data[20:20 + size])
    material = [i for i, m in enumerate(doc["materials"]) if m.get("name") == LED_MATERIAL]
    if len(material) != 1:
        raise RuntimeError(f"{glb.name} has no single {LED_MATERIAL}")
    found = []
    for node in doc["nodes"]:
        name = node.get("name", "")
        if "mesh" in node and any(name.startswith(s + "__") for s in speakers) and \
                any(p.get("material") == material[0] for p in doc["meshes"][node["mesh"]]["primitives"]):
            found.append(name)
    if len(found) != len(speakers):
        raise RuntimeError(f"Expected one status light per speaker, found {found}")
    return sorted(found)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements_file = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    measurements = json.loads(measurements_file.read_text(encoding="utf-8"))
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    items = {i["webId"]: i for i in measurements["furnishing"]["items"]}
    missing = [s["webId"] for s in contract["speakers"] if s["webId"] not in items]
    if missing:
        raise RuntimeError(f"The export has no speakers {missing}")
    digest_ = hashlib.sha256(CONTRACT.read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    digest_.update(json.dumps([items[s["webId"]] for s in contract["speakers"]], sort_keys=True).encode())
    for module in (__file__, inputs.__file__, pp.__file__, pad_input.__file__):
        digest_.update(Path(module).read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    for channel in contract["channels"]:
        for track in channel["tracks"]:
            digest_.update(digest(REPO / track["files"][0]).encode())
    # #3017: the speakers' status lights, the LED primitives of l1007.glb under each speaker's node
    leds = led_ids(PROJECT / "Import/l1007.glb", [items[s["webId"]]["id"] for s in contract["speakers"]])
    digest_.update(json.dumps(leds).encode())
    digest_.update(str(bool(u.load_class(None, pp.class_path(TURBO)))).encode())
    digest_.update(str(bool(u.load_class(None, pp.class_path(MESS)))).encode())
    digest_.update(str(bool(u.load_class(None, pp.class_path(NEST)))).encode())
    signature = digest_.hexdigest()
    state = json.loads(STAMP.read_text(encoding="utf-8")) if STAMP.is_file() else {}
    exact = state.get("signature") == signature and state.get("files") == packages()
    if "--check" in argv:
        if not exact:
            raise RuntimeError("The Sonos music is missing or stale: run build_sonos.py")
    elif "--force" in argv or not exact:
        waves = import_waves(contract)
        attenuation(contract)
        board = make_panel()
        cls = build_blueprint(contract, waves, measurements, board, leds)
        build_level(cls, [(u.Vector(*items[s["webId"]]["unreal"]["location"]), s["size"]) for s in contract["speakers"]])
        STAMP.write_text(json.dumps({"signature": signature, "files": packages()}, indent=1) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_SONOS_OK {signature[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
