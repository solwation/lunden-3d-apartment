"""Game side of the revision-checked furniture edit exchange (#2339, #2647).

Every movable piece has its own receiver actor. The controller and the shared chat reach whichever receiver
GetActorOfClass returns; those entry points forward to the one receiver marked IsHub, which dispatches to the
others (`Receivers`). Notices are written to every receiver, so any of them shows the latest status."""

import build_network as network
from build_network_peers import local_value, split, string_eq
import player_parts as pp

S, K, T = network.S, network.K, network.T
CLS = pp.class_path("/Game/Lunden/Furniture/BP_LundenFurnitureLayout")
ME = CLS + ":"
NET = pp.class_path(network.COMPONENT) + ":"
FUNCTIONS = ("PieceState", "SetStatus", "SetEditing", "SendEdit", "PollEdit", "AcceptEdit", "RunCommand",
             "FurnitureCommand", "Notice")
# What one receiver reads from another (a member variable node of the Blueprint's own class has no target pin).
STATE = (("FurnitureActor", "actor"), ("PreviewRoot", "actor"), ("FurnitureParts", "actors"), ("Anchor", "int"),
         ("FurnitureId", "string"), ("BaseDrop", "real"), ("PieceRevision", "int64"), ("FabricPreview", "string"),
         ("FabricActor", "actor"), ("Previewing", "bool"), ("SupportMin", "vec"), ("SupportMax", "vec"),
         ("FloorZ", "real"), ("FloorRest", "real"), ("OnRugs", "bool"), ("Stored", "bool"),
         ("PieceName", "string"), ("Level", "int"))  # (#2845: groups in turn)
VARIABLES = {
    "EditToken": pp.STRING, "EditStart": pp.REAL, "Editing": pp.BOOL,
    "StatusText": pp.STRING, "StatusAt": pp.REAL,
}
MESSAGES = {
    "unlocked": "Möblering är aktiv. Sikta på en möbel, tavla eller spegel och välj den. K konfigurerar den, L ställer undan den och B öppnar Förrådet.",
    "locked": "Ommöblering avslutad.",
    "denied": "Möbleringen kunde inte låsas upp.",
    "applied": "Möbleringen är sparad och delas med alla.",
    "conflict": "Någon annan ändrade möbleringen. Försök igen.",
    "invalid": "Platsen kunde inte sparas.",
    "retry": "Möbleringen kunde inte sparas. Kontrollera anslutningen och försök igen.",
}


def shown(g, actor):
    """Is another actor shown? An Actor graph's own bHidden getter always means self (build_curtains.py lamp_visibility)."""
    import build_curtains
    if not pp.ASSETS.does_asset_exist(build_curtains.VISIBILITY):  # (a first import: build_curtains.py stamps it later)
        build_curtains.lamp_visibility("")
    return g.pure(pp.class_path(build_curtains.VISIBILITY) + ":IsLampVisible", result="Visible", Lamp=actor)


def remote(g, target, name):
    """`name` of the receiver `target`, through its PieceState call (stepped into the chain here)."""
    return pp.out(g.node_of(ME + "PieceState", target=target), "Its" + name)


def build_access(bp):
    import unreal as u
    kinds = {"actor": pp.BP.get_object_reference_type(u.Actor.static_class()), "int": pp.INT, "string": pp.STRING,
             "real": pp.REAL, "int64": pp.BP.get_basic_type_by_name("int64"), "bool": pp.BOOL, "vec": pp.VEC}
    kinds["actors"] = pp.array(kinds["actor"])
    # Output names must differ from the member variables they return. Not pure: a pure call to the Blueprint's own
    # function has no target pin (verified on 5.8.4), so it could only read itself.
    g, _ = pp.function(bp, "PieceState", outputs=[("Its" + name, kinds[kind]) for name, kind in STATE])
    g.ret(**{"Its" + name: g.get(name) for name, _ in STATE})
    g, p = pp.function(bp, "SetStatus", [("Text", pp.STRING), ("At", pp.REAL)])
    g.set("StatusText", p["Text"])
    g.set("StatusAt", p["At"])
    g, p = pp.function(bp, "SetEditing", [("On", pp.BOOL)])
    g.set("Editing", p["On"])


def connection(g):
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    return network.component(g, pawn, network.COMPONENT)


def build_request(bp):
    g, p = pp.function(bp, "Notice", [("Text", pp.STRING)])
    g.set("StatusText", p["Text"])
    g.set("StatusAt", g.pure("GameplayStatics:GetRealTimeSeconds"))
    other, _, _ = g.loop(g.get("Receivers"))
    g.run(ME + "SetStatus", target=other, Text=p["Text"], At=g.pure("GameplayStatics:GetRealTimeSeconds"))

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



def hub(g):
    return g.get("Hub")


def build_results(bp):
    g, p = pp.function(bp, "AcceptEdit", [("Result", pp.STRING)])
    for index, (result, message) in enumerate(MESSAGES.items(), 1):
        next_result = g.branch(string_eq(g, p["Result"], result))
        if result in ("unlocked", "locked", "denied"):
            # Only the hub holds the unlocked state; a piece's own write can still lose the credential.
            g.run(ME + "SetEditing", target=hub(g), On=result == "unlocked")
        if result in ("applied", "conflict"):
            g.run(ME + "SyncFurnitureLayout", target=hub(g))
            g.run(ME + "SyncFabric", target=hub(g))
        if result in ("locked", "denied", "applied", "retry", "conflict", "invalid"):
            g.run(ME + "CancelPreview")
            g.run(ME + "CancelFabric")
            g.run(ME + "ConfigEnd", target=hub(g))  # #3496, after SyncFabric: what was saved stays
        if result == "applied":  # #3485: "... ligger nu i Förrådet."
            message = g.op("SelectString", A=message, B=g.get("DoneText"), bPickA=network.empty(g, g.get("DoneText")))
        g.run(ME + "Notice", Text=message)
        g.set("DoneText", "")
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
    packet = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet")
    # #3496: the answer to `form` has more lines, which the hub's Konfigurera reads (furniture_configure.py)
    fields = split(g, g.item(split(g, packet, "\n"), 0), "\t")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=fields), B=2))
    g.branch(string_eq(g, g.item(fields, 0), g.get("EditToken")))
    g.set("EditToken", "")
    # (kept in a local: the string table is read again by the next question)
    answer = local_value(g, "Answer", pp.STRING, packet)
    verdict = local_value(g, "Verdict", pp.STRING, g.item(fields, 1))
    other = g.branch(string_eq(g, verdict, "form"))
    g.run(ME + "ApplyForm", Packet=answer)
    g.fork(other, 340).run(ME + "AcceptEdit", Result=verdict)

    g, p = pp.function(bp, "RunCommand", [("Argument", pp.STRING)])
    argument = g.pure(S + "TrimTrailing", SourceString=g.pure(S + "Trim", SourceString=p["Argument"]))
    unlock = g.branch(string_eq(g, argument, "av"))
    g.run(ME + "SendEdit", Verb="lock", Argument="")
    g = g.fork(unlock, 380)
    rest = g.branch(g.get("Editing"))
    cancel = g.branch(string_eq(g, argument, "avbryt"))
    piece, _, done = g.loop(g.get("Receivers"))
    g.run(ME + "CancelPreview", target=piece)
    g.run(ME + "CancelFabric", target=piece)
    g.fork(done, 600).run(ME + "Notice", Text="Förhandsvisningen avbröts.")
    fabric = g.fork(cancel, 760)
    exact = string_eq(fabric, argument, "tyg")
    with_name = fabric.pure(S + "StartsWith", SourceString=argument, InPrefix="tyg ")
    bed = fabric.pure(S + "StartsWith", SourceString=argument, InPrefix="säng")
    other = fabric.branch(fabric.op("BooleanOR", A=bed, B=fabric.op("BooleanOR", A=exact, B=with_name)))
    # #3496: without a name they open Konfigurera; with one they choose directly, a shortcut for whoever types
    bare = fabric.branch(fabric.op("BooleanOR", A=exact, B=string_eq(fabric, argument, "säng")))
    fabric.run(ME + "ShowConfigure", Id="")
    fabric = fabric.fork(bare, 900)
    color = fabric.op("SelectString", A=argument, B=fabric.pure(S + "RightChop", SourceString=argument, Count=3), bPickA=bed)
    textile, _, _ = fabric.loop(fabric.get("Receivers"))
    fabric.branch(fabric.pure(K + "IsValid", Object=remote(fabric, textile, "FabricActor")))
    fabric.run(ME + "SelectFabric", target=textile, Input=color)
    # Rotating and restoring act on the receiver whose piece is being previewed (src/rearrange.js rotate,
    # restoreOriginal); without a selection they explain what to do.
    y = 980
    nxt = other
    for word, function in (("vrid", "RotatePreview"), ("återställ", "RestorePiece")):
        c = g.fork(nxt, y)
        nxt = c.branch(string_eq(c, argument, word))
        piece, _, done = c.loop(c.get("Receivers"))
        c.branch(remote(c, piece, "Previewing"))
        c.run(ME + function, target=piece)
        c.ret()
        c.fork(done, y + 140).run(ME + "Notice", Text="Välj en möbel först.")
        y += 320
    # #3485: Förrådet (furniture_store.py)
    c = c.fork(nxt, y)
    nxt = c.branch(string_eq(c, argument, "förråd"))
    c.run(ME + "StoreCommand")
    c = c.fork(nxt, y + 200)
    named = c.pure(S + "StartsWith", SourceString=argument, InPrefix="ta ")
    nxt = c.branch(c.op("BooleanOR", A=string_eq(c, argument, "ta"), B=named))
    c.run(ME + "TakeCommand", Name=c.pure(S + "Trim", SourceString=c.pure(S + "RightChop", SourceString=argument, Count=2)))
    y += 460
    c = c.fork(nxt, y)
    nxt = c.branch(string_eq(c, argument, "konfigurera"))  # #3496
    c.run(ME + "ShowConfigure", Id="")
    y += 260
    help_text = c.fork(nxt, y)
    help_text.run(ME + "Notice", Text="Använd E för att välja eller placera. Använd vrid för att vrida, återställ för "
                  "originalplatsen, L för att ställa undan, B för Förrådet, K för att konfigurera eller avbryt för att lämna förhandsvisningen.")
    idle = g.fork(rest, y + 260)
    empty = idle.branch(network.empty(idle, argument))
    idle.run(ME + "Notice", Text="Möblering är låst.")
    idle.fork(empty, y + 500).run(ME + "SendEdit", Verb="unlock", Argument=argument)

    # The shared chat reaches whichever receiver GetActorOfClass returns (build_network_shared.py).
    g, p = pp.function(bp, "FurnitureCommand", [("Argument", pp.STRING)])
    here = g.branch(g.get("IsHub"))
    g.run(ME + "RunCommand", Argument=p["Argument"])
    g.fork(here, 260).run(ME + "RunCommand", target=hub(g), Argument=p["Argument"])
