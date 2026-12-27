"""#3016: the home TVs' film chooser in BP_LundenLoungeTV (src/tvmedia.js TVMedia.show, src/cinemaplayer.js CinemaPlayer).

While the room shares a set (tv_shared.py: its `hometv` row has come), the held remote's click on it opens the BIO's film
dialog (WBP_LundenCinema, cinema_widget.py) titled with the web's screen name (TV_MEDIA.screens: "TV · Vardagsrummet",
"TV · Sovrum 1", "TV · Sovrum 3"); so does its power button while the room shows a film (TVMedia.power). As the web:
  * opening asks the room for control (CinemaPlayer.show: claim) and keeps it while the dialog is open (wantsControl);
  * the dialog's search and suggestions go to the launcher's CinemaBridge (-LundenCinemaBridge=, GET /youtube-search),
    the results come back with their pictures;
  * a picked film is `select`ed in control (CinemaPlayer.choose); picked before the room has given control it waits for
    it (pendingChoice) and is dropped when somebody else takes control; the dialog closes;
  * Spela / Pausa / 10 s / 10 s / Stäng av work for the controller of a film (CinemaPlayer.controls);
  * closing the dialog lets control go (CinemaPlayer.close: release) once nothing waits for it.
The room's film then shows on every viewer's set (tv_shared.py Apply / FilmAsk). Out of a room the remote keeps its local
click (on, then a random other programme). E stays the ordinary on/off switch in Unreal (the web's E opens the chooser
too); the dialog has no "Vanliga TV-kanaler" button, since E, the wheel and the remote's power button do that.
#3222: the dialog's "Titta i webbläsaren" opens the room's approved film in the player's browser at the room's time
position (ChooserFilm gives it each tick; the screen itself keeps the film's picture, #3020).
"""

import unreal as u

import player_parts as pp
import build_network as net
import cinema_widget as widget
from build_network_peers import local_value, split, string_eq, STRINGS

S, A, SYS, TABLE = "KismetStringLibrary:", "KismetArrayLibrary:", "KismetSystemLibrary:", "KismetStringTableLibrary:"
UMG = "/Script/UMG."
DIALOG = pp.class_path(widget.WIDGET)
PC = "/Script/Engine.PlayerController"
# src/config.js TV_MEDIA.screens names; CinemaPlayer's place for a home TV
NAMES = {"lounge": "TV · Vardagsrummet", "bedroom1": "TV · Sovrum 1", "bedroom3": "TV · Sovrum 3"}
PLACE = "TV-skärmen"
DEFAULT_QUERY = "animerad kortfilm"                                # CinemaPlayer.receive: search('animerad kortfilm', true)
SUGGESTED = "Förslag för filmkvällen"
SEARCHING = "Söker på YouTube…"
SEARCH_LOST = "Filmsökningen kunde inte nås. Försök igen."
NO_SEARCH = "Filmsökningen är inte tillgänglig just nu."
PICK = f"Välj vad alla ska se på {PLACE}."                         # CinemaPlayer.search (CinemaBridge.Pick says bioduken)
OWNED = "Någon annan styr skärmen just nu."                        # CinemaPlayer.receive pendingChoice dropped
NOT_OWNER = "Bara den som styr får ändra filmen."
ANSWER_SECONDS = 12.0
SEEK = 10.0                                                        # PLAYROOM.cinemaSync.seekSeconds
MAX_POSITION = 604800.0                                            # PLAYROOM.cinemaSync.maxPosition
RESULTS = widget.RESULTS
FUNCTIONS = ("ChooserControls", "ChooserSend", "SearchAnswer", "SearchPoll", "PositionNow", "RoomControl", "Choose",
             "LetGo", "OpenChooser", "Relay", "ChooserFilm")
EDITABLE = ("ScreenName",)


def variables():
    dialog = pp.BP.get_object_reference_type(u.load_class(None, DIALOG))
    return {"Dialog": dialog, "WantsControl": pp.BOOL, "PendingChoice": pp.STRING, "ScreenName": pp.STRING,
            "SearchPending": pp.STRING, "SearchDeadline": pp.REAL, "SearchNextPoll": pp.REAL, "ChooserOpens": pp.INT,
            "Ids": STRINGS, "Captions": STRINGS, "Thumbs": STRINGS}


def _open(g):
    dialog = g.get("Dialog")
    g.branch(g.pure(SYS + "IsValid", Object=dialog))
    g.branch(g.get("Open", DIALOG, g.get("Dialog")))


def install(bp, me, place=PLACE):
    """#3221: `place` is CinemaPlayer's place: TV-skärmen for the home TVs, datorskärmen for the computers' YouTube."""
    pick = f"Välj vad alla ska se på {place}."
    # ChooserControls(): the open dialog's status and buttons follow the room (CinemaPlayer.receive / controls)
    g, _ = pp.function(bp, "ChooserControls")
    _open(g)
    mine = g.op("EqualEqual_IntInt", A=g.get("RoomOwner"), B=1)
    g.run(DIALOG + ":SetControls", target=g.get("Dialog"),
          On=g.op("BooleanAND", A=mine, B=g.op("Not_PreBool", A=net.empty(g, g.get("RoomVideo")))))
    other = net.join(g, [g.get("RoomName"), " styr ", g.get("ScreenName"), ". Du tittar på samma film."])
    nobody = net.join(g, ["Ingen styr ", g.get("ScreenName"), " just nu."])
    status = g.op("SelectString", A=other, B=nobody, bPickA=g.op("EqualEqual_IntInt", A=g.get("RoomOwner"), B=2))
    own = net.join(g, ["Du styr ", g.get("ScreenName"), f". Filmen visas på {place}."])
    g.run(DIALOG + ":SetStatus", target=g.get("Dialog"), Words=g.op("SelectString", A=own, B=status, bPickA=mine))

    # ChooserSend(Packet) -> Sent: a search for the launcher's CinemaBridge (build_cinema.py Send)
    g, p = pp.function(bp, "ChooserSend", [("Packet", pp.STRING)], [("Sent", pp.BOOL)])
    g.fork(g.branch(g.op("Not_PreBool", A=net.empty(g, g.get("Bridge")))), g.y + 400).ret(Sent=False)
    escaped = net.replace(g, p["Packet"], [("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"),
                                            ("'", "\\'"), ('"', '\\"'), ('"', '""')])
    bad = g.branch(g.pure(TABLE + "ImportTableFromCSVString", TableId=g.get("TableId"),
                          CSVString=net.join(g, ['Key,SourceString\n"Packet","', escaped, '"\n'])))
    g.fork(bad, g.y + 700).ret(Sent=False)
    ident = local_value(g, "SearchRequest", pp.STRING, g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=g.pure("KismetGuidLibrary:NewGuid")))
    failed = g.branch(g.pure(TABLE + "ExportTableToCSVFile", TableId=g.get("TableId"),
                             Filename=net.join(g, [g.get("Bridge"), "/cinema-", ident, ".csv"])))
    g.fork(failed, g.y + 1000).ret(Sent=False)
    g.set("SearchPending", net.join(g, [g.get("Bridge"), "/result-", ident, ".csv"]))
    g.set("SearchNextPoll", 0)
    g.set("SearchDeadline", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetRealTimeSeconds"), B=ANSWER_SECONDS))
    g.ret(Sent=True)

    # SearchAnswer(): the launcher's results into the dialog (CinemaPlayer.search)
    g, _ = pp.function(bp, "SearchAnswer")
    entry = lambda key: g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key=key)  # noqa: E731
    ok = local_value(g, "SearchOk", pp.BOOL, g.op("BooleanAND", A=string_eq(g, entry("Packet"), "ok"), B=string_eq(g, entry("Kind"), "search")))
    n = local_value(g, "SearchCount", pp.INT, g.op("SelectInt", A=g.pure(S + "Conv_StringToInt", InString=entry("Count")), B=0, bPickA=ok))
    said = local_value(g, "SearchSaid", pp.STRING, entry("Message"))
    words = g.op("SelectString", A=pick, B=said, bPickA=g.op("BooleanAND", A=ok, B=g.op("Greater_IntInt", A=n, B=0)))
    words = local_value(g, "SearchWords", pp.STRING, g.op("SelectString", A=SEARCH_LOST, B=words, bPickA=net.empty(g, words)))
    for name in ("Ids", "Captions", "Thumbs"):
        g.run(A + "Array_Clear", TargetArray=g.get(name))
    i, done = g.count(0, RESULTS - 1)
    row = g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"),
                 Key=g.pure(S + "Concat_StrStr", A="I", B=g.pure(S + "Conv_IntToString", InInt=i)))
    parts = local_value(g, "SearchParts", STRINGS, split(g, g.pure(S + "Concat_StrStr", A=row, B="\t\t\t\t\t"), "\t"))
    g.run(A + "Array_Add", TargetArray=g.get("Ids"), NewItem=g.item(parts, 0))
    g.run(A + "Array_Add", TargetArray=g.get("Captions"), NewItem=net.join(g, [g.item(parts, 1), " · ", g.item(parts, 2)]))
    g.run(A + "Array_Add", TargetArray=g.get("Thumbs"), NewItem=g.item(parts, 3))
    g = g.fork(done, g.y + 600)
    _open(g)
    g.run(DIALOG + ":ShowResults", target=g.get("Dialog"), Words=words, Count=n, Ids=g.get("Ids"),
          Captions=g.get("Captions"), Thumbs=g.get("Thumbs"))

    # SearchPoll(): the launcher's result file
    g, _ = pp.function(bp, "SearchPoll")
    g.branch(g.op("Not_PreBool", A=net.empty(g, g.get("SearchPending"))))
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("SearchNextPoll")))
    g.set("SearchNextPoll", g.op("Add_DoubleDouble", A=now, B=.15))
    waiting = g.fork(g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("SearchPending"))), g.y + 400)
    waiting.branch(waiting.op("GreaterEqual_DoubleDouble", A=waiting.pure("GameplayStatics:GetRealTimeSeconds"), B=waiting.get("SearchDeadline")))
    waiting.set("SearchPending", "")
    _open(waiting)
    waiting.run(DIALOG + ":SetStatus", target=waiting.get("Dialog"), Words=SEARCH_LOST)
    unread = g.branch(g.pure(TABLE + "ImportTableFromCSVFile", TableId=g.get("TableId"), Filename=g.get("SearchPending")))
    g.set("SearchPending", "")
    g.run(me + "SearchAnswer")
    lost = g.fork(unread, g.y + 700)
    lost.set("SearchPending", "")
    _open(lost)
    lost.run(DIALOG + ":SetStatus", target=lost.get("Dialog"), Words=SEARCH_LOST)

    # PositionNow -> Position: the room's position moved on since its row (CinemaPlayer.position)
    g, _ = pp.function(bp, "PositionNow", [], [("Position", pp.REAL)], pure=True)
    since = g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("RoomAt"))
    moved = g.op("SelectFloat", A=since, B=0, bPickA=g.get("RoomPlaying"))
    g.ret(Position=g.op("FMin", A=g.op("Add_DoubleDouble", A=g.get("RoomPosition"), B=moved), B=MAX_POSITION))

    # RoomControl(Kind): the dialog's Spela / Pausa / 10 s / 10 s / Stäng av (play, pause p, seek p, stop)
    g, p = pp.function(bp, "RoomControl", [("Kind", pp.STRING)])
    allowed = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("RoomOwner"), B=1),
                   B=g.op("Not_PreBool", A=net.empty(g, g.get("RoomVideo"))))
    refuse = g.branch(allowed)
    position = local_value(g, "PositionAt", pp.REAL, g.pure(me + "PositionNow", result="Position"))
    step = g.op("SelectFloat", A=-SEEK, B=SEEK, bPickA=string_eq(g, p["Kind"], "back"))
    sought = g.op("FClamp", Value=g.op("Add_DoubleDouble", A=position, B=step), Min=0, Max=MAX_POSITION)
    seek = g.op("BooleanOR", A=string_eq(g, p["Kind"], "back"), B=string_eq(g, p["Kind"], "ahead"))
    kind = g.op("SelectString", A="seek", B=p["Kind"], bPickA=seek)
    arg = g.op("SelectString", A=g.pure(S + "Conv_DoubleToString", InDouble=sought), B="", bPickA=seek)
    arg = g.op("SelectString", A=g.pure(S + "Conv_DoubleToString", InDouble=position), B=arg, bPickA=string_eq(g, p["Kind"], "pause"))
    g.pure(me + "SendRoom", result="Sent", Kind=kind, Args=arg)
    g.fork(refuse, g.y + 500).run(me + "Say", Words=NOT_OWNER)

    # Choose(Id): CinemaPlayer.choose in control; else claim first and keep the choice (pendingChoice)
    g, p = pp.function(bp, "Choose", [("Id", pp.STRING)])
    g.branch(g.op("Not_PreBool", A=net.empty(g, p["Id"])))
    other = g.branch(g.op("EqualEqual_IntInt", A=g.get("RoomOwner"), B=1))
    g.pure(me + "SendRoom", result="Sent", Kind="select", Args=p["Id"])
    o = g.fork(other, g.y + 300)
    free = o.branch(o.op("EqualEqual_IntInt", A=o.get("RoomOwner"), B=2))
    o.run(me + "Say", Words=OWNED)
    f = o.fork(free, o.y + 300)
    f.set("PendingChoice", p["Id"])
    f.pure(me + "SendRoom", result="Sent", Kind="claim", Args="")

    # LetGo(): in control without wanting it any more: release once (CinemaPlayer.receive / close: owns && !wantsControl)
    g, _ = pp.function(bp, "LetGo")
    mine = g.branch(g.op("EqualEqual_IntInt", A=g.get("RoomOwner"), B=1))
    g.branch(g.op("Not_PreBool", A=g.get("WantsControl")))
    g.branch(net.empty(g, g.get("PendingChoice")))
    g.branch(g.op("Not_PreBool", A=g.get("Pending")))
    g.branch(g.op("Not_PreBool", A=g.get("ReleaseSent")))
    g.set("ReleaseSent", True)
    g.pure(me + "SendRoom", result="Sent", Kind="release", Args="")
    g.fork(mine, g.y + 300).set("ReleaseSent", False)

    # OpenChooser(): the remote on a shared set opens the film dialog (TVMedia.show / CinemaPlayer.show)
    g, _ = pp.function(bp, "OpenChooser")
    g.branch(g.get("Shared"))
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(SYS + "IsValid", Object=player))
    g.branch(g.op("Not_PreBool", A=g.get("bShowMouseCursor", PC, player)))
    view = g.named("UserInterface|CreateWidget")
    pp.feed(view, "Class", DIALOG)
    pp.feed(view, "OwningPlayer", player)
    g.step(view)
    g.branch(g.pure(SYS + "IsValid", Object=pp.out(view, "ReturnValue")))
    g.set("Dialog", pp.out(view, "ReturnValue"))
    g.run(UMG + "UserWidget:AddToViewport", g.get("Dialog"), ZOrder=8)
    g.set("WantsControl", True)
    g.set("ChooserOpens", g.op("Add_IntInt", A=g.get("ChooserOpens"), B=1))
    g.run(DIALOG + ":Ask", target=g.get("Dialog"), Packet="search\t" + DEFAULT_QUERY, Heading=SUGGESTED, Words=SEARCHING)
    g.run(me + "ChooserControls")
    split_node = g.named("Utilities|FlowControl|Sequence")
    g.step(split_node, exec_out="then_1")
    claim = g.fork(pp.out(split_node, "then_0"), g.y + 400)
    claim.branch(claim.op("EqualEqual_IntInt", A=claim.get("RoomOwner"), B=0))
    claim.pure(me + "SendRoom", result="Sent", Kind="claim", Args="")
    # the web's title is the screen's name (TVMedia: h2 = TV_MEDIA.screens[].name)
    g.run(DIALOG + ":SetTitle", target=g.get("Dialog"), Words=g.get("ScreenName"))

    # Relay(): every tick, the open dialog's request; a dialog closed since lets control go
    g, _ = pp.function(bp, "Relay")
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Dialog")))
    asked = local_value(g, "ChooserAsked", pp.STRING, g.get("Request", DIALOG, g.get("Dialog")))
    idle = g.branch(g.op("Not_PreBool", A=net.empty(g, asked)))
    g.set("Request", "", DIALOG, g.get("Dialog"))
    search = g.branch(g.op("Not_PreBool", A=g.pure(S + "StartsWith", SourceString=asked, InPrefix="search\t")))
    film = g.branch(g.op("Not_PreBool", A=g.pure(S + "StartsWith", SourceString=asked, InPrefix="film\t")))
    g.run(me + "RoomControl", Kind=asked)
    meet = g.named("Utilities|FlowControl|Sequence")
    g.step(meet, exec_out="then_0")
    s = g.fork(search, g.y + 400)
    sent = s.branch(s.pure(me + "ChooserSend", result="Sent", Packet=asked))
    pp.link(s.exec, pp.inp(meet, "execute"))
    n = s.fork(sent, s.y + 300)
    _open(n)
    n.run(DIALOG + ":SetStatus", target=n.get("Dialog"), Words=NO_SEARCH)
    c = g.fork(film, g.y + 1000)
    c.run(me + "Choose", Id=c.pure(S + "RightChop", SourceString=asked, Count=5))
    pp.link(c.exec, pp.inp(meet, "execute"))
    pp.link(idle, pp.inp(meet, "execute"))
    # (after the request: a pick closes the dialog after its film is chosen, CinemaPlayer.choose then close)
    g.branch(g.get("WantsControl"))
    g.branch(g.op("Not_PreBool", A=g.get("Open", DIALOG, g.get("Dialog"))))
    g.set("WantsControl", False)
    g.run(me + "LetGo")

    # ChooserFilm(): #3222: every tick, the open dialog's browser button follows the set's approved film and position
    g, _ = pp.function(bp, "ChooserFilm")
    _open(g)
    shown = g.op("BooleanAND", A=g.get("Shared"), B=g.op("EqualEqual_IntInt", A=g.get("FilmState"), B=1))
    film = g.op("SelectString", A=g.get("RoomVideo"), B="", bPickA=shown)
    g.run(DIALOG + ":SetFilm", target=g.get("Dialog"), Id=film, Position=g.pure(me + "PositionNow", result="Position"))
