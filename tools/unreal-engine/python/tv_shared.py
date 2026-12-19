"""#2688: the home TVs shared through the room, in BP_LundenLoungeTV (build_lounge_tv.py).

The room owns each TV (#2257, cloudflare/cinema.js RoomCinema per TV_MEDIA screen; src/tvmedia.js, src/cinemaplayer.js). The
launcher (unreal/Launcher/SharedHomeTv.cs) writes the room's last state of each screen the game stands in front of into the
peers table's `Shared` rows and takes `shared\\ttv\\tscreen\\tk\\tq[\\targs]` requests from the game's packets:
  hometv screen q owner on ch video playing position name      (owner 0 nobody / 1 us / 2 another player; on -1 unknown)
  seq tvno screen why                                          (a refusal of our own command, an event row)
Every tick ReadRoom takes the set's row (only a new revision counts). While a row has come (Shared):
  * the room's ordinary picture is the set's: on/off and the programme as the web's TVMedia onState does;
  * E, the wheel and the remote ask the room instead of switching here (Share = CinemaPlayer.shareTv: a short claim,
    `tv`, release; another player's control is refused with the web's notice);
  * an approved film covers the screen: the launcher's CinemaBridge (#2677, -LundenCinemaBridge=) checks it and
    stores its picture; the caption under the screen gives the room's time position (CinemaPlayer.position: playing or
    paused, who controls), or why the film cannot be shown.
Without the launcher or the room the set stays local, as on the web.
"""

import unreal as u

import player_parts as pp
import build_network as net
import tv_chooser
from build_network_peers import local_value, split, string_eq, STRINGS

S, A, SYS, TABLE = "KismetStringLibrary:", "KismetArrayLibrary:", "KismetSystemLibrary:", "KismetStringTableLibrary:"
MID = "MaterialInstanceDynamic:"
NET = pp.class_path(net.COMPONENT)
FIELDS = 10
MAX_POSITION = 604800.0            # PLAYROOM.cinemaSync.maxPosition
NOTICE_SECONDS = 3.0               # how long a notice stays under the screen (the web's badge; *guess*)
ANSWER_SECONDS = 10.0              # the launcher's film check (its own timeouts are 8 s)
OWNED = "Någon annan styr TV:n just nu."                       # CinemaPlayer.shareTv
REFUSALS = {"owned": "Någon annan styr skärmen just nu.", "owner": "Bara den som styr får ändra filmen.",
            "stale": "Filmen har ändrats. Försök igen.", "away": "Gå fram till TV-skärmen för att välja film.",
            "empty": "TV:n kunde inte ändras."}                # CinemaPlayer.receive's status words (place: TV-skärmen)
FILM_LOST = "YouTube kunde inte nås. Försök igen."             # CinemaBridge.NoYouTube
FUNCTIONS = ("SendRoom", "Say", "Refused", "Share", "FilmAsk", "FilmAnswer", "FilmPoll", "Apply", "ReadRoom",
             "CaptionTick") + tv_chooser.FUNCTIONS  # #3016


def variables(texture, text):
    return {"Shared": pp.BOOL, "RoomQ": pp.INT, "RoomOwner": pp.INT, "RoomOn": pp.INT, "RoomCh": pp.INT, "RoomVideo": pp.STRING,
            "RoomPlaying": pp.BOOL, "RoomPosition": pp.REAL, "RoomAt": pp.REAL, "RoomName": pp.STRING, "LastPacket": pp.STRING,
            "LastNo": pp.INT, "Pending": pp.BOOL, "PendingOn": pp.BOOL, "PendingCh": pp.INT, "ReleaseSent": pp.BOOL,
            "Notice": pp.STRING, "NoticeUntil": pp.REAL, "Bridge": pp.STRING, "TableId": pp.NAME,
            "FilmPending": pp.STRING, "FilmDeadline": pp.REAL, "FilmNextPoll": pp.REAL, "FilmState": pp.INT,
            "FilmWords": pp.STRING, "FilmTitle": pp.STRING, "Thumb": texture, "Caption": text, "Said": pp.STRING,
            "SentRoom": STRINGS, "SawRow": pp.BOOL, **tv_chooser.variables()}


EDITABLE = ("Caption", "TableId", "Bridge", "Shared", "RoomOwner", "RoomVideo", "FilmState", "Notice", "Said") + tv_chooser.EDITABLE


def _int(g, value):
    return g.pure(S + "Conv_StringToInt", InString=value)


def _transport(g):
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    return pp.cast_component(g, found, net.COMPONENT)


def _online(g, transport):
    return g.op("BooleanAND", A=g.op("Not_PreBool", A=net.empty(g, g.get("SessionPath", NET, transport))),
                B=g.op("Not_PreBool", A=g.get("Away", NET, transport)))


def _id(g):
    return g.pure(S + "Conv_NameToString", InName=g.get("TvId"))


def send_graph(bp):
    """SendRoom(Kind, Args) -> Sent: shared\\ttv\\tscreen\\tkind\\tq[\\targs] for the launcher (CinemaPlayer.command)."""
    g, p = pp.function(bp, "SendRoom", [("Kind", pp.STRING), ("Args", pp.STRING)], [("Sent", pp.BOOL)])
    transport = _transport(g)
    g.fork(g.branch(g.op("BooleanAND", A=_online(g, transport), B=g.get("Shared"))), g.y + 500).ret(Sent=False)
    head = net.join(g, ["shared", "tv", _id(g), p["Kind"], g.pure(S + "Conv_IntToString", InInt=g.get("RoomQ"))], "\t")
    command = local_value(g, "Command", pp.STRING, g.op("SelectString", A=head, B=net.join(g, [head, p["Args"]], "\t"),
                                                         bPickA=net.empty(g, p["Args"])))
    written = g.pure(NET + ":WritePacket", transport, result="Written", Packet=command)
    g.fork(g.branch(written), g.y + 700).ret(Sent=False)
    g.run(A + "Array_Add", TargetArray=g.get("SentRoom"), NewItem=command)
    g.ret(Sent=True)


def say_graph(bp):
    """Say(Words): a notice under the screen for a few seconds (the web's onNotice badge)."""
    g, p = pp.function(bp, "Say", [("Words", pp.STRING)])
    g.set("Notice", p["Words"])
    g.set("Said", p["Words"])
    g.set("NoticeUntil", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=NOTICE_SECONDS))
    # #3016: the open film dialog says it too (CinemaPlayer status)
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Dialog")))
    g.branch(g.get("Open", tv_chooser.DIALOG, g.get("Dialog")))
    g.run(tv_chooser.DIALOG + ":SetStatus", target=g.get("Dialog"), Words=p["Words"])


def refused_graph(bp, me):
    """Refused(Why): the room said no to our command (CinemaPlayer.receive k 'no')."""
    g, p = pp.function(bp, "Refused", [("Why", pp.STRING)])
    g.set("Pending", False)
    g.set("PendingChoice", "")  # #3016 (CinemaPlayer.receive 'no': pendingChoice dropped)
    text = REFUSALS["empty"]
    for key, value in REFUSALS.items():
        text = g.op("SelectString", A=value, B=text, bPickA=string_eq(g, p["Why"], key))
    g.run(me + "Say", Words=text)


def share_graph(bp, me):
    """Share(On, Ch): CinemaPlayer.shareTv: another player's control is refused with a notice, our own control sends `tv`
    at once, else a short claim with the change waiting for it (Apply sends it and lets go)."""
    g, p = pp.function(bp, "Share", [("On", pp.BOOL), ("Ch", pp.INT)])
    args = net.join(g, [g.op("SelectString", A="1", B="0", bPickA=p["On"]), g.pure(S + "Conv_IntToString", InInt=p["Ch"])], "\t")
    other = g.branch(g.op("EqualEqual_IntInt", A=g.get("RoomOwner"), B=2))
    g.run(me + "Say", Words=OWNED)
    mine = g.fork(other, g.y + 300)
    claim = mine.branch(mine.op("EqualEqual_IntInt", A=mine.get("RoomOwner"), B=1))
    mine.run(me + "SendRoom", Kind="tv", Args=args)
    c = mine.fork(claim, mine.y + 300)
    c.set("Pending", True)
    c.set("PendingOn", p["On"])
    c.set("PendingCh", p["Ch"])
    c.run(me + "SendRoom", Kind="claim", Args="")


def film_graphs(bp, me):
    # FilmAsk(Id): the launcher's CinemaBridge checks the film and stores its picture (build_cinema.py Send)
    g, p = pp.function(bp, "FilmAsk", [("Id", pp.STRING)])
    g.set("FilmState", 0)
    g.set("FilmTitle", "")
    g.set("FilmPending", "")
    g.branch(g.op("Not_PreBool", A=net.empty(g, g.get("Bridge"))))
    table = g.get("TableId")
    bad = g.branch(g.pure(TABLE + "ImportTableFromCSVString", TableId=table,
                          CSVString=net.join(g, ['Key,SourceString\n"Packet","film\\t', p["Id"], '"\n'])))
    ident = local_value(g, "RequestId", pp.STRING, g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=g.pure("KismetGuidLibrary:NewGuid")))
    failed = g.branch(g.pure(TABLE + "ExportTableToCSVFile", TableId=g.get("TableId"),
                             Filename=net.join(g, [g.get("Bridge"), "/cinema-", ident, ".csv"])))
    g.set("FilmPending", net.join(g, [g.get("Bridge"), "/result-", ident, ".csv"]))
    g.set("FilmNextPoll", 0)
    g.set("FilmDeadline", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetRealTimeSeconds"), B=ANSWER_SECONDS))
    for miss in (bad, failed):
        lost = g.fork(miss, g.y + 300)
        lost.set("FilmState", 2)
        lost.set("FilmWords", FILM_LOST)

    # FilmAnswer(): the launcher's answer: the film's picture and title, or why it cannot be shown (the web's YouTube error)
    g, _ = pp.function(bp, "FilmAnswer")
    entry = lambda key: g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key=key)  # noqa: E731
    ok = local_value(g, "Ok", pp.BOOL, g.op("BooleanAND", A=string_eq(g, entry("Packet"), "ok"), B=string_eq(g, entry("Kind"), "film")))
    parts = local_value(g, "Answer", STRINGS, split(g, g.pure(S + "Concat_StrStr", A=entry("I0"), B="\t\t\t\t\t"), "\t"))
    no = g.branch(ok)
    g.set("FilmState", 1)
    g.set("FilmTitle", g.item(parts, 1))
    g.set("Thumb", g.pure("KismetRenderingLibrary:ImportFileAsTexture2D", Filename=g.item(parts, 3)))
    g.run(me + "RefreshScreen")
    n = g.fork(no, g.y + 400)
    n.set("FilmState", 2)
    words = n.pure(TABLE + "GetTableEntrySourceString", TableId=n.get("TableId"), Key="Message")
    n.set("FilmWords", n.op("SelectString", A=FILM_LOST, B=words, bPickA=net.empty(n, words)))
    n.run(me + "RefreshScreen")

    # FilmPoll(): the launcher's result file (build_cinema.py Poll)
    g, _ = pp.function(bp, "FilmPoll")
    g.branch(g.op("Not_PreBool", A=net.empty(g, g.get("FilmPending"))))
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("FilmNextPoll")))
    g.set("FilmNextPoll", g.op("Add_DoubleDouble", A=now, B=.15))
    waiting = g.fork(g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("FilmPending"))), g.y + 400)
    waiting.branch(waiting.op("GreaterEqual_DoubleDouble", A=waiting.pure("GameplayStatics:GetRealTimeSeconds"), B=waiting.get("FilmDeadline")))
    waiting.set("FilmPending", "")
    waiting.set("FilmState", 2)
    waiting.set("FilmWords", FILM_LOST)
    waiting.run(me + "RefreshScreen")
    unread = g.branch(g.pure(TABLE + "ImportTableFromCSVFile", TableId=g.get("TableId"), Filename=g.get("FilmPending")))
    g.set("FilmPending", "")
    g.run(me + "FilmAnswer")
    lost = g.fork(unread, g.y + 700)
    lost.set("FilmPending", "")
    lost.set("FilmState", 2)
    lost.set("FilmWords", FILM_LOST)
    lost.run(me + "RefreshScreen")


def apply_graph(bp, me, programmes):
    """Apply(Fields): a new revision of the room's TV: the film, the ordinary picture (TVMedia onState) and our pending
    change or our control (CinemaPlayer.receive: pendingTv, then release when we do not want to keep control)."""
    g, p = pp.function(bp, "Apply", [("Fields", STRINGS)])
    f = p["Fields"]
    video = local_value(g, "Video", pp.STRING, g.item(f, 6))
    g.set("RoomQ", _int(g, g.item(f, 2)))
    g.set("RoomOwner", _int(g, g.item(f, 3)))
    g.set("RoomOn", _int(g, g.item(f, 4)))
    g.set("RoomCh", g.op("Percent_IntInt", A=_int(g, g.item(f, 5)), B=programmes))
    g.set("RoomPlaying", string_eq(g, g.item(f, 7), "1"))
    g.set("RoomPosition", g.pure(S + "Conv_StringToDouble", InString=g.item(f, 8)))
    g.set("RoomAt", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("RoomName", net.replace(g, g.item(f, 9), [("%22", '"'), ("%27", "'"), ("%5C", "\\"), ("%25", "%")]))

    def side(graph):
        node = graph.named("Utilities|FlowControl|Sequence")
        graph.step(node, exec_out="then_1")
        return graph.fork(pp.out(node, "then_0"), graph.y + 450)

    # a new film is checked (its picture or its error); no film: the picture underneath again
    s = side(g)
    s.branch(s.pure(S + "NotEqual_StrStr", A=video, B=s.get("RoomVideo")))
    s.set("RoomVideo", video)
    s.branch(s.op("Not_PreBool", A=net.empty(s, video)))
    s.run(me + "FilmAsk", Id=video)
    # the room's ordinary picture: on/off, then the programme
    s = side(g)
    s.branch(s.op("NotEqual_IntInt", A=s.get("RoomOn"), B=-1))
    want = local_value(s, "Want", pp.BOOL, s.op("EqualEqual_IntInt", A=s.get("RoomOn"), B=1))
    same = s.branch(s.op("NotEqual_BoolBool", A=want, B=s.get("Powered")))
    s.run(me + "Toggle")
    meet = s.named("Utilities|FlowControl|Sequence")
    s.step(meet, exec_out="then_0")
    pp.link(same, pp.inp(meet, "execute"))
    s.branch(s.op("BooleanAND", A=want, B=s.op("NotEqual_IntInt", A=s.get("Channel"), B=s.get("RoomCh"))))
    s.run(me + "Tune", Pick=True, Next=s.get("RoomCh"), R=0,
          Join=s.op("Multiply_DoubleDouble", A=s.op("RandomFloat"), B=60))
    # our pending change once we control the TV; another player's control refuses it
    s = side(g)
    s.branch(s.op("BooleanAND", A=s.get("Pending"), B=s.op("EqualEqual_IntInt", A=s.get("RoomOwner"), B=1)))
    s.set("Pending", False)
    s.run(me + "SendRoom", Kind="tv", Args=net.join(s, [s.op("SelectString", A="1", B="0", bPickA=s.get("PendingOn")),
                                                        s.pure(S + "Conv_IntToString", InInt=s.get("PendingCh"))], "\t"))
    s = side(g)
    s.branch(s.op("BooleanAND", A=s.get("Pending"), B=s.op("EqualEqual_IntInt", A=s.get("RoomOwner"), B=2)))
    s.set("Pending", False)
    s.run(me + "Say", Words=OWNED)
    # #3016: a film picked before control came is selected now (CinemaPlayer.receive: pendingChoice -> choose); somebody
    # else's control drops it
    s = side(g)
    s.branch(s.op("EqualEqual_IntInt", A=s.get("RoomOwner"), B=1))
    s.branch(s.op("Not_PreBool", A=net.empty(s, s.get("PendingChoice"))))
    s.run(me + "SendRoom", Kind="select", Args=s.get("PendingChoice"))
    s.set("PendingChoice", "")
    s = side(g)
    s.branch(s.op("EqualEqual_IntInt", A=s.get("RoomOwner"), B=2))
    s.branch(s.op("Not_PreBool", A=net.empty(s, s.get("PendingChoice"))))
    s.set("PendingChoice", "")
    s.run(me + "Say", Words=tv_chooser.OWNED)
    # control is kept only while the film dialog is open or a change waits for it: else let go once (tv_chooser LetGo)
    s = side(g)
    s.run(me + "LetGo")
    s = side(g)
    s.run(me + "ChooserControls")
    g.run(me + "RefreshScreen")


def read_graph(bp, me):
    """ReadRoom(): every tick, the launcher's `Shared` rows: this set's row and the refusals of our commands."""
    g, _ = pp.function(bp, "ReadRoom")
    transport = _transport(g)
    off = g.fork(g.branch(_online(g, transport)), g.y + 500)
    off.branch(off.get("Shared"))
    off.set("Shared", False)
    off.set("LastPacket", "")
    off.run(me + "RefreshScreen")
    packet = local_value(g, "Packet", pp.STRING, g.pure(TABLE + "GetTableEntrySourceString",
                                                         TableId=g.get("PeerTableId", NET, transport), Key="Shared"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastPacket")))
    g.set("LastPacket", packet)
    prefix = local_value(g, "Prefix", pp.STRING, net.join(g, ["hometv\t", _id(g), "\t"]))
    g.set("SawRow", False)
    rows = local_value(g, "Rows", STRINGS, split(g, packet, "\n"))
    row, _, done = g.loop(rows)
    fields = local_value(g, "Fields", STRINGS, split(g, row, "\t"))
    other = g.branch(g.op("BooleanAND", A=g.pure(S + "StartsWith", SourceString=row, InPrefix=prefix),
                          B=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=FIELDS)))
    g.set("SawRow", True)
    fresh = local_value(g, "Fresh", pp.BOOL, g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("Shared")),
                                                    B=g.op("NotEqual_IntInt", A=_int(g, g.item(fields, 2)), B=g.get("RoomQ"))))
    g.set("Shared", True)
    g.branch(fresh)
    g.run(me + "Apply", Fields=fields)
    e = g.fork(other, g.y + 500)
    count = e.op("GreaterEqual_IntInt", A=e.pure(A + "Array_Length", TargetArray=fields), B=4)
    e.branch(count)
    seq = local_value(e, "Seq", pp.INT, _int(e, e.item(fields, 0)))
    e.branch(e.op("BooleanAND", A=e.op("BooleanAND", A=string_eq(e, e.item(fields, 1), "tvno"),
                                       B=string_eq(e, e.item(fields, 2), _id(e))),
                  B=e.op("Greater_IntInt", A=seq, B=e.get("LastNo"))))
    e.set("LastNo", seq)
    e.run(me + "Refused", Why=e.item(fields, 3))
    d = g.fork(done, g.y + 900)
    d.branch(d.op("Not_PreBool", A=d.get("SawRow")))
    d.branch(d.get("Shared"))
    d.set("Shared", False)
    d.set("Pending", False)
    d.run(me + "RefreshScreen")


def clock(g, seconds):
    """m:ss of a whole number of seconds."""
    whole = local_value(g, "Whole", pp.INT, g.op("FTrunc", A=seconds))
    s = g.op("Percent_IntInt", A=whole, B=60)
    pad = g.op("SelectString", A="0", B="", bPickA=g.op("Less_IntInt", A=s, B=10))
    return net.join(g, [g.pure(S + "Conv_IntToString", InInt=g.op("Divide_IntInt", A=whole, B=60)), ":", pad,
                        g.pure(S + "Conv_IntToString", InInt=s)])


def caption_graph(bp):
    """CaptionTick(): the line under the screen: a notice, else the film (its title, playing or paused at the room's time
    position, who controls; or why it cannot be shown), else nothing."""
    g, _ = pp.function(bp, "CaptionTick")
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Caption")))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    moved = g.op("SelectFloat", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("RoomAt")), B=0, bPickA=g.get("RoomPlaying"))
    position = g.op("FMin", A=g.op("Add_DoubleDouble", A=g.get("RoomPosition"), B=moved), B=MAX_POSITION)
    who = g.op("SelectString", A=net.join(g, [" · ", g.get("RoomName"), " styr"]), B="",
               bPickA=g.op("EqualEqual_IntInt", A=g.get("RoomOwner"), B=2))
    state = g.op("SelectString", A="Spelar ", B="Pausad ", bPickA=g.get("RoomPlaying"))
    title = g.op("SelectString", A="", B=net.join(g, [g.get("FilmTitle"), "\n"]), bPickA=net.empty(g, g.get("FilmTitle")))
    line = net.join(g, [title, state, clock(g, position), who])
    film_text = g.op("SelectString", A=g.get("FilmWords"), B=line, bPickA=g.op("EqualEqual_IntInt", A=g.get("FilmState"), B=2))
    film = g.op("BooleanAND", A=g.get("Shared"), B=g.op("Not_PreBool", A=net.empty(g, g.get("RoomVideo"))))
    text = g.op("SelectString", A=film_text, B="", bPickA=film)
    text = g.op("SelectString", A=g.get("Notice"), B=text, bPickA=g.op("Less_DoubleDouble", A=now, B=g.get("NoticeUntil")))
    shown = local_value(g, "Shown", pp.STRING, text)
    g.run("TextRenderComponent:K2_SetText", g.get("Caption"), Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=shown))


def install(bp, programmes):
    me = pp.class_path(bp.get_path_name().split(".")[0]) + ":"
    send_graph(bp)
    say_graph(bp)
    refused_graph(bp, me)
    share_graph(bp, me)
    film_graphs(bp, me)
    tv_chooser.install(bp, me)  # #3016 (Apply lets go and updates the dialog through it)
    apply_graph(bp, me, programmes)
    read_graph(bp, me)
    caption_graph(bp)
