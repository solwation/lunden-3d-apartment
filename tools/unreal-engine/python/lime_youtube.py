"""#3221: YouTube on the shared computers, in BP_LundenLime (build_clubhouse_blocks.py; the home computers, Olofs dator
and the clubhouse's four stations).

On the web the computer's YouTube app is the same film player as the home TVs' (src/computerhub.js: one
src/cinemaplayer.js CinemaPlayer per COMPUTER_MEDIA station, place 'datorskärmen'): the controller searches and picks a
film (`select`, which also makes YouTube the computer's app in cloudflare/cinema.js RoomCinema), and every player in the
computer's room sees it on the monitor. The launcher (unreal/Launcher/SharedComputers.cs) adds the film to the computer's
row: `pc screen q owner power app name video playing position`. Here, as for the home TVs (tv_shared.py, tv_chooser.py):
  * in control (the session's start page), 4 / the pad's Y chooses YouTube; once the room shows YouTube it opens the BIO's
    film dialog (WBP_LundenCinema) titled with the computer's name, whose search, pick, Spela / Pausa / 10 s / Stäng av
    and "Titta i webbläsaren" (#3222) work as on a home TV; closing it lets control go;
  * the room's film covers the monitor for everybody in the room: its picture from the launcher's CinemaBridge, its
    title, playing or paused at the room's time position and who controls (the picture, not the moving film: #3020);
  * a film that cannot be shown says the web's YouTube error.
Without the room the key does nothing (the web's computers need the room for every app but the local game).
"""

import unreal as u

import player_parts as pp
import build_network as net
import tv_chooser
import tv_shared
from build_network_peers import local_value, string_eq

S, SYS = "KismetStringLibrary:", "KismetSystemLibrary:"
RENDER, CANVAS = "KismetRenderingLibrary:", "Canvas:"
PLACE = "datorskärmen"                     # ComputerHub: new CinemaPlayer(..., { place: 'datorskärmen' })
LOADING = "Laddar filmen …"                # (cinemasurface.js loading: the web's dark screen while the film loads)
KEY = ("4 · YouTube · välj film", "Y · YouTube · välj film")
PAD_KEY = "Gamepad_FaceButton_Top"         # Y: free while one sits at a computer (pad_input: X is E, A the space bar)
REDRAW_SECONDS = 1.0                       # the time on the monitor moves on once a second
THUMB = (16, 9)                            # the CinemaBridge picture (YouTube's mqdefault, 320 x 180)
FUNCTIONS = ("FilmPosition", "DrawFilm", "RefreshScreen", "FilmApply", "PickTube", "TubeTick", "TubeBegin")


def variables():
    texture = pp.BP.get_object_reference_type(u.Texture2D.static_class())
    table = pp.BP.get_object_reference_type(u.Object.static_class())
    return {"RoomVideo": pp.STRING, "RoomPlaying": pp.BOOL, "RoomPosition": pp.REAL, "RoomAt": pp.REAL,
            "Bridge": pp.STRING, "TableId": pp.NAME, "TableAsset": table, "Pending": pp.BOOL,
            "FilmPending": pp.STRING, "FilmDeadline": pp.REAL, "FilmNextPoll": pp.REAL, "FilmState": pp.INT,
            "FilmWords": pp.STRING, "FilmTitle": pp.STRING, "Thumb": texture, "OpenTube": pp.BOOL, "FilmDrawnAt": pp.REAL,
            **tv_chooser.variables()}


EDITABLE = ("RoomVideo", "FilmState", "Bridge", "TableId", "TableAsset", "OpenTube") + tv_chooser.EDITABLE


def _owner(g, value):
    return g.op("EqualEqual_IntInt", A=g.get("RoomOwner"), B=value)


def _side(g):
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 450)


def _youtube(g):
    return string_eq(g, g.get("RoomApp"), "youtube")


def draw_graphs(bp, w, h, text, rectangle, color):
    """FilmPosition and DrawFilm(Canvas): installed before the monitor's DrawMonitor (clubhouse_blocks_screen) calls it."""
    g, _ = pp.function(bp, "FilmPosition", [], [("Position", pp.REAL)], pure=True)
    since = g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("RoomAt"))
    moved = g.op("SelectFloat", A=since, B=0, bPickA=g.get("RoomPlaying"))
    g.ret(Position=g.op("FMin", A=g.op("Add_DoubleDouble", A=g.get("RoomPosition"), B=moved), B=tv_chooser.MAX_POSITION))

    me = pp.class_path(bp.get_path_name().split(".")[0]) + ":"
    g, p = pp.function(bp, "DrawFilm", [("Canvas", pp.BP.get_object_reference_type(u.Canvas))])
    canvas = p["Canvas"]
    g.set("FilmDrawnAt", g.pure("GameplayStatics:GetTimeSeconds"))
    th = round(w * THUMB[1] / THUMB[0])
    shown = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("FilmState"), B=1),
                 B=g.pure(SYS + "IsValid", Object=g.get("Thumb")))
    words = g.fork(g.branch(shown), g.y + 600)
    # the film's picture over the whole width (YouTube's 16:9), centred on the monitor
    g.run(CANVAS + "K2_DrawTexture", canvas, RenderTexture=g.get("Thumb"), ScreenPosition=f"(X=0,Y={round((h - th) / 2)})",
          ScreenSize=f"(X={w},Y={th})", CoordinatePosition="(X=0,Y=0)", CoordinateSize="(X=1,Y=1)",
          RenderColor="(R=1,G=1,B=1,A=1)")
    band = round(h * .7)
    rectangle(g, canvas, 0, band, w, h - band, "(R=0,G=0,B=0,A=0.78)")
    position = local_value(g, "FilmAt", pp.REAL, g.pure(me + "FilmPosition", result="Position"))
    who = g.op("SelectString", A=net.join(g, [" · ", g.get("RoomName"), " styr"]), B="", bPickA=_owner(g, 2))
    state = g.op("SelectString", A="Spelar ", B="Pausad ", bPickA=g.get("RoomPlaying"))
    text(g, canvas, g.get("FilmTitle"), round(w * .04), band + round(h * .04), 1.7)
    text(g, canvas, net.join(g, [state, tv_shared.clock(g, position), who]), round(w * .04), band + round(h * .16), 1.6, 0xB8C6DA)
    # not (yet) shown: loading, or why it cannot be shown (the web's YouTube error)
    failed = words.op("EqualEqual_IntInt", A=words.get("FilmState"), B=2)
    said = words.op("SelectString", A=words.get("FilmWords"), B=LOADING, bPickA=failed)
    text(words, canvas, "YOUTUBE", round(w * .1), round(h * .2), 4.2, 0xFF4E45)
    text(words, canvas, said, round(w * .1), round(h * .5), 2.0)


def install(bp, me):
    """After lime_shared.basic_graphs (SendRoom, Say) and the monitor (DrawMonitor); before lime_shared.apply_graph."""
    g, _ = pp.function(bp, "RefreshScreen")  # (tv_shared.film_graphs: a new film picture or error)
    g.run(me + "DrawMonitor")
    tv_shared.film_graphs(bp, me)
    tv_chooser.install(bp, me, PLACE)

    # FilmApply(Fields): the film of a new revision of the room's computer (tv_shared.apply_graph's film parts)
    g, p = pp.function(bp, "FilmApply", [("Fields", tv_shared.STRINGS)])
    f = p["Fields"]
    video = local_value(g, "Video", pp.STRING, g.item(f, 7))
    g.set("RoomPlaying", string_eq(g, g.item(f, 8), "1"))
    g.set("RoomPosition", g.pure(S + "Conv_StringToDouble", InString=g.item(f, 9)))
    g.set("RoomAt", g.pure("GameplayStatics:GetTimeSeconds"))
    s = _side(g)
    s.branch(s.pure(S + "NotEqual_StrStr", A=video, B=s.get("RoomVideo")))
    s.set("RoomVideo", video)
    s.branch(s.op("Not_PreBool", A=net.empty(s, video)))
    s.run(me + "FilmAsk", Id=video)
    # a film picked before control came is selected now; somebody else's control drops it (tv_shared.apply_graph)
    s = _side(g)
    s.branch(_owner(s, 1))
    s.branch(s.op("Not_PreBool", A=net.empty(s, s.get("PendingChoice"))))
    s.run(me + "SendRoom", Kind="select", Args=s.get("PendingChoice"))
    s.set("PendingChoice", "")
    s = _side(g)
    s.branch(_owner(s, 2))
    s.branch(s.op("Not_PreBool", A=net.empty(s, s.get("PendingChoice"))))
    s.set("PendingChoice", "")
    s.run(me + "Say", Words=tv_chooser.OWNED)
    # control gone (or the computer off): the open dialog stops asking for it
    s = _side(g)
    s.branch(s.op("BooleanAND", A=s.get("WantsControl"),
                  B=s.op("BooleanOR", A=_owner(s, 2), B=s.op("Not_PreBool", A=s.get("RoomPower")))))
    s.branch(s.pure(SYS + "IsValid", Object=s.get("Dialog")))
    s.branch(s.get("Open", tv_chooser.DIALOG, s.get("Dialog")))
    s.run(tv_chooser.DIALOG + ":End", target=s.get("Dialog"))
    g.run(me + "ChooserControls")


def input_graphs(bp, me):
    """PickTube(): the session's YouTube key; TubeBegin(): the room shows YouTube in our control: open the dialog."""
    g, _ = pp.function(bp, "PickTube")
    g.branch(g.op("BooleanAND", A=g.get("Shared"), B=_owner(g, 1)))
    g.set("OpenTube", True)
    g.branch(g.op("Not_PreBool", A=_youtube(g)))
    g.run(me + "SendRoom", Kind="app", Args="youtube")


def tick_graphs(bp, me):
    """TubeTick(): every tick (after the session graphs): the dialog opens once the room shows YouTube in our control,
    and the monitor's time moves on once a second while a film plays."""
    g, _ = pp.function(bp, "TubeBegin")
    g.set("OpenTube", False)
    g.run(me + "EndSession")
    g.run(me + "OpenChooser")

    g, _ = pp.function(bp, "TubeTick")
    s = _side(g)
    s.branch(s.get("OpenTube"))
    lost = s.fork(s.branch(s.op("BooleanAND", A=s.get("Shared"), B=_owner(s, 1))), s.y + 300)
    lost.set("OpenTube", False)
    s.branch(_youtube(s))
    s.run(me + "TubeBegin")
    shown = g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("Shared"), B=_youtube(g)),
                 B=g.op("BooleanAND", A=g.op("Not_PreBool", A=net.empty(g, g.get("RoomVideo"))), B=g.get("RoomPlaying")))
    g.branch(g.op("BooleanAND", A=shown, B=g.op("Not_PreBool", A=g.get("Session"))))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"),
                                                       B=g.get("FilmDrawnAt")), B=REDRAW_SECONDS))
    g.run(me + "DrawMonitor")


def begin_play(events, me):
    """BeginPlay: the launcher's film check (build_lounge_tv.py: -LundenCinemaBridge=, unless a test set Bridge) and the
    dialog's title, the computer's name (COMPUTER_MEDIA name, the station's Label)."""
    g = events
    g.set("ScreenName", g.get("Label"))
    parsed = g.node_of(SYS + "ParseParamValue", InString=g.pure(SYS + "GetCommandLine"), InParam="-LundenCinemaBridge=")
    g.branch(pp.out(parsed, "ReturnValue"))
    g.set("Bridge", g.pure(S + "Replace", SourceString=g.pure(S + "Replace", SourceString=g.pure(
        S + "Replace", SourceString=g.pure(S + "Replace", SourceString=pp.out(parsed, "OutValue"),
                                           From="%29", To=")"), From="%2C", To=","), From="%20", To=" "), From="%25", To="%"))


def table(folder):
    """The film check's string table (tv_chooser.ChooserSend / tv_shared.FilmAsk), one for every station."""
    path = folder + "/ST_LundenComputerFilm"
    if pp.ASSETS.does_asset_exist(path):
        return pp.ASSETS.load_asset(path)
    asset = u.AssetToolsHelpers.get_asset_tools().create_asset(path.rsplit("/", 1)[1], folder, u.StringTable, u.StringTableFactory())
    if not asset or not pp.ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not create " + path)
    return asset
