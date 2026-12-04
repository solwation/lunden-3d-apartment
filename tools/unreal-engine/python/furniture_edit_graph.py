"""Game side of the revision-checked furniture edit exchange (#2339)."""

import build_network as network
from build_network_peers import local_value, split, string_eq
import player_parts as pp

S, K, T = network.S, network.K, network.T
ME = pp.class_path("/Game/Lunden/Furniture/BP_LundenFurnitureLayout") + ":"
NET = pp.class_path(network.COMPONENT) + ":"
FUNCTIONS = ("SendEdit", "PollEdit", "AcceptEdit", "FurnitureCommand", "Notice")
VARIABLES = {
    "EditToken": pp.STRING, "EditStart": pp.REAL, "Editing": pp.BOOL,
    "StatusText": pp.STRING, "StatusAt": pp.REAL,
}
MESSAGES = {
    "unlocked": "Möblering är aktiv. Sikta på växten och välj den.",
    "locked": "Ommöblering avslutad.",
    "denied": "Möbleringen kunde inte låsas upp.",
    "applied": "Möbleringen är sparad och delas med alla.",
    "conflict": "Någon annan ändrade möbleringen. Försök igen.",
    "invalid": "Platsen kunde inte sparas.",
    "retry": "Möbleringen kunde inte sparas. Kontrollera anslutningen och försök igen.",
}


def connection(g):
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    return network.component(g, pawn, network.COMPONENT)


def build_request(bp):
    g, p = pp.function(bp, "Notice", [("Text", pp.STRING)])
    g.set("StatusText", p["Text"])
    g.set("StatusAt", g.pure("GameplayStatics:GetRealTimeSeconds"))

    g, p = pp.function(bp, "SendEdit", [("Verb", pp.STRING), ("Argument", pp.STRING)])
    waiting = g.branch(network.empty(g, g.get("EditToken")))
    g.fork(waiting, 560).run(ME + "Notice", Text="Väntar på möbleringen…")
    transport = connection(g)
    available = g.branch(g.pure(K + "IsValid", Object=transport))
    g.fork(available, 780).run(ME + "Notice", Text="Delad möblering kräver anslutning.")
    token = local_value(g, "Token", pp.STRING, g.pure("KismetGuidLibrary:Conv_GuidToString",
                        InGuid=g.pure("KismetGuidLibrary:NewGuid")))
    packet = network.join(g, ["furniture-edit", token, p["Verb"], p["Argument"]], "\t")
    sent = g.branch(g.pure(NET + "WritePacket", target=transport, result="Written", Packet=packet))
    g.fork(sent, 1020).run(ME + "Notice", Text="Delad möblering kräver anslutning.")
    g.set("EditStart", g.pure("GameplayStatics:GetRealTimeSeconds"))
    g.set("EditToken", token)



def build_results(bp):
    g, p = pp.function(bp, "AcceptEdit", [("Result", pp.STRING)])
    for index, (result, message) in enumerate(MESSAGES.items(), 1):
        next_result = g.branch(string_eq(g, p["Result"], result))
        if result in ("unlocked", "locked", "denied"):
            g.set("Editing", result == "unlocked")
        if result in ("applied", "conflict"):
            g.run(ME + "SyncFurnitureLayout")
            g.run(ME + "SyncFabric")
        if result in ("locked", "denied", "applied", "retry", "conflict", "invalid"):
            g.run(ME + "CancelPreview")
            g.run(ME + "CancelFabric")
        g.run(ME + "Notice", Text=message)
        g = g.fork(next_result, index * 260)

    g, _ = pp.function(bp, "PollEdit")
    g.branch(g.op("Not_PreBool", A=network.empty(g, g.get("EditToken"))))
    age = g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetRealTimeSeconds"), B=g.get("EditStart"))
    valid = g.branch(g.op("Less_DoubleDouble", A=age, B=12.0))
    late = g.fork(valid, 340)
    late.set("EditToken", "")
    late.run(ME + "AcceptEdit", Result="retry")
    transport = connection(g)
    g.branch(g.pure(K + "IsValid", Object=transport))
    session = g.get("SessionPath", pp.class_path(network.COMPONENT), transport)
    g.branch(g.op("Not_PreBool", A=network.empty(g, session)))
    path = network.join(g, [session, "/furniture-edit.csv"])
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    table = g.get("LayoutTable")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=path))
    fields = split(g, g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet"), "\t")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=fields), B=2))
    g.branch(string_eq(g, g.item(fields, 0), g.get("EditToken")))
    g.set("EditToken", "")
    g.run(ME + "AcceptEdit", Result=g.item(fields, 1))

    g, p = pp.function(bp, "FurnitureCommand", [("Argument", pp.STRING)])
    argument = g.pure(S + "TrimTrailing", SourceString=g.pure(S + "Trim", SourceString=p["Argument"]))
    unlock = g.branch(string_eq(g, argument, "av"))
    g.run(ME + "SendEdit", Verb="lock", Argument="")
    g = g.fork(unlock, 380)
    rest = g.branch(g.get("Editing"))
    cancel = g.branch(string_eq(g, argument, "avbryt"))
    g.run(ME + "CancelPreview")
    g.run(ME + "CancelFabric")
    g.run(ME + "Notice", Text="Förhandsvisningen avbröts.")
    fabric = g.fork(cancel, 680)
    exact = string_eq(fabric, argument, "tyg")
    with_name = fabric.pure(S + "StartsWith", SourceString=argument, InPrefix="tyg ")
    other = fabric.branch(fabric.op("BooleanOR", A=exact, B=with_name))
    color = fabric.pure(S + "RightChop", SourceString=argument, Count=3)
    fabric.run(ME + "SelectFabric", Input=color)
    rotate = fabric.fork(other, 890)
    instructions = rotate.branch(string_eq(rotate, argument, "vrid"))
    rotate.run(ME + "RotatePreview")
    rotate.fork(instructions, 920).run(ME + "Notice", Text="Använd E för att välja eller placera. Använd tyg för att välja mattans tyg, vrid för växten eller avbryt för att lämna förhandsvisningen.")
    idle = g.fork(rest, 1180)
    empty = idle.branch(network.empty(idle, argument))
    idle.run(ME + "Notice", Text="Möblering är låst.")
    idle.fork(empty, 1420).run(ME + "SendEdit", Verb="unlock", Argument=argument)
