"""The four billiard cues shared with the room (#2350): src/main.js thingShare.register `d<i>` (#1982) in BP_LundenBilliards.

The room's things protocol (cloudflare/things.js) decides who has a cue. Cue i hangs in rack slot i. Taking and putting
back a cue tells the room (`shared\\tth\\td<i>\\ttake|home`); the launcher's `th` rows (unreal/Launcher/SharedRoom.cs, the
same rows BPC_LundenSharedThings reads for the hand's things) say what the others did:
  th d<i> rev mode mine refused [x y z pitch yaw roll [slot]]
A cue another player holds is gone from the rack; one the web put in another slot (`slot`, the web's data) hangs there; one
laid anywhere else is shown where it lies and cannot be taken here (laying one down is not ported). `things <n>` counts the
welcomes: a new n is a new room state, where the cue we hold is taken again. Without the room the rack is local.
"""

import unreal as u

import player_parts as pp
import build_network as net
from build_network_peers import local_value, split, string_eq, STRINGS
import billiard_shared as share

S, A = "KismetStringLibrary:", "KismetArrayLibrary:"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
COUNT = 4  # src/config.js PLAYROOM.billiards.cueRack.count
ACTORS = pp.BP.get_array_type(pp.BP.get_object_reference_type(u.Actor.static_class()))
VARIABLES = {"RackCues": ACTORS, "RackHome": pp.array(pp.VEC), "CueIndex": pp.INT, "CueTaken": pp.array(pp.BOOL),
             "CueRev": pp.array(pp.INT), "CueWelcome": pp.STRING, "CuePacket": pp.STRING, "CueSent": STRINGS}


def defaults(cues):
    """The level instance's values; `cues` are the rack's four actors in slot order."""
    return {"RackCues": cues, "RackHome": [c.get_actor_location() for c in cues], "CueIndex": -1,
            "CueTaken": [False] * COUNT, "CueRev": [0] * COUNT}


def show_graph(bp):
    """ShowCue(K, Location, Rotation, Hidden): the rack's cue K (also where the web laid it)."""
    g, p = pp.function(bp, "ShowCue", [("K", pp.INT), ("Location", pp.VEC), ("Rotation", pp.ROT), ("Hidden", pp.BOOL)])
    cue = g.item(g.get("RackCues"), p["K"])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=cue))
    g.run("Actor:K2_SetActorLocationAndRotation", target=cue, NewLocation=p["Location"], NewRotation=p["Rotation"],
          bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", target=cue, bNewHidden=p["Hidden"])


def hang_graph(bp, base):
    """HangCue(K, Slot): cue K in rack slot Slot, hidden while it is the one in our hand."""
    g, p = pp.function(bp, "HangCue", [("K", pp.INT), ("Slot", pp.INT)])
    held = g.op("BooleanAND", A=g.get("HasCue"), B=g.op("EqualEqual_IntInt", A=p["K"], B=g.get("CueIndex")))
    g.run(base + "ShowCue", K=p["K"], Location=g.item(g.get("RackHome"), p["Slot"]),
          Rotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=0), Hidden=held)


def tell_graph(bp):
    """TellCue(Kind, K): take / home to the room, when in one."""
    g, p = pp.function(bp, "TellCue", [("Kind", pp.STRING), ("K", pp.INT)])
    transport = share._transport(g)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=transport))
    g.branch(share._online(g, transport))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(ROOM))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    room = pp.cast_component(g, found, ROOM)
    command = local_value(g, "Command", pp.STRING, net.join(g, [
        "shared\tth\td", g.pure(S + "Conv_IntToString", InInt=p["K"]), "\t", p["Kind"]]))
    g.run(pp.class_path(ROOM) + ":SendShared", room, Command=command)
    g.run(A + "Array_Add", TargetArray=g.get("CueSent"), NewItem=command)


def reset_graph(bp, base):
    """A new room state (or none): every cue at home, then the one we hold is ours again (ThingShare.welcome)."""
    g, _ = pp.function(bp, "ResetCues")
    k, done = g.count(0, COUNT - 1)
    g.run(A + "Array_Set", TargetArray=g.get("CueRev"), Index=k, Item=0, bSizeToFit=False)
    g.run(A + "Array_Set", TargetArray=g.get("CueTaken"), Index=k, Item=False, bSizeToFit=False)
    g.run(base + "HangCue", K=k, Slot=k)
    h = g.fork(done, 500)
    h.branch(h.get("HasCue"))
    h.run(base + "TellCue", Kind="take", K=h.get("CueIndex"))


def apply_graph(bp, base, half):
    """ApplyCue(Fields): one `th d<i> rev mode mine refused [pose [slot]]` row (main.js register `d<i>`, thingshare.js apply).
    `half` is half a cue in cm: the web's place is the butt, the rack actor's origin its middle."""
    g, p = pp.function(bp, "ApplyCue", [("Fields", STRINGS)])
    f = p["Fields"]
    ident = g.item(f, 1)
    g.branch(g.pure(S + "StartsWith", SourceString=ident, InPrefix="d"))
    k = local_value(g, "CueNumber", pp.INT, g.pure(S + "Conv_StringToInt", InString=g.pure(
        S + "GetSubstring", SourceString=ident, StartIndex=1, Length=3)))
    g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=k, B=0), B=g.op("Less_IntInt", A=k, B=COUNT)))
    rev = g.pure(S + "Conv_StringToInt", InString=g.item(f, 2))
    g.branch(g.op("Greater_IntInt", A=rev, B=g.item(g.get("CueRev"), k)))
    g.run(A + "Array_Set", TargetArray=g.get("CueRev"), Index=k, Item=rev, bSizeToFit=False)
    mode = local_value(g, "CueMode", pp.STRING, g.item(f, 3))
    mine = local_value(g, "CueMine", pp.BOOL, string_eq(g, g.item(f, 4), "1"))
    ours = local_value(g, "CueOurs", pp.BOOL, g.op("BooleanAND", A=g.get("HasCue"), B=g.op("EqualEqual_IntInt", A=k, B=g.get("CueIndex"))))
    other = g.branch(string_eq(g, mode, "held"))
    # held by somebody else: not in our rack; if we both took it at once, the room gave it to them
    g.branch(g.op("Not_PreBool", A=mine))
    g.run(A + "Array_Set", TargetArray=g.get("CueTaken"), Index=k, Item=True, bSizeToFit=False)
    lost = g.branch(ours)
    g.set("HasCue", False)
    g.set("CueIndex", -1)
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    pp.link(lost, pp.inp(after, "execute"))
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("RackCues"), k), bNewHidden=True)
    g = g.fork(other, 900)
    lying = g.branch(string_eq(g, mode, "world"))
    count = g.pure(A + "Array_Length", TargetArray=f)
    hung = g.branch(g.op("GreaterEqual_IntInt", A=count, B=13))
    # hung in another slot (the web's data is the slot's number): in the rack, takeable
    slot = g.op("Clamp", Value=g.pure(S + "Conv_StringToInt", InString=g.item(f, 12)), Min=0, Max=COUNT - 1)
    g.run(A + "Array_Set", TargetArray=g.get("CueTaken"), Index=k, Item=False, bSizeToFit=False)
    g.run(base + "HangCue", K=k, Slot=slot)
    laid = g.fork(hung, 1400)
    laid.branch(laid.op("GreaterEqual_IntInt", A=count, B=12))
    n = [laid.pure(S + "Conv_StringToDouble", InString=laid.item(f, i)) for i in range(6, 12)]
    turn = local_value(laid, "CueTurn", pp.ROT, laid.op("MakeRotator", Pitch=n[3], Yaw=n[4], Roll=n[5]))
    up = laid.op("GetUpVector", InRot=turn)
    middle = laid.op("Add_VectorVector", A=laid.op("MakeVector", X=n[0], Y=n[1], Z=n[2]),
                     B=laid.op("Multiply_VectorVector", A=up, B=laid.op("MakeVector", X=half, Y=half, Z=half)))
    at = local_value(laid, "CueMiddle", pp.VEC, middle)
    laid.run(A + "Array_Set", TargetArray=laid.get("CueTaken"), Index=k, Item=True, bSizeToFit=False)
    laid.run(base + "ShowCue", K=k, Location=at, Rotation=turn, Hidden=False)
    home = g.fork(lying, 2000)
    home.run(A + "Array_Set", TargetArray=home.get("CueTaken"), Index=k, Item=False, bSizeToFit=False)
    home.run(base + "HangCue", K=k, Slot=k)


def read_graph(bp, base):
    """Every frame: the launcher's `things` and `th d<i>` rows (a new packet only)."""
    g, _ = pp.function(bp, "ReadCues")
    transport = share._transport(g)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=transport))
    offline = g.branch(share._online(g, transport))
    packet = local_value(g, "Packet", pp.STRING, g.pure("KismetStringTableLibrary:GetTableEntrySourceString",
                                                         TableId=g.get("PeerTableId", share.NET, transport), Key="Shared"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("CuePacket")))
    g.set("CuePacket", packet)
    rows = local_value(g, "Rows", STRINGS, split(g, packet, "\n"))
    row, _, _ = g.loop(rows)
    fields = local_value(g, "Fields", STRINGS, split(g, row, "\t"))
    count = g.pure(A + "Array_Length", TargetArray=fields)
    welcome = g.branch(g.op("BooleanAND", A=string_eq(g, g.item(fields, 0), "things"), B=g.op("EqualEqual_IntInt", A=count, B=2)))
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(fields, 1), B=g.get("CueWelcome")))
    g.set("CueWelcome", g.item(fields, 1))
    g.run(base + "ResetCues")
    t = g.fork(welcome, 700)
    t.branch(t.op("BooleanAND", A=string_eq(t, t.item(fields, 0), "th"), B=t.op("GreaterEqual_IntInt", A=count, B=6)))
    t.run(base + "ApplyCue", Fields=fields)
    off = g.fork(offline, 1400)
    off.branch(off.pure(S + "NotEqual_StrStr", A=off.get("CueWelcome"), B=""))
    off.set("CueWelcome", "")
    off.set("CuePacket", "")
    off.run(base + "ResetCues")


def install(bp, base, contract):
    show_graph(bp)
    hang_graph(bp, base)
    tell_graph(bp)
    reset_graph(bp, base)
    apply_graph(bp, base, contract["constants"]["cueLength"] * 50)
    read_graph(bp, base)


def toggle_graph(g, base, empty):
    """The end of BP_LundenBilliards.ToggleCue: take the first cue in the rack, or put ours back (playroomcues.js)."""
    returning = g.branch(g.op("Not_PreBool", A=g.get("HasCue")))
    free = local_value(g, "FreeSlot", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("CueTaken"), ItemToFind=False))
    none = g.branch(g.op("GreaterEqual_IntInt", A=free, B=0))
    g.set("CueIndex", free)
    g.set("HasCue", True)
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("RackCues"), free), bNewHidden=True)
    g.run(base + "TellCue", Kind="take", K=free)
    g.fork(none, g.y + 400).run(base + "Notice", Text=empty)
    back = g.fork(returning, g.y + 800)
    k = local_value(back, "Returned", pp.INT, back.get("CueIndex"))
    back.set("HasCue", False)
    back.set("CueIndex", -1)
    back.run(base + "HangCue", K=k, Slot=k)
    back.run(base + "TellCue", Kind="home", K=k)
