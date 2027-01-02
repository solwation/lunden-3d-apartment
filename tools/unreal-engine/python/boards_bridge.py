"""#2343: the top lists from the launcher (unreal/Launcher/BoardsBridge.cs), for a widget with a ShowBoards(Status, Tasks, Medals):
the start menu (build_ui.py) and Topplistor (build_boards.py). The answer is a string table: Packet has the two first lists, and the
other keys are read from TableId once ShowBoards has come (TaskLooks, MedalLooks; Boards and Board.<id>, BoardLists.cs).
"""
import unreal as u

import player_parts as pp
from build_network import empty, join, replace
from build_network_peers import local_value, split, string_eq

SYS = "KismetSystemLibrary:"
TABLE = "KismetStringTableLibrary:"
TABLE_ASSET = "/Game/Lunden/UI/Boards/ST_LundenBoards"
FUNCTIONS = ("RequestBoards", "PollBoards")
VARIABLES = {"TableAsset": pp.BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
             "PendingResponse": pp.STRING, "NextPoll": pp.REAL, "Deadline": pp.REAL}


def use_table(bp):
    table = pp.ASSETS.load_asset(TABLE_ASSET)
    defaults = u.get_default_object(bp.generated_class())
    defaults.set_editor_property("TableAsset", table)
    defaults.set_editor_property("TableId", u.StringTableLibrary.get_table_id(table))


def bridge_functions(bp, me, words):
    """RequestBoards and PollBoards over the launcher's bridge; the widget `me` has ShowBoards(Status, Tasks, Medals) and
    the VARIABLES. `words`: what Status says while "waiting", and when it is "offline" or has "failed"."""
    def unavailable(g):
        g.set("PendingResponse", "")
        g.run(me + "ShowBoards", Status=words["failed"], Tasks="", Medals="")

    g, _ = pp.function(bp, "RequestBoards")
    g.branch(empty(g, g.get("PendingResponse")))
    parsed = g.node_of(SYS + "ParseParamValue", InString=g.pure(SYS + "GetCommandLine"), InParam="-LundenBoardsBridge=")
    offline = g.fork(g.branch(pp.out(parsed, "ReturnValue")), 500)
    offline.run(me + "ShowBoards", Status=words["offline"], Tasks="", Medals="")
    path = replace(g, pp.out(parsed, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    guid = g.pure("KismetGuidLibrary:NewGuid")
    key = local_value(g, "RequestId", pp.STRING, g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=guid))
    request = join(g, [path, "/boards-", key, ".csv"])
    result = join(g, [path, "/result-", key, ".csv"])
    g.run(me + "ShowBoards", Status=words["waiting"], Tasks="", Medals="")
    table = g.get("TableId")
    csv = 'Key,SourceString\n"Packet","snapshot"\n'
    unavailable(g.fork(g.branch(g.pure(TABLE + "ImportTableFromCSVString", TableId=table, CSVString=csv)), 900))
    unavailable(g.fork(g.branch(g.pure(TABLE + "ExportTableToCSVFile", TableId=table, Filename=request)), 1200))
    g.set("PendingResponse", result)
    g.set("NextPoll", 0)
    g.set("Deadline", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetRealTimeSeconds"), B=8))

    g, _ = pp.function(bp, "PollBoards")
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("PendingResponse"))))
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextPoll")))
    g.set("NextPoll", g.op("Add_DoubleDouble", A=now, B=.15))
    exists = g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("PendingResponse"))
    waiting = g.fork(g.branch(exists), 500)
    waiting.branch(waiting.op("GreaterEqual_DoubleDouble", A=now, B=waiting.get("Deadline")))
    unavailable(waiting)
    table = g.get("TableId")
    loaded = g.pure(TABLE + "ImportTableFromCSVFile", TableId=table, Filename=g.get("PendingResponse"))
    unavailable(g.fork(g.branch(loaded), 850))
    g.set("PendingResponse", "")
    packet = g.pure(TABLE + "GetTableEntrySourceString", TableId=table, Key="Packet")
    parts = split(g, packet, "\t")
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=parts)
    unavailable(g.fork(g.branch(g.op("EqualEqual_IntInt", A=count, B=3)), 1200))
    unavailable(g.fork(g.branch(string_eq(g, g.item(parts, 0), "ok")), 1500))
    g.run(me + "ShowBoards", Status="", Tasks=g.item(parts, 1), Medals=g.item(parts, 2))
