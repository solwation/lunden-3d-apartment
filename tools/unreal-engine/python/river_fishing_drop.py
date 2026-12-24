"""#2698 / #3038: the kept catches in the room's drop journal, through the launcher (unreal/Launcher/SharedFish.cs).

Every kept catch has the web's drop id (32 hex digits: src/fishing.js CaughtFish dropId, crypto.randomUUID without dashes),
saved with the profile (HandItems `fishing.drop.<n>`, beside KitchenValues' numbers). The game tells the launcher what its
catches are, and the launcher asks the room for the difference (put when one lies, take when one lying in the room is in
the hand, resume after a reconnect, consume when a shared one is gone):
  shared df s n  { id held foreign sp cm ck by b x y z pitch yaw roll } × n
It reads the launcher's rows in the network component's Shared table:
  dfo id mode mine sp cm ck by b x y z pitch yaw roll   a live room row; a lying one that is not ours and not shown is
                                                        shown in a free catch (KeptForeign: the room's, not saved); held
                                                        by us after a take, it becomes ours
  dfx id                                                a catch that is no longer ours (taken by somebody else, eaten,
                                                        expired): let go unless it is in the hand
- NewDrop() -> Id; SendDrop() (at most every SEND s, and again every RESEND s); ReadDrop() (when the Shared rows change).
"""

import build_network as net
import player_parts as pp
from build_network_peers import STRINGS, local_value, split, string_eq
from river_fishing_input import ME, game_time, pawn

ARRAY = "KismetArrayLibrary:"
TEXT = "KismetStringLibrary:"
TABLE = "/Script/Engine.KismetStringTableLibrary:"
NET = pp.class_path(net.COMPONENT)
SEND, RESEND = 0.25, 2.0    # s: the game's report of its catches when it changed, and again (a new launcher knows them)
VARIABLES = {"KeptDrop": STRINGS, "KeptForeign": pp.array(pp.BOOL), "DropPacket": pp.STRING, "DropBody": pp.STRING, "DropCount": pp.INT,
             "LastDropBody": pp.STRING, "NextDropSend": pp.REAL, "DropResendAt": pp.REAL, "LastSharedRows": pp.STRING, "DropSlot": pp.INT,
             "DropShared": pp.BOOL}
METHODS = ("NewDrop", "SendDrop", "ReadDrop")


def item(g, name, index):
    return g.item(g.get(name), index)


def put(g, name, index, value):
    g.run(ARRAY + "Array_Set", TargetArray=g.get(name), Index=index, Item=value, bSizeToFit=True)


def transport(g):
    found = g.pure("Actor:GetComponentByClass", target=pawn(g), ComponentClass=NET)
    return pp.cast_component(g, found, net.COMPONENT)


def concat(g, *parts):
    value = parts[0]
    for part in parts[1:]:
        value = g.pure(TEXT + "Concat_StrStr", A=value, B=part)
    return value


def number(g, value):
    return g.pure(TEXT + "Conv_DoubleToString", InDouble=value)


def integer(g, value):
    return g.pure(TEXT + "Conv_IntToString", InInt=value)


def new_drop(bp):
    g, _ = pp.function(bp, "NewDrop", [], [("Id", pp.STRING)])
    guid = g.pure("KismetGuidLibrary:NewGuid")
    g.ret(Id=g.pure(TEXT + "ToLower", SourceString=g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=guid)))


def send_drop(bp):
    g, _ = pp.function(bp, "SendDrop")
    now = game_time(g)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextDropSend")))
    g.set("NextDropSend", g.op("Add_DoubleDouble", A=now, B=SEND))
    g.set("DropBody", "")
    g.set("DropCount", 0)
    n, done = g.count(0, g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Kept")), B=1))
    g.branch(item(g, "KeptUsed", n))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(TEXT + "Len", S=item(g, "KeptDrop", n)), B=32))
    actor = item(g, "Kept", n)
    at = g.pure("Actor:K2_GetActorLocation", actor)
    turn = g.pure("Actor:K2_GetActorRotation", actor)
    vec = lambda axis: g.pure("KismetMathLibrary:BreakVector", result=axis, InVec=at)  # noqa: E731
    rot = lambda axis: g.pure("KismetMathLibrary:BreakRotator", result=axis, InRot=turn)  # noqa: E731
    cook = g.op("FMin", A=item(g, "KeptCook", n), B=g.get("CookBurn"))
    bites = g.op("Min", A=item(g, "KeptBites", n), B=g.op("Subtract_IntInt", A=g.get("BiteCount"), B=1))
    held = g.pure(ME + "InHand", result="Yes", Index=n)
    piece = concat(g, "\t", item(g, "KeptDrop", n), "\t", g.op("SelectString", A="1", B="0", bPickA=held),
                   "\t", g.op("SelectString", A="1", B="0", bPickA=item(g, "KeptForeign", n)),
                   "\t", g.item(g.get("SpeciesWord"), item(g, "KeptSpecies", n)), "\t", integer(g, item(g, "KeptCm", n)),
                   "\t", number(g, cook), "\t", g.op("SelectString", A="pan", B="grill", bPickA=g.op("Greater_DoubleDouble", A=cook, B=0)),
                   "\t", integer(g, bites), "\t", number(g, vec("X")), "\t", number(g, vec("Y")), "\t", number(g, vec("Z")),
                   "\t", number(g, rot("Pitch")), "\t", number(g, rot("Yaw")), "\t", number(g, rot("Roll")))
    g.set("DropBody", concat(g, g.get("DropBody"), piece))
    g.set("DropCount", g.op("Add_IntInt", A=g.get("DropCount"), B=1))
    g = g.fork(done, 1200)
    body = concat(g, integer(g, g.get("DropCount")), g.get("DropBody"))
    changed = g.pure(TEXT + "NotEqual_StrStr", A=body, B=g.get("LastDropBody"))
    due = g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("DropResendAt"))
    g.branch(g.op("BooleanOR", A=changed, B=due))
    t = transport(g)
    written = g.pure(NET + ":WritePacket", t, result="Written", Packet=concat(g, "shared\tdf\ts\t", body))
    g.branch(written)
    g.set("LastDropBody", body)
    g.set("DropResendAt", g.op("Add_DoubleDouble", A=now, B=RESEND))


def read_drop(bp):
    g, _ = pp.function(bp, "ReadDrop")
    t = transport(g)
    packet = local_value(g, "Packet", pp.STRING, g.pure(TABLE + "GetTableEntrySourceString",
                                                         TableId=g.get("PeerTableId", NET, t), Key="Shared"))
    g.branch(g.pure(TEXT + "NotEqual_StrStr", A=packet, B=g.get("LastSharedRows")))
    g.set("LastSharedRows", packet)
    g.set("DropShared", False)
    rows = local_value(g, "Rows", STRINGS, split(g, packet, "\n"))
    row, _, done = g.loop(rows)
    f = local_value(g, "Fields", STRINGS, split(g, row, "\t"))
    count = local_value(g, "Count", pp.INT, g.pure(ARRAY + "Array_Length", TargetArray=f))
    head = g.item(f, 0)

    def side(c):
        node = c.named("Utilities|FlowControl|Sequence")
        c.step(node, exec_out="then_1")
        return c.fork(pp.out(node, "then_0"), c.y + 450)

    # df ready
    s = side(g)
    s.branch(s.op("BooleanAND", A=string_eq(s, head, "df"), B=s.op("EqualEqual_IntInt", A=count, B=2)))
    s.set("DropShared", string_eq(s, s.item(f, 1), "1"))
    # dfx id: no longer ours; let it go unless it is in the hand
    s = side(g)
    s.branch(s.op("BooleanAND", A=string_eq(s, head, "dfx"), B=s.op("EqualEqual_IntInt", A=count, B=2)))
    s.set("DropSlot", s.pure(ARRAY + "Array_Find", TargetArray=s.get("KeptDrop"), ItemToFind=s.item(f, 1)))
    slot = s.get("DropSlot")
    s.branch(s.op("GreaterEqual_IntInt", A=slot, B=0))
    s.branch(item(s, "KeptUsed", slot))
    s.branch(s.op("Not_PreBool", A=s.pure(ME + "InHand", result="Yes", Index=slot)))
    s.run("Actor:K2_DetachFromActor", item(s, "Kept", slot), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    put(s, "KeptUsed", slot, False)
    put(s, "KeptPan", slot, False)
    put(s, "KeptOven", slot, 0)
    put(s, "KeptForeign", slot, False)
    put(s, "KeptPending", slot, 0)
    s.run(ME + "SaveKeep")
    # dfo id mode mine sp cm ck by b x y z pitch yaw roll
    g.branch(g.op("BooleanAND", A=string_eq(g, head, "dfo"), B=g.op("EqualEqual_IntInt", A=count, B=15)))
    g.set("DropSlot", g.pure(ARRAY + "Array_Find", TargetArray=g.get("KeptDrop"), ItemToFind=g.item(f, 1)))
    known = g.fork(g.branch(g.op("Less_IntInt", A=g.get("DropSlot"), B=0)), g.y + 300)
    # a lying room fish that is not ours: shown in a free catch
    g.branch(g.op("BooleanAND", A=string_eq(g, g.item(f, 2), "world"), B=string_eq(g, g.item(f, 3), "0")))
    species = g.pure(ARRAY + "Array_Find", TargetArray=g.get("SpeciesWord"), ItemToFind=g.item(f, 4))
    g.branch(g.op("GreaterEqual_IntInt", A=species, B=0))
    g.set("DropSlot", g.pure(ARRAY + "Array_Find", TargetArray=g.get("KeptUsed"), ItemToFind=False))
    slot = g.get("DropSlot")
    g.branch(g.op("GreaterEqual_IntInt", A=slot, B=0))
    num = lambda k: g.pure(TEXT + "Conv_StringToDouble", InString=g.item(f, k))  # noqa: E731
    whole = lambda k: g.pure(TEXT + "Conv_StringToInt", InString=g.item(f, k))  # noqa: E731
    put(g, "KeptUsed", slot, True)
    put(g, "KeptForeign", slot, True)
    put(g, "KeptDrop", slot, g.item(f, 1))
    put(g, "KeptSpecies", slot, species)
    put(g, "KeptCm", slot, whole(5))
    put(g, "KeptCook", slot, num(6))
    put(g, "KeptBites", slot, whole(8))
    put(g, "KeptPan", slot, False)
    put(g, "KeptPending", slot, 0)
    put(g, "KeptId", slot, 0)
    g.run(ME + "ApplyLook", Index=slot)
    actor = item(g, "Kept", slot)
    g.run("Actor:K2_DetachFromActor", actor, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", actor, NewLocation=g.op("MakeVector", X=num(9), Y=num(10), Z=num(11)),
          NewRotation=g.op("MakeRotator", Roll=num(14), Pitch=num(12), Yaw=num(13)), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=False)
    g.run("Actor:SetActorEnableCollision", item(g, "KeptBoxes", slot), bNewActorEnableCollision=True)
    # ours now: a room fish we took (held by us in the room) is kept and saved like our own catch
    k = known
    slot = k.get("DropSlot")
    k.branch(item(k, "KeptForeign", slot))
    k.branch(k.op("BooleanAND", A=string_eq(k, k.item(f, 2), "held"), B=string_eq(k, k.item(f, 3), "1")))
    put(k, "KeptForeign", slot, False)
    k.set("NextKeptId", k.op("Add_IntInt", A=k.get("NextKeptId"), B=1))
    put(k, "KeptId", slot, k.get("NextKeptId"))
    k.run(ME + "SaveKeep")


def build(bp):
    """After InHand, ApplyLook and SaveKeep (river_fishing_keep.py), which these call; before Keep / RestoreKeep / TickKeep."""
    new_drop(bp)
    send_drop(bp)
    read_drop(bp)

