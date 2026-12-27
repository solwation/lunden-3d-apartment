"""#2691: the Lime computer shared through the room, in BP_LundenLime (build_clubhouse_blocks.py).

The room owns each computer (#1577, cloudflare/cinema.js RoomCinema per COMPUTER_MEDIA station; src/computerhub.js
ComputerHub, src/cinemaplayer.js). The launcher (unreal/Launcher/SharedComputers.cs) writes the room's last state of each
computer the game stands by into the peers table's `Shared` rows, takes `shared\\tpc\\tscreen\\tk\\tq[\\targ]` requests
and the controller's Klossar picture `shared\\tscr\\tscreen\\tblocks\\t…` from the game's packets:
  pc screen q owner power app name                                  (owner 0 nobody / 1 us / 2 another player)
  pcscr screen n cells piece turn x y next score lines level mode   (the owner's fresh picture: #2241 ScreenFeed)
  seq pcno screen why                                               (a refusal of our own command, an event row)
While a row has come (Shared):
  * the monitor is the room's: dark while switched off (ComputerHub.syncPower), else the chosen app's card, another
    player's Klossar drawn from their picture (ScreenFeed.current), or our own game;
  * E switches an off computer on (ComputerHub.show → requestPower), takes control when it is free (the panel's claim)
    and starts Klossar there; another player's control is refused with the web's words; E again leaves and lets go
    (CinemaPlayer.close);
  * in control, 1 / 2 choose the start page or Klossar (the app buttons) and 0 switches the computer off ("Stäng av
    datorn"); the room's answer, not the key, changes the monitor; #3221: 4 YouTube and its film (lime_youtube.py);
  * while we play Klossar our picture goes out at most SCREEN_SHARE.hz a second (the launcher paces and numbers it).
Without the launcher or the room Lime stays the local Klossar computer it was (#2353).
"""

import player_parts as pp
import build_network as net
from build_network_peers import local_value, split, string_eq, STRINGS

S, A, TABLE = "KismetStringLibrary:", "KismetArrayLibrary:", "KismetStringTableLibrary:"
NET = pp.class_path(net.COMPONENT)
STATION = "pc-lime"                # (#2693: each station actor has its own `Station`; Lime is this one)
FIELDS, PICTURE = 7, 13
NOTICE_SECONDS = 3.0               # how long a notice stays on the monitor (the web's badge; *guess*)
FRAME_SECONDS = .25                # 1 / SCREEN_SHARE.hz
KEY_SECONDS = 1.0                  # the same picture again (the launcher keeps it while offered and sends it every keyMs)
# CinemaPlayer.receive's status words for a refusal (place: datorskärmen) and ComputerHub's line for another controller
REFUSALS = {"off": "Starta datorn först.", "owned": "Någon annan styr skärmen just nu.",
            "owner": "Bara den som styr får ändra filmen.", "stale": "Filmen har ändrats. Försök igen.",
            "away": "Gå fram till datorskärmen för att välja film.", "empty": "Bion kunde inte ändras."}
IN_USE = " använder datorn."
# drawComputerMenu / ARCADE titles of the computer's apps (src/snakeview.js, src/computerhub.js)
TITLES = {"menu": "STARTSIDA", "youtube": "YOUTUBE", "snake": "ORMSTRIDEN", "blocks": "KLOSSAR", "meteors": "METEORITER",
          "nes": "NES"}


# the in-control keys on the start page (row on the monitor, keyboard words, pad words; build_clubhouse_blocks.CONTROLS)
KEYS = ((.43, "2 · Spel · Klossar", "Styrkors höger · Klossar"), (.51, "3 · Spel · Meteoriter", "Styrkors ned · Meteoriter"),  # #2694
        (.59, "4 · YouTube · välj film", "Y · YouTube · välj film"),  # #3221 (lime_youtube)
        (.67, "1 · Startsida", "Styrkors vänster · startsida"),
        (.75, "0 · Stäng av datorn", "Styrkors upp · stäng av datorn"), (.83, "E · Lämna datorn", "X · lämna datorn"))


def variables():
    return {"Station": pp.STRING, "Shared": pp.BOOL, "RoomQ": pp.INT, "RoomOwner": pp.INT, "RoomPower": pp.BOOL, "RoomApp": pp.STRING,
            "RoomName": pp.STRING, "LastPacket": pp.STRING, "LastNo": pp.INT, "SawRow": pp.BOOL, "SawPicture": pp.BOOL,
            "WantControl": pp.BOOL, "ReleaseSent": pp.BOOL, "Watching": pp.BOOL, "FeedN": pp.INT,
            "Notice": pp.STRING, "NoticeUntil": pp.REAL, "NoticeShown": pp.BOOL, "Said": pp.STRING, "SentRoom": STRINGS,
            "LastFrame": pp.STRING, "FrameAt": pp.REAL, "FramesSent": pp.INT, "AskedQ": pp.INT, "AskedAt": pp.REAL}


EDITABLE = ("Station", "Shared", "RoomOwner", "RoomPower", "RoomApp", "Watching", "Said", "FramesSent")


def _int(g, value):
    return g.pure(S + "Conv_StringToInt", InString=value)


def _transport(g):
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    return pp.cast_component(g, found, net.COMPONENT)


def _online(g, transport):
    return g.op("BooleanAND", A=g.op("Not_PreBool", A=net.empty(g, g.get("SessionPath", NET, transport))),
                B=g.op("Not_PreBool", A=g.get("Away", NET, transport)))


def _side(g):
    """A Sequence: the returned chain runs first, `g` goes on after it (an independent `if` block)."""
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 450)


def _owner(g, value):
    return g.op("EqualEqual_IntInt", A=g.get("RoomOwner"), B=value)


def _write(g, packet):
    transport = _transport(g)
    return g.pure(NET + ":WritePacket", transport, result="Written", Packet=packet), transport


def basic_graphs(bp, me):
    """SendRoom, Say, Refused, ChooseApp, PowerOff, ClearFeed and Feed: called from the input and session graphs."""
    g, p = pp.function(bp, "SendRoom", [("Kind", pp.STRING), ("Args", pp.STRING)], [("Sent", pp.BOOL)])
    transport = _transport(g)
    g.fork(g.branch(g.op("BooleanAND", A=_online(g, transport), B=g.get("Shared"))), g.y + 500).ret(Sent=False)
    head = net.join(g, ["shared", "pc", g.get("Station"), p["Kind"], g.pure(S + "Conv_IntToString", InInt=g.get("RoomQ"))], "\t")
    command = local_value(g, "Command", pp.STRING, g.op("SelectString", A=head, B=net.join(g, [head, p["Args"]], "\t"),
                                                         bPickA=net.empty(g, p["Args"])))
    written = g.pure(NET + ":WritePacket", transport, result="Written", Packet=command)
    g.fork(g.branch(written), g.y + 700).ret(Sent=False)
    g.run(A + "Array_Add", TargetArray=g.get("SentRoom"), NewItem=command)
    g.ret(Sent=True)

    g, p = pp.function(bp, "Say", [("Words", pp.STRING)])
    g.set("Notice", p["Words"])
    g.set("Said", p["Words"])
    g.set("NoticeShown", True)
    g.set("NoticeUntil", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=NOTICE_SECONDS))
    g.run(me + "DrawMonitor")

    g, p = pp.function(bp, "Refused", [("Why", pp.STRING)])
    g.set("WantControl", False)
    text = REFUSALS["empty"]
    for key, value in REFUSALS.items():
        text = g.op("SelectString", A=value, B=text, bPickA=string_eq(g, p["Why"], key))
    g.run(me + "Say", Words=text)

    # the app buttons and "Stäng av datorn": only the controller, only through the room
    g, p = pp.function(bp, "ChooseApp", [("App", pp.STRING)])
    g.branch(g.op("BooleanAND", A=g.get("Shared"), B=_owner(g, 1)))
    g.branch(g.pure(S + "NotEqual_StrStr", A=p["App"], B=g.get("RoomApp")))
    g.run(me + "SendRoom", Kind="app", Args=p["App"])

    g, _ = pp.function(bp, "PowerOff")
    g.branch(g.op("BooleanAND", A=g.get("Shared"), B=_owner(g, 1)))
    g.run(me + "SendRoom", Kind="power", Args="0")

    g, _ = pp.function(bp, "ClearFeed")
    s = _side(g)  # #2695: a watched Meteoriter picture is forgotten too (our own round is never a feed)
    s.branch(s.op("BooleanAND", A=s.get("Watching"), B=string_eq(s, s.get("FeedApp"), "meteors")))
    s.run(me + "MReset")
    g.set("FeedApp", "")
    g.set("Watching", False)
    i, done = g.count(0, 199)
    g.run(A + "Array_Set", TargetArray=g.get("Cells"), Index=i, Item=0, bSizeToFit=False)
    g = g.fork(done, g.y + 400)
    for name, value in (("Running", False), ("GameOver", False), ("Piece", -1), ("Score", 0), ("Lines", 0), ("Level", 1)):
        g.set(name, value)

    # Feed(Fields): another player's newest picture (a `pcscr` row), drawn with our own Klossar drawing
    g, p = pp.function(bp, "Feed", [("Fields", STRINGS)])
    f = p["Fields"]
    cells = local_value(g, "Board", pp.STRING, g.item(f, 3))
    i, done = g.count(0, 199)
    g.run(A + "Array_Set", TargetArray=g.get("Cells"), Index=i, bSizeToFit=False,
          Item=_int(g, g.pure(S + "GetSubstring", SourceString=cells, StartIndex=i, Length=1)))
    g = g.fork(done, g.y + 400)
    for index, name in ((2, "FeedN"), (4, "Piece"), (5, "Turn"), (6, "PieceX"), (7, "PieceY"), (8, "Next"), (9, "Score"),
                        (10, "Lines"), (11, "Level")):
        g.set(name, _int(g, g.item(f, index)))
    g.set("Running", string_eq(g, g.item(f, 12), "r"))
    g.set("GameOver", string_eq(g, g.item(f, 12), "o"))
    g.set("Watching", True)
    g.set("FeedApp", "blocks")  # #2695
    g.run(me + "DrawMonitor")


def frame_graph(bp, me):
    """ShareFrame(): while we play Klossar on the shared computer, our picture for the launcher (ComputerHub.shareFrame)."""
    g, _ = pp.function(bp, "ShareFrame")
    g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("Shared"), B=_owner(g, 1)),
                  B=g.op("BooleanAND", A=g.get("RoomPower"), B=string_eq(g, g.get("RoomApp"), "blocks"))))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("FrameAt")), B=FRAME_SECONDS))
    cells = local_value(g, "Board", pp.STRING, "")
    value, _, done = g.loop(g.get("Cells"))
    setter = g.at(g.g.add_set_local_variable_node("Board"))
    g.step(setter)
    pp.feed(setter, "Board", g.pure(S + "Concat_StrStr", A=pp.out(g.at(g.g.add_get_local_variable_node("Board")), "Board"),
                                    B=g.pure(S + "Conv_IntToString", InInt=g.op("Clamp", Value=value, Min=0, Max=7))))
    g = g.fork(done, g.y + 400)
    board = pp.out(g.at(g.g.add_get_local_variable_node("Board")), "Board")
    mode = g.op("SelectString", A="r", B=g.op("SelectString", A="o", B="i", bPickA=g.get("GameOver")), bPickA=g.get("Running"))
    piece = g.op("SelectInt", A=g.get("Piece"), B=-1, bPickA=g.get("Running"))
    numbers = [g.pure(S + "Conv_IntToString", InInt=v) for v in
               (piece, g.get("Turn"), g.get("PieceX"), g.get("PieceY"), g.get("Next"), g.get("Score"), g.get("Lines"), g.get("Level"))]
    frame = local_value(g, "Frame", pp.STRING, net.join(g, ["shared", "scr", g.get("Station"), "blocks", board, *numbers, mode], "\t"))
    later = g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("FrameAt")), B=KEY_SECONDS)
    g.branch(g.op("BooleanOR", A=g.pure(S + "NotEqual_StrStr", A=frame, B=g.get("LastFrame")), B=later))
    written, _ = _write(g, frame)
    g.branch(written)
    g.set("LastFrame", frame)
    g.set("FrameAt", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("FramesSent", g.op("Add_IntInt", A=g.get("FramesSent"), B=1))


def apply_graph(bp, me):
    """Apply(Fields): a new revision of the room's computer (CinemaPlayer.receive / ComputerHub.syncPower and controls)."""
    g, p = pp.function(bp, "Apply", [("Fields", STRINGS)])
    f = p["Fields"]
    g.set("RoomQ", _int(g, g.item(f, 2)))
    g.set("RoomOwner", _int(g, g.item(f, 3)))
    g.set("RoomPower", string_eq(g, g.item(f, 4), "1"))
    g.set("RoomApp", g.item(f, 5))
    g.set("RoomName", net.replace(g, g.item(f, 6), [("%22", '"'), ("%27", "'"), ("%5C", "\\"), ("%25", "%")]))
    g.run(me + "FilmApply", Fields=f)  # #3221: the YouTube app's film (lime_youtube)
    # our claim answered: in control we play (Lime opens Klossar); another player came first: the web's line
    # (#3221: a computer showing YouTube keeps it: the start page offers its film dialog)
    s = _side(g)
    s.branch(s.op("BooleanAND", A=s.get("WantControl"), B=_owner(s, 1)))
    s.set("WantControl", False)
    s.set("ReleaseSent", False)
    s.run(me + "BeginSession")
    s.branch(s.pure(S + "NotEqual_StrStr", A=s.get("RoomApp"), B="youtube"))
    s.run(me + "ChooseApp", App="blocks")
    s = _side(g)
    s.branch(s.op("BooleanAND", A=s.get("WantControl"), B=_owner(s, 2)))
    s.set("WantControl", False)
    s.run(me + "Say", Words=net.join(s, [s.get("RoomName"), IN_USE]))
    # control lost or the computer switched off: the game stops here (ComputerHub.update closes the panel)
    s = _side(g)
    s.branch(s.op("BooleanAND", A=s.get("Session"),
                  B=s.op("BooleanOR", A=s.op("Not_PreBool", A=_owner(s, 1)), B=s.op("Not_PreBool", A=s.get("RoomPower")))))
    s.run(me + "EndSession")
    # another app chosen while a round runs: the round ends (ComputerHub.stopInput → arcadeEnd)
    s = _side(g)
    s.branch(s.op("BooleanAND", A=s.op("BooleanAND", A=s.get("Session"), B=s.get("Running")),
                  B=s.pure(S + "NotEqual_StrStr", A=s.get("RoomApp"), B="blocks")))
    s.run(me + "EndRound")
    # in control without playing (a reconnect, a refused start): let go once (CinemaPlayer.receive: owns && !wantsControl)
    s = _side(g)
    # (#3221: the film dialog keeps control while it is open: lime_youtube / tv_chooser.LetGo)
    keep = s.branch(s.op("BooleanAND", A=s.op("BooleanAND", A=_owner(s, 1), B=s.op("Not_PreBool", A=s.get("WantsControl"))),
                         B=s.op("BooleanAND", A=s.op("Not_PreBool", A=s.get("Session")), B=s.op("Not_PreBool", A=s.get("WantControl")))))
    s.branch(s.op("Not_PreBool", A=s.get("ReleaseSent")))
    s.set("ReleaseSent", True)
    s.run(me + "SendRoom", Kind="release", Args="")
    s.fork(keep, s.y + 300).set("ReleaseSent", False)
    # nobody else's game to watch any more (#2695: or another app than the watched picture's)
    s = _side(g)
    s.branch(s.op("BooleanAND", A=s.get("Watching"), B=s.op("BooleanOR", A=s.op("Not_PreBool", A=_owner(s, 2)),
                                                            B=s.pure(S + "NotEqual_StrStr", A=s.get("RoomApp"), B=s.get("FeedApp")))))
    s.run(me + "ClearFeed")
    g.run(me + "DrawMonitor")


def read_graph(bp, me):
    """ReadRoom(): every tick, the launcher's `Shared` rows: Lime's row, its owner's picture and our refusals."""
    g, _ = pp.function(bp, "ReadRoom")
    transport = _transport(g)
    off = g.fork(g.branch(_online(g, transport)), g.y + 500)
    off.branch(off.get("Shared"))
    off.set("Shared", False)
    off.set("WantControl", False)
    off.set("LastPacket", "")
    off.run(me + "ClearFeed")
    off.run(me + "DrawMonitor")
    packet = local_value(g, "Packet", pp.STRING, g.pure(TABLE + "GetTableEntrySourceString",
                                                         TableId=g.get("PeerTableId", NET, transport), Key="Shared"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastPacket")))
    g.set("LastPacket", packet)
    g.set("SawRow", False)
    g.set("SawPicture", False)
    for name in ("TopBoards", "TopNames", "TopScores", "TopMe"):  # #2695: the shared lists of this table
        g.run(A + "Array_Clear", TargetArray=g.get(name))
    rows = local_value(g, "Rows", STRINGS, split(g, packet, "\n"))
    row, _, done = g.loop(rows)
    fields = local_value(g, "Fields", STRINGS, split(g, row, "\t"))
    count = local_value(g, "Count", pp.INT, g.pure(A + "Array_Length", TargetArray=fields))
    s = _side(g)
    s.branch(s.op("BooleanAND", A=s.pure(S + "StartsWith", SourceString=row, InPrefix=net.join(s, ["pc\t", s.get("Station"), "\t"])),
                  B=s.op("GreaterEqual_IntInt", A=count, B=FIELDS)))
    s.set("SawRow", True)
    fresh = local_value(s, "Fresh", pp.BOOL, s.op("BooleanOR", A=s.op("Not_PreBool", A=s.get("Shared")),
                                                    B=s.op("NotEqual_IntInt", A=_int(s, s.item(fields, 2)), B=s.get("RoomQ"))))
    s.set("Shared", True)
    s.branch(fresh)
    # #3221: the film's fields (video, playing, position) after the name; a row without them has no film
    padded = local_value(s, "PcFields", STRINGS, split(s, s.pure(S + "Concat_StrStr", A=row, B="\t\t\t"), "\t"))
    s.run(me + "Apply", Fields=padded)
    s = _side(g)
    s.branch(s.op("BooleanAND", A=s.pure(S + "StartsWith", SourceString=row, InPrefix=net.join(s, ["pcscr\t", s.get("Station"), "\t"])),
                  B=s.op("EqualEqual_IntInt", A=count, B=PICTURE)))
    s.set("SawPicture", True)
    s.branch(s.op("BooleanAND", A=s.op("BooleanAND", A=_owner(s, 2), B=s.op("Not_PreBool", A=s.get("Session"))),
                  B=s.op("BooleanOR", A=s.op("BooleanOR", A=s.op("Not_PreBool", A=s.get("Watching")),
                                             B=s.pure(S + "NotEqual_StrStr", A=s.get("FeedApp"), B="blocks")),
                         B=s.op("NotEqual_IntInt", A=_int(s, s.item(fields, 2)), B=s.get("FeedN")))))
    s.run(me + "Feed", Fields=fields)
    # #2695: another controller's Meteoriter (lime_screens.FeedMeteors)
    s = _side(g)
    s.branch(s.op("BooleanAND", A=s.pure(S + "StartsWith", SourceString=row, InPrefix=net.join(s, ["pcmet\t", s.get("Station"), "\t"])),
                  B=s.op("EqualEqual_IntInt", A=count, B=16)))
    s.set("SawPicture", True)
    s.branch(s.op("BooleanAND", A=s.op("BooleanAND", A=_owner(s, 2), B=s.op("Not_PreBool", A=s.get("Session"))),
                  B=s.op("BooleanOR", A=s.op("BooleanOR", A=s.op("Not_PreBool", A=s.get("Watching")),
                                             B=s.pure(S + "NotEqual_StrStr", A=s.get("FeedApp"), B="meteors")),
                         B=s.op("NotEqual_IntInt", A=_int(s, s.item(fields, 2)), B=s.get("FeedN")))))
    s.run(me + "FeedMeteors", Fields=fields)
    # #2695: the games' shared top lists (lime_screens.ReadTop)
    s = _side(g)
    s.branch(s.op("BooleanAND", A=string_eq(s, s.item(fields, 0), "gtop"), B=s.op("GreaterEqual_IntInt", A=count, B=4)))
    s.run(me + "ReadTop", Fields=fields)
    g.branch(g.op("GreaterEqual_IntInt", A=count, B=4))
    seq = local_value(g, "Seq", pp.INT, _int(g, g.item(fields, 0)))
    g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=string_eq(g, g.item(fields, 1), "pcno"),
                                       B=string_eq(g, g.item(fields, 2), g.get("Station"))),
                  B=g.op("Greater_IntInt", A=seq, B=g.get("LastNo"))))
    g.set("LastNo", seq)
    g.run(me + "Refused", Why=g.item(fields, 3))
    d = g.fork(done, g.y + 900)
    s = _side(d)
    s.branch(s.op("BooleanAND", A=s.op("Not_PreBool", A=s.get("SawPicture")), B=s.get("Watching")))
    s.run(me + "ClearFeed")
    s.run(me + "DrawMonitor")
    d.branch(d.op("Not_PreBool", A=d.get("SawRow")))
    d.branch(d.get("Shared"))
    d.set("Shared", False)
    d.set("WantControl", False)
    d.run(me + "ClearFeed")
    d.run(me + "DrawMonitor")


def use_graph(bp, me):
    """Use(): E at Lime (ComputerHub.show, the panel's claim, CinemaPlayer.close); without the room the local game."""
    g, _ = pp.function(bp, "Use")
    local = g.fork(g.branch(g.get("Shared")), g.y + 600)
    # #3221: Laptopen without the room is the web's Klipp feed (lime_clips), not a local Klossar computer
    laptop = local.fork(local.branch(local.op("Not_PreBool", A=local.pure(me + "IsLaptop", result="Laptop"))), local.y + 300)
    laptop.run(me + "FeedUse")
    stop = local.fork(local.branch(local.get("Session")), local.y + 300)
    stop.run(me + "BeginSession")
    local.run(me + "EndSession")
    # one request per room state (ComputerHub.requestPower's pendingPower; the ordinary controller can repeat a press)
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("AskedQ"), B=g.get("RoomQ")),
                                        B=g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("AskedAt")), B=1.0))))
    # leaving: the game stops and control is let go
    playing = g.branch(g.op("Not_PreBool", A=g.get("Session")))
    leave = g.fork(playing, g.y + 300)
    leave.run(me + "EndSession")
    leave.set("AskedQ", leave.get("RoomQ"))
    leave.set("AskedAt", leave.pure("GameplayStatics:GetTimeSeconds"))
    leave.branch(_owner(leave, 1))
    leave.set("ReleaseSent", True)
    leave.run(me + "SendRoom", Kind="release", Args="")
    # an off computer is switched on first; then E again opens it
    on = g.branch(g.get("RoomPower"))
    o = g.fork(on, g.y + 600)
    o.set("AskedQ", o.get("RoomQ"))
    o.set("AskedAt", o.pure("GameplayStatics:GetTimeSeconds"))
    o.run(me + "SendRoom", Kind="power", Args="1")
    other = g.branch(g.op("Not_PreBool", A=_owner(g, 2)))
    g.fork(other, g.y + 900).run(me + "Say", Words=net.join(g, [g.get("RoomName"), IN_USE]))
    mine = g.branch(g.op("Not_PreBool", A=_owner(g, 1)))
    m = g.fork(mine, g.y + 1200)
    m.run(me + "BeginSession")
    m.run(me + "ChooseApp", App="blocks")
    g.set("WantControl", True)
    g.set("AskedQ", g.get("RoomQ"))
    g.set("AskedAt", g.pure("GameplayStatics:GetTimeSeconds"))
    g.run(me + "SendRoom", Kind="claim", Args="")


def notice_graph(bp, me):
    """NoticeTick(): the notice leaves the monitor after NOTICE_SECONDS."""
    g, _ = pp.function(bp, "NoticeTick")
    g.branch(g.op("BooleanAND", A=g.get("NoticeShown"),
                  B=g.op("GreaterEqual_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("NoticeUntil"))))
    g.set("NoticeShown", False)
    g.run(me + "DrawMonitor")
