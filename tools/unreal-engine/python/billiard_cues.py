"""The four billiard cues shared with the room (#2350): src/main.js thingShare.register `d<i>` (#1982) in BP_LundenBilliards.

The room's things protocol (cloudflare/things.js) decides who has a cue. Cue i hangs in rack slot i. Taking and putting
back a cue tells the room (`shared\\tth\\td<i>\\ttake|home`); the launcher's `th` rows (unreal/Launcher/SharedRoom.cs, the
same rows BPC_LundenSharedThings reads for the hand's things) say what the others did:
  th d<i> rev mode mine refused [x y z pitch yaw roll [slot]]
A cue another player holds is gone from the rack; one the web put in another slot (`slot`, the web's data) hangs there; one
laid anywhere else is shown where it lies. E with a cue in hand, aimed at a floor or a top (not at a use target), lays it
there upright, as the web's placeAt (`put` to the room); E on a lying cue takes it up (CueKeys, beside the hand's own E,
which answers first). `things <n>` counts the
welcomes: a new n is a new room state, where the cue we hold is taken again. Without the room the rack is local.
"""

import unreal as u

import player_parts as pp
import build_network as net
import pad_input
from build_network_peers import local_value, split, string_eq, STRINGS
import billiard_shared as share

S, A = "KismetStringLibrary:", "KismetArrayLibrary:"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
FLAT = .9        # the least upward normal of a surface a cue is stood on (*guess*)
PICKED = 6.0     # cm: how near the view ray passes a lying cue for E to take it (*guess*; the web's pick box is 12 cm)
COUNT = 4  # src/config.js PLAYROOM.billiards.cueRack.count
ACTORS = pp.BP.get_array_type(pp.BP.get_object_reference_type(u.Actor.static_class()))
VARIABLES = {"RackCues": ACTORS, "RackHome": pp.array(pp.VEC), "CueIndex": pp.INT, "CueTaken": pp.array(pp.BOOL),
             "CueLying": pp.array(pp.BOOL), "CueRev": pp.array(pp.INT), "CueWelcome": pp.STRING, "CuePacket": pp.STRING, "CueSent": STRINGS}


def defaults(cues):
    """The level instance's values; `cues` are the rack's four actors in slot order."""
    return {"RackCues": cues, "RackHome": [c.get_actor_location() for c in cues], "CueIndex": -1,
            "CueTaken": [False] * COUNT, "CueLying": [False] * COUNT, "CueRev": [0] * COUNT}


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
    g.run(A + "Array_Set", TargetArray=g.get("CueLying"), Index=k, Item=False, bSizeToFit=False)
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
    g.run(A + "Array_Set", TargetArray=g.get("CueLying"), Index=k, Item=False, bSizeToFit=False)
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
    g.run(A + "Array_Set", TargetArray=g.get("CueLying"), Index=k, Item=False, bSizeToFit=False)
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
    laid.run(A + "Array_Set", TargetArray=laid.get("CueLying"), Index=k, Item=True, bSizeToFit=False)
    laid.run(base + "ShowCue", K=k, Location=at, Rotation=turn, Hidden=False)
    home = g.fork(lying, 2000)
    home.run(A + "Array_Set", TargetArray=home.get("CueTaken"), Index=k, Item=False, bSizeToFit=False)
    home.run(A + "Array_Set", TargetArray=home.get("CueLying"), Index=k, Item=False, bSizeToFit=False)
    home.run(base + "HangCue", K=k, Slot=k)


def lay_graph(bp, base, half):
    """LayCue(Point): the held cue stood upright at Point, turned with the view (holdable.js placeAt), and told as `put`."""
    g, p = pp.function(bp, "LayCue", [("Point", pp.VEC)])
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    view = g.call("KismetMathLibrary:BreakRotator")
    pp.feed(view, "InRot", g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    yaw = local_value(g, "CueYaw", pp.REAL, pp.out(view, "Yaw"))
    k = local_value(g, "Laid", pp.INT, g.get("CueIndex"))
    g.set("HasCue", False)
    g.set("CueIndex", -1)
    g.run(A + "Array_Set", TargetArray=g.get("CueTaken"), Index=k, Item=True, bSizeToFit=False)
    g.run(A + "Array_Set", TargetArray=g.get("CueLying"), Index=k, Item=True, bSizeToFit=False)
    g.run(base + "ShowCue", K=k, Location=g.op("Add_VectorVector", A=p["Point"], B=g.op("MakeVector", X=0, Y=0, Z=half)),
          Rotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw), Hidden=False)
    at = g.call("KismetMathLibrary:BreakVector")
    pp.feed(at, "InVec", p["Point"])
    numbers = [g.pure(S + "Conv_DoubleToString", InDouble=v) for v in (pp.out(at, "X"), pp.out(at, "Y"), pp.out(at, "Z"))]
    turned = g.pure(S + "Conv_DoubleToString", InDouble=yaw)
    g.run(base + "TellCue", Kind=net.join(g, ["put", *numbers, "0", turned, "0"], "\t"), K=k)


def take_graph(bp, base, half):
    """TakeLyingCue(Eye, Ahead, Reach) -> Took: the lying cue the view ray passes within PICKED of, into our hand."""
    g, p = pp.function(bp, "TakeLyingCue", [("Eye", pp.VEC), ("Ahead", pp.VEC), ("Reach", pp.REAL)], [("Took", pp.BOOL)])
    k, done = g.count(0, COUNT - 1)
    g.branch(g.item(g.get("CueLying"), k))
    at = g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("RackCues"), k))

    def parts(vector):
        node = g.call("KismetMathLibrary:BreakVector")
        pp.feed(node, "InVec", vector)
        return [pp.out(node, n) for n in "XYZ"]

    def math(op, a, b):
        return g.op(op + "_DoubleDouble", A=a, B=b)
    ex, ey, ez = parts(p["Eye"])
    dx, dy, dz = parts(p["Ahead"])
    cx, cy, cz = parts(at)
    flat = g.op("FMax", A=math("Add", math("Multiply", dx, dx), math("Multiply", dy, dy)), B=.0001)
    along = math("Divide", math("Add", math("Multiply", math("Subtract", cx, ex), dx), math("Multiply", math("Subtract", cy, ey), dy)), flat)
    ox = math("Subtract", math("Add", ex, math("Multiply", dx, along)), cx)
    oy = math("Subtract", math("Add", ey, math("Multiply", dy, along)), cy)
    off = math("Add", math("Multiply", ox, ox), math("Multiply", oy, oy))
    up = math("Subtract", math("Add", ez, math("Multiply", dz, along)), cz)
    near = g.op("BooleanAND", A=math("LessEqual", off, PICKED * PICKED), B=math("LessEqual", g.op("Abs", A=up), half))
    g.branch(g.op("BooleanAND", A=near, B=g.op("BooleanAND", A=math("Greater", along, 0), B=math("LessEqual", along, p["Reach"]))))
    g.set("CueIndex", k)
    g.set("HasCue", True)
    g.run(A + "Array_Set", TargetArray=g.get("CueTaken"), Index=k, Item=False, bSizeToFit=False)
    g.run(A + "Array_Set", TargetArray=g.get("CueLying"), Index=k, Item=False, bSizeToFit=False)
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("RackCues"), k), bNewHidden=True)
    g.run(base + "TellCue", Kind="take", K=k)
    g.ret(Took=True)
    g.fork(done, 900).ret(Took=False)


def keys_graph(bp, base):
    """CueKeys(): E (pad X) when the hand's own E did nothing this frame: lay the held cue, or take a lying one up."""
    g, _ = pp.function(bp, "CueKeys")
    controller = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=controller))
    g.branch(pad_input.key(g, controller, "E"))
    g.branch(g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", controller)))
    g.branch(g.op("Not_PreBool", A=g.pure("Controller:IsMoveInputIgnored", target=controller)))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    hand = pp.cast_component(g, found, HAND)

    def held(name):
        return g.get(name, pp.class_path(HAND), hand)
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("Greater_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=held("LastUse")), B=.0001))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    reach = held("Reach")
    taking = g.branch(g.get("HasCue"))
    far = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorVector", A=ahead, B=g.op("MakeVector", X=reach, Y=reach, Z=reach)))
    seen = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=eye, End=far, TraceChannel="TraceTypeQuery1",
                     bTraceComplex=False, DrawDebugType="None", bIgnoreSelf=True,
                     ActorsToIgnore=g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass="/Script/Engine.Pawn"))
    g.branch(pp.out(seen, "ReturnValue"))
    hit = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(seen, "OutHit"), pp.inp(hit, "Hit"))
    normal = g.call("KismetMathLibrary:BreakVector")
    pp.feed(normal, "InVec", pp.out(hit, "ImpactNormal"))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=pp.out(normal, "Z"), B=FLAT))
    # a use target's pick is a box: the table top is for strokes, not for the cue
    cast = g.named("Utilities|Casting|CastToBoxComponent")
    g.step(cast)
    pp.link(pp.out(hit, "HitComponent"), pp.inp(cast, "Object"))
    lay = g.fork(pp.out(cast, "CastFailed"), g.y + 300)
    lay.run(base + "LayCue", Point=pp.out(hit, "ImpactPoint"))
    t = g.fork(taking, g.y + 900)
    t.branch(t.op("BooleanAND", A=t.op("Less_IntInt", A=t.get("Held", pp.class_path(HAND), hand), B=0),
                  B=t.op("Not_PreBool", A=t.get("SheetHeld", pp.class_path(HAND), hand))))
    t.run(base + "TakeLyingCue", Eye=eye, Ahead=ahead, Reach=reach)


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
    half = contract["constants"]["cueLength"] * 50
    apply_graph(bp, base, half)
    lay_graph(bp, base, half)
    take_graph(bp, base, half)
    keys_graph(bp, base)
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
