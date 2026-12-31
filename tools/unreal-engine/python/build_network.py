"""#2292: build the content-only player's local presence exchange.

Build build_network_peers.py first, then this script with a fresh measurements.json,
then build_player.py to attach both components. --check verifies without saving.
Lock Network/BPC_LundenNetwork, BP_LundenNetworkListener, ST_LundenGame and ST_LundenPeers before building.
The Shipping game uses the stock string-table library. The launcher owns the socket.
With -LundenPlayersBridge=<encoded directory>, the local pawn offers game-N.csv at the
wire fixture's sampling rate (5 Hz) and reads peers.csv. Each actual write consumes a new
number. While the last offer exists, ordinary updates wait; away gets its own file. A
replacement pawn after map travel skips occupied numbers. With no argument, there is
no file I/O. Pausing stops the game timer, which the launcher detects as a quiet client.
Only the chosen display name and appearance leave the save. The pose uses the real capsule
feet or the exported seat/bed body anchor. Older exports use capsule feet for rest, too.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp
import held_kinds  # #2348
import network_events

DIR = "/Game/Lunden/Network"
COMPONENT = DIR + "/BPC_LundenNetwork"
PEERS = DIR + "/BPC_LundenNetworkPeers"
GAME_TABLE = DIR + "/ST_LundenGame"
PEER_TABLE = DIR + "/ST_LundenPeers"
REST = "/Game/Lunden/Player/BPC_LundenRest"
CAT = "/Game/Lunden/Cats/BP_LundenIndoorCat"  # #2656, build_indoor_cats.py
# #2704: the local ride controllers' tags (build_yard_bicycle.py, build_scooters.py) and the web's wire kind. A controller
# ticks only while it is ridden (Mount / EndRide) and turns with the ride's heading (yard_bicycle_ride.py TryRideStep), so
# this tracked component needs no reference to the generated Blueprints.
RIDES = (("bicycle:controller", "b"), ("scooter:controller", "s"))
HAND = "/Game/Lunden/Player/BPC_LundenHand"  # #2713: what the player holds (build_hand.py IsFlashlightHeld)
NUTS = "/Game/Lunden/Network/Shared/BP_LundenSharedNuts"  # #2947: the room nut in the hand (build_squirrel_nuts.py)
STATS = "/Game/Lunden/Stats/BPC_LundenStats"  # #3011: GymPumpNow, the arm pump (build_stats.py, gym_pump.py)
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
SLOT = "/Game/Lunden/Save/SG_LundenSave.SG_LundenSave_C"
TAG = "Lunden.SpecHash"
ME = pp.class_path(COMPONENT) + ":"
S = "KismetStringLibrary:"
T = "KismetStringTableLibrary:"
K = "KismetSystemLibrary:"
ASSETS = u.EditorAssetLibrary
FUNCTIONS = ("SafeAppearance", "LookScale", "RefreshProfile", "ConfigureBridge", "WritePacket", "ReadPeers",
             "SetPresenceAway", "HeldState", "SamplePump", "FormatFrame", "RideState", "LocalFrame", "SyncPresence") + network_events.FUNCTIONS


def join(g, fields, sep=""):
    result = fields[0]
    for field in fields[1:]:
        if sep:
            result = g.pure(S + "Concat_StrStr", A=result, B=sep)
        result = g.pure(S + "Concat_StrStr", A=result, B=field)
    return result


def replace(g, string, pairs):
    for before, after in pairs:
        string = g.pure(S + "Replace", SourceString=string, From=before, To=after, SearchCase="CaseSensitive")
    return string


def empty(g, string):
    return g.pure(S + "IsEmpty", InString=string)


def component(g, actor, path):
    ref = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass=pp.class_path(path))
    return pp.cast_component(g, ref, path)


def profile(bp):
    g, p = pp.function(bp, "SafeAppearance", [("Code", pp.STRING)], [("Appearance", pp.STRING)])
    code = p["Code"]
    length = g.pure(S + "Len", S=code)
    ok = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=length, B=7), B=g.op("LessEqual_IntInt", A=length, B=100))
    bad = g.branch(ok)
    g.fork(bad, 350).ret(Appearance="")
    chars = g.pure(S + "GetCharacterArrayFromString", SourceString=code)
    char, index, done = g.loop(chars)
    valid = g.pure(S + "Contains", SearchIn="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", Substring=char, bUseCase=True)
    digit = g.pure(S + "Contains", SearchIn="0123456789", Substring=char)
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=valid, B=g.op("BooleanOR", A=digit, B=g.op("GreaterEqual_IntInt", A=index, B=7)))))
    g.ret(Appearance="")
    g.fork(done, 600).ret(Appearance=code)

    g, p = pp.function(bp, "LookScale", [("Code", pp.STRING)], [("Scale", pp.REAL)])
    code = p["Code"]
    height = g.pure(S + "GetSubstring", SourceString=code, StartIndex=9, Length=3)
    index = g.op("Subtract_IntInt", A=g.pure(S + "Conv_StringToInt", InString=height), B=g.get("FirstHeight"))
    heights = g.get("HeightScales")
    has_height = g.op("BooleanAND", A=g.pure(S + "IsNumeric", SourceString=height),
                      B=g.pure("KismetArrayLibrary:Array_IsValidIndex", TargetArray=heights, IndexToTest=index))
    seeded = g.branch(has_height)
    g.ret(Scale=g.item(heights, index))
    g = g.fork(seeded, 450)
    tag = g.pure(S + "FindSubstring", SearchIn=code, Substring="s", bUseCase=True, bSearchFromEnd=True)
    n = g.pure(S + "GetSubstring", SourceString=code, StartIndex=g.op("Add_IntInt", A=tag, B=1), Length=1)
    i = g.pure(S + "Conv_StringToInt", InString=n)
    scales = g.get("SeedScales")
    valid = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=tag, B=7), B=g.pure(S + "IsNumeric", SourceString=n))
    invalid = g.branch(g.op("BooleanAND", A=valid, B=g.pure("KismetArrayLibrary:Array_IsValidIndex", TargetArray=scales, IndexToTest=i)))
    g.ret(Scale=g.item(scales, i))
    g.fork(invalid, 700).ret(Scale=1.0)

    g, _ = pp.function(bp, "RefreshProfile")
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("SessionPath"))))
    save = g.pure(SAVE + ":LoadSave", result="Save")
    g.branch(g.pure(K + "IsValid", Object=save))
    name = g.get("PlayerName", SLOT, save)
    name = replace(g, name, [("\r", " "), ("\n", " "), ("\t", " ")])
    name = g.pure(S + "Left", SourceString=name, Count=20)
    g.set("DisplayName", replace(g, name, [("%", "%25"), ("\\", "%5C"), ("'", "%27"), ('"', "%22")]))
    # #2837: the session's look (GetLookCode: the web's presenceAvatar, sessionStartLook), not only the saved one
    look = g.pure(SAVE + ":GetLookCode", result="LookCode")
    g.set("Appearance", g.pure(ME + "SafeAppearance", result="Appearance", Code=look))
    g.set("BodyScale", g.pure(ME + "LookScale", result="Scale", Code=g.get("Appearance")))


def exchange(bp):
    g, p = pp.function(bp, "ConfigureBridge", [("CommandLine", pp.STRING)])
    g.set("SessionPath", "")
    g.set("LastPeersPacket", "")
    g.set("OnlineVisitors", 0)
    g.set("Away", False)
    g.set("HasPublished", False)
    parse = g.node_of(K + "ParseParamValue", InString=p["CommandLine"], InParam="-LundenPlayersBridge=")
    g.branch(pp.out(parse, "ReturnValue"))
    path = replace(g, pp.out(parse, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    g.branch(g.pure("BlueprintPathsLibrary:DirectoryExists", InPath=path))
    g.run(ME + "SelectEventSession", Path=path)
    g.set("SessionPath", path)
    g.run(ME + "RefreshProfile")

    g, p = pp.function(bp, "WritePacket", [("Packet", pp.STRING)], [("Written", pp.BOOL)])
    disabled = g.branch(g.op("Not_PreBool", A=empty(g, g.get("SessionPath"))))
    g.fork(disabled, 300).ret(Written=False)
    table = g.get("GameTableId")
    # Stock FStringTable::ImportStringsFromCSVString unescapes each parsed CSV field before inserting it.
    escaped = replace(g, p["Packet"], [("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"),
                                         ("'", "\\'"), ('"', '\\"'), ('"', '""')])
    csv = join(g, ['Key,SourceString\n"Packet","', escaped, '"\n'])
    bad = g.branch(g.pure(T + "ImportTableFromCSVString", TableId=table, CSVString=csv))
    g.fork(bad, 550).ret(Written=False)
    # A new map may restart at one in the same directory. Skip outstanding files; limit work per tick.
    _, exhausted = g.count(1, 16)
    number = g.pure(S + "Conv_IntToString", InInt=g.get("NextSequence"))
    g.set("AttemptFile", join(g, [g.get("SessionPath"), "/game-", number, ".csv"]))
    g.set("NextSequence", g.op("Add_IntInt", A=g.get("NextSequence"), B=1))
    g.branch(g.op("Not_PreBool", A=g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("AttemptFile"))))
    failed = g.branch(g.pure(T + "ExportTableToCSVFile", TableId=table, Filename=g.get("AttemptFile")))
    g.fork(failed, 800).ret(Written=False)
    g.set("LastGameFile", g.get("AttemptFile"))
    g.ret(Written=True)
    g.fork(exhausted, 1000).ret(Written=False)

    g, _ = pp.function(bp, "ReadPeers")
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("SessionPath"))))
    filename = join(g, [g.get("SessionPath"), "/peers.csv"])
    missing = g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=filename))
    g.fork(missing, 450).set("OnlineVisitors", 0)
    table = g.get("PeerTableId")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=filename))
    legacy = g.branch(g.pure(T + "IsRegisteredTableEntry", TableId=table, Key="Visitors"))
    visitors = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Visitors")
    g.set("OnlineVisitors", g.op("Clamp", Value=g.pure(S + "Conv_StringToInt", InString=visitors), Min=0, Max=31))
    reset = g.fork(legacy, 800)
    reset.set("OnlineVisitors", 0)
    events = g.run(ME + "ReceiveEvents", Batch=g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Events"))
    pp.link(reset.exec, pp.inp(events, "execute"))
    packet = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet")
    g.branch(g.pure(S + "StartsWith", SourceString=packet, InPrefix="1\t"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastPeersPacket")))
    peers = component(g, g.pure("ActorComponent:GetOwner"), PEERS)
    g.run(pp.class_path(PEERS) + ":ApplyPeers", target=peers, Packet=packet)
    g.set("LastPeersPacket", packet)

    g, p = pp.function(bp, "SetPresenceAway", [("InAway", pp.BOOL)])
    g.branch(g.op("NotEqual_BoolBool", A=g.get("Away"), B=p["InAway"]))
    g.set("Away", p["InAway"])
    g.branch(p["InAway"])
    g.set("OnlineVisitors", 0)
    g.run(ME + "WritePacket", Packet="away")
    peers = component(g, g.pure("ActorComponent:GetOwner"), PEERS)
    g.run(pp.class_path(PEERS) + ":ApplyPeers", target=peers, Packet="1\t")
    g.set("LastPeersPacket", "")


def _falling(g):
    """#3233: the player character's movement is falling (IsFalling, declared on a different base class across engine
    versions, as build_jetpack.py is_mode); false without a player character."""
    who = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    move = g.get("CharacterMovement", "/Script/Engine.Character", who)
    for owner in ("NavMovementComponent", "PawnMovementComponent", "MovementComponent", "CharacterMovementComponent"):
        node = g.g.add_call_function_node(f"/Script/Engine.{owner}:IsFalling")
        if node:
            g.at(node)
            pp.link(move, pp.inp(node, "self"))
            return g.op("BooleanAND", A=pp.out(node, "ReturnValue"), B=g.pure("KismetSystemLibrary:IsValid", Object=who))
    raise RuntimeError("No IsFalling")


def player(bp, held_rules):
    # #2355: HeldWire (a picnic glass or bottle) when the hand shows nothing.
    # #2713: main.js `hi`: "flashlight" while the flashlight is in the hand (not pocketed: src/holdable.js detach leaves the
    # hand empty), else empty. #2348: the other held things by their carry ids (held_kinds.py, src/heldcategory.js),
    # "flashlightoff" for the lamp switched off and "paper" for the drawing in the hand.
    g, _ = pp.function(bp, "HeldState", outputs=[("Held", pp.STRING)])
    if u.load_class(None, pp.class_path(HAND)):
        pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
        hand = component(g, pawn, HAND)
        # #2715: a Nerf blaster in the hand is the weapon `h` 'nerf' (main.js weaponKey; the launcher sends it as `h`)
        held = g.get("Held", pp.class_path(HAND), hand)
        tag = g.pure(S + "Conv_NameToString", InName=g.item(g.get("ItemTags", pp.class_path(HAND), hand), g.op("Max", A=held, B=0)))
        blaster = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=held, B=0),
                       B=g.pure(S + "StartsWith", SourceString=tag, InPrefix="furn_nerf_blaster_"))
        # #3079: the other weapons by their carry ids (main.js weaponIs: the wands, the saber, the bow, the rifle, the ball)
        some = g.op("GreaterEqual_IntInt", A=held, B=0)
        kind = "box"  # (src/heldcategory.js: anything else held)
        for prefix, category in reversed(held_rules):
            kind = g.op("SelectString", A=category, B=kind, bPickA=g.pure(S + "StartsWith", SourceString=tag, InPrefix=prefix))
        paper = g.op("SelectString", A="paper", B="", bPickA=g.get("SheetHeld", pp.class_path(HAND), hand))
        kind = g.op("SelectString", A=kind, B=paper, bPickA=some)
        weapon = g.op("SelectString", A="nerf", B=kind, bPickA=blaster)
        for key, test in (("wand", g.pure(S + "StartsWith", SourceString=tag, InPrefix="furn_wand_")),
                          ("saber", g.pure(S + "EqualEqual_StrStr", A=tag, B="furn_saber")),
                          ("bow", g.pure(S + "EqualEqual_StrStr", A=tag, B="furn_bow")),
                          ("rifle", g.pure(S + "EqualEqual_StrStr", A=tag, B="furn_rifle")),
                          ("ball", g.pure(S + "StartsWith", SourceString=tag, InPrefix="furn_basketball_"))):
            weapon = g.op("SelectString", A=key, B=weapon, bPickA=g.op("BooleanAND", A=some, B=test))
        # #3002: a billiard cue in the hand (BPC_LundenHand.CueHeld, cue_hand.py) is src/heldcategory.js 'cue'
        cue = g.op("SelectString", A="cue", B=weapon, bPickA=g.get("CueHeld", pp.class_path(HAND), hand))
        lamp = g.op("SelectString", A="flashlight", B="flashlightoff", bPickA=g.get("FlashlightOn", pp.class_path(HAND), hand))
        base = g.op("SelectString", A=lamp, B=cue,
                    bPickA=g.pure(pp.class_path(HAND) + ":IsFlashlightHeld", target=hand, result="Active"))
        # #2355: a thing held by its own Blueprint, not the hand (HeldWire, e.g. the roof picnic's glass), while the hand is empty
        base = g.op("SelectString", A=g.get("HeldWire"), B=base, bPickA=empty(g, base))
        # #3233: empty hands in the Spider-Man suit are the weapon 'web' (main.js weaponIs.web: `!h && suit.worn`)
        base = g.op("SelectString", A="web", B=base, bPickA=g.op("BooleanAND", A=empty(g, base), B=g.get("SuitOn")))
        nuts = u.load_class(None, pp.class_path(NUTS))
        if nuts:
            # #2947: a room nut in the hand (BP_LundenSharedNuts.HeldSlot, confirmed by the room's `sq-held`) is
            # src/heldcategory.js 'nut': a web leader lets a crouched, still player with it lure (src/squirrels.js watchPlayer)
            found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=nuts.get_path_name())
            alone = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
            typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), nuts)
            g.ret(Held=g.op("SelectString", A="nut", B=base,
                            bPickA=g.op("GreaterEqual_IntInt", A=g.get("HeldSlot", pp.class_path(NUTS), typed), B=0)))
            g = g.fork(alone, 400)
        g.ret(Held=base)
    else:
        g.ret(Held="")

    # #3011: the own arm pump for row 21 (src/gympump.js pumpSampler + pumpWire: BPC_LundenStats.GymPumpNow, on the
    # player controller as BP_LundenMirror reads it), 0 without the statistics
    g, _ = pp.function(bp, "SamplePump")
    g.set("PumpNow", 0.0)
    if u.load_class(None, pp.class_path(STATS)):
        stats = g.pure("Actor:GetComponentByClass", target=g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0),
                       ComponentClass=pp.class_path(STATS))
        g.branch(g.pure(K + "IsValid", Object=stats))
        typed = pp.cast_component(g, stats, STATS)
        g.set("PumpNow", g.pure(pp.class_path(STATS) + ":GymPumpNow", target=typed, result="Value"))

    shape = [("Feet", pp.VEC), ("BodyYaw", pp.REAL), ("Pitch", pp.REAL), ("Crouched", pp.BOOL),
             ("Pose", pp.INT), ("HeadYaw", pp.REAL), ("Ride", pp.STRING), ("Fishing", pp.STRING)]
    g, p = pp.function(bp, "FormatFrame", shape, [("Packet", pp.STRING)])
    xyz = g.node_of("KismetMathLibrary:BreakVector", InVec=p["Feet"])
    # #2713: the fifteenth row, what is held (main.js: `hi: player.riding ? '' : heldCategory(heldItem())`)
    held = g.op("SelectString", A="", B=g.pure(ME + "HeldState", result="Held"), bPickA=g.op("Not_PreBool", A=empty(g, p["Ride"])))
    fields = ["1", g.get("DisplayName"), g.get("Appearance")]
    for number in [pp.out(xyz, axis) for axis in ("X", "Y", "Z")] + [p["BodyYaw"], p["Pitch"]]:
        fields.append(g.pure(S + "Conv_DoubleToString", InDouble=number))
    fields += [g.op("SelectString", A="1", B="0", bPickA=p["Crouched"]), g.pure(S + "Conv_IntToString", InInt=p["Pose"]),
               g.pure(S + "Conv_DoubleToString", InDouble=p["HeadYaw"])]
    # #3232: the seventeenth row, `jp`, only while the jetpack is worn, #3233: the eighteenth, `sp`, only while the
    # Spider-Man suit is on (SuitOn), and #3026: the nineteenth, `dn`, only while dancing: a launcher from before them
    # refuses a longer frame.
    code = lambda name: g.op("SelectString", A=g.pure(S + "Conv_IntToString", InInt=g.get(name)), B="",  # noqa: E731
                             bPickA=g.op("Greater_IntInt", A=g.get(name), B=0))
    suit = g.op("SelectString", A="1", B="", bPickA=g.get("SuitOn"))
    worn = join(g, ["\n", code("JetCode"), "\n", suit])  # rows 17 and 18
    jet = g.op("SelectString", A=join(g, ["\n", g.pure(S + "Conv_IntToString", InInt=g.get("JetCode"))]), B="",
               bPickA=g.op("Greater_IntInt", A=g.get("JetCode"), B=0))
    jet = g.op("SelectString", A=worn, B=jet, bPickA=g.get("SuitOn"))
    both = join(g, [worn, "\n", g.pure(S + "Conv_IntToString", InInt=g.get("DanceCode"))])
    dance = g.op("SelectString", A=both, B=jet, bPickA=g.op("Greater_IntInt", A=g.get("DanceCode"), B=0))
    # #3011: the twentieth row, the gym pose "kind,phase" (GymWire, set by BP_LundenOutdoorGym SendPose), only while
    # exercising (rows 17-19 then written out, empty when unused): the launcher sends it as `gx`
    gym = join(g, [worn, "\n", code("DanceCode"), "\n", g.get("GymWire")])
    dance = g.op("SelectString", A=dance, B=gym, bPickA=empty(g, g.get("GymWire")))
    # #3011: the twenty-first row, the own arm pump (PumpNow, from SamplePump: hundredths, "0.37"), only while it is over 0
    # (rows 17-20 then written out): the launcher sends it as `bp` (PlayerRoom.cs, the web's pumpWire)
    pumped = g.op("Greater_DoubleDouble", A=g.get("PumpNow"), B=0.0)
    full = join(g, [gym, "\n", g.pure(S + "Conv_DoubleToString", InDouble=g.get("PumpNow"))])
    dance = g.op("SelectString", A=full, B=dance, bPickA=pumped)
    # #3233: the twenty-second row, the air mode (main.js `am: player.climb ? 3 : player.swing ? 2 : player.flying ||
    # player.fling ? 1 : 0`), only while it is not 0 (rows 17-21 then written out, the pump empty when 0): SuitAir from
    # BP_LundenSpiderSuit (climbing, swinging, flung), else 1 while the jetpack thrusts or is worn off the ground
    jet_air = g.op("BooleanAND", A=g.op("Greater_IntInt", A=g.get("JetCode"), B=0),
                   B=g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=g.get("JetCode"), B=2), B=_falling(g)))
    air = g.op("SelectInt", A=g.get("SuitAir"), B=g.op("SelectInt", A=1, B=0, bPickA=jet_air),
               bPickA=g.op("Greater_IntInt", A=g.get("SuitAir"), B=0))
    pump = g.op("SelectString", A=g.pure(S + "Conv_DoubleToString", InDouble=g.get("PumpNow")), B="", bPickA=pumped)
    aloft = join(g, [gym, "\n", pump, "\n", g.pure(S + "Conv_IntToString", InInt=air)])
    dance = g.op("SelectString", A=aloft, B=dance, bPickA=g.op("Greater_IntInt", A=air, B=0))
    cat = u.load_class(None, pp.class_path(CAT))
    if cat:
        # #2656: the carried cat's look, src/ghostcat.js heldCatState ("breed,coat,kitten" or empty); the launcher sends `cat`
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=cat.get_path_name())
        alone = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), cat)
        # #2704: the thirteenth row, the ridden vehicle (unreal/Launcher/PlayerRoom.cs PeerRide)
        # #2698: the fourteenth row, the rod and the float (FishingWire, set by the river fishing station; PlayerRoom.cs PeerFloat)
        g.ret(Packet=join(g, fields + [g.pure(pp.class_path(CAT) + ":HeldCatState", target=typed, result="State"), p["Ride"], p["Fishing"], held,
                                       join(g, [g.get("CueWire"), dance])], "\n"))
        g = g.fork(alone, 400)
    # #3002: the sixteenth row, the billiard cue while aiming ("dx,dz,w" or empty: CueWire, set by BP_LundenBilliards SendCue;
    # PlayerRoom.cs PeerCue), the web's `cq`
    g.ret(Packet=join(g, fields + ["", p["Ride"], p["Fishing"], held, join(g, [g.get("CueWire"), dance])], "\n"))

    # #2704: main.js `bk` / `sc`: "b,<yaw>" while this player rides a bicycle, "s,<yaw>" on an e-scooter (the ride's heading
    # as an Unreal yaw, degrees), else empty.
    # #3486: "c,<yaw>" while we lie on the ground after riding into a wall (ride_crash.py CrashWire), the web's `cr`
    g, _ = pp.function(bp, "RideState", outputs=[("Ride", pp.STRING)])
    down = g.fork(g.branch(empty(g, g.get("CrashWire"))), 300)
    down.ret(Ride=down.get("CrashWire"))
    for tag, kind in RIDES:
        found = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=tag, result="OutActors")
        actor, _, done = g.loop(found)
        body = g
        body.branch(body.pure("Actor:IsActorTickEnabled", actor))
        rot = body.node_of("KismetMathLibrary:BreakRotator", InRot=body.pure("Actor:K2_GetActorRotation", actor))
        heading = body.pure(S + "Conv_DoubleToString", InDouble=pp.out(rot, "Yaw"))
        body.ret(Ride=join(body, [kind + ",", heading]))
        g = g.fork(done, g.y + 500)
    g.ret(Ride="")

    g, _ = pp.function(bp, "LocalFrame", outputs=[("Packet", pp.STRING)])
    pawn = pp.owner_character(g)
    primary = g.op("EqualEqual_ObjectObject", A=pawn, B=g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0))
    remote = g.branch(g.op("BooleanAND", A=primary, B=g.pure("Pawn:IsLocallyControlled", target=pawn)))
    g.fork(remote, 500).ret(Packet="")
    g.run(ME + "SamplePump")  # #3011: row 21
    rot = g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Pawn:GetControlRotation", target=pawn))
    yaw = g.op("NormalizeAxis", Angle=pp.out(rot, "Yaw"))
    pitch = g.op("NormalizeAxis", Angle=pp.out(rot, "Pitch"))
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=g.get("CapsuleComponent", "/Script/Engine.Character", pawn))
    feet = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=pawn),
                B=g.op("MakeVector", X=0, Y=0, Z=half))
    # #3011: exercising at the outdoor gym (src/remote-pose.js restState): the figure's root and the apparatus heading,
    # the head's turn from it, and row 20 (FormatFrame)
    gym = g.fork(g.branch(empty(g, g.get("GymWire"))), 300)
    gym_yaw = gym.get("GymYaw")
    gym.ret(Packet=gym.pure(ME + "FormatFrame", result="Packet", Feet=gym.get("GymRoot"), BodyYaw=gym_yaw, Pitch=pitch, Crouched=False,
                            Pose=0, HeadYaw=gym.op("NormalizeAxis", Angle=gym.op("Subtract_DoubleDouble", A=yaw, B=gym_yaw)), Ride="", Fishing=""))
    rest = component(g, pawn, REST)
    spot = g.get("Spot", pp.class_path(REST), rest)
    headings = g.get("SpotYaw", pp.class_path(REST), rest)
    standing = g.branch(g.pure("KismetArrayLibrary:Array_IsValidIndex", TargetArray=headings, IndexToTest=spot))
    walk = g.fork(standing, 600)
    moves = walk.get("CharacterMovement", "/Script/Engine.Character", pawn)
    walk.ret(Packet=walk.pure(ME + "FormatFrame", result="Packet", Feet=feet, BodyYaw=yaw, Pitch=pitch,
                              # #2707: a diver sends `c` as the web's diver does (`c: player.crouched || !!player.swim?.dive`):
                              # river_swim.py holds the swimmer in MOVE_None and dives while the Crouch input is held
                              Crouched=walk.op("BooleanOR", A=walk.get("bIsCrouched", "/Script/Engine.Character", pawn),
                                               B=walk.op("BooleanAND", A=walk.get("bWantsToCrouch", "/Script/Engine.CharacterMovementComponent", moves),
                                                         B=walk.op("EqualEqual_ByteByte", A=walk.get("MovementMode", "/Script/Engine.CharacterMovementComponent", moves),
                                                                   B=0))), Pose=0, HeadYaw=0,
                              Ride=walk.pure(ME + "RideState", result="Ride"), Fishing=walk.get("FishingWire")))
    seat_yaw = g.item(headings, spot)
    lie = g.item(g.get("SpotLie", pp.class_path(REST), rest), spot)
    # #2669: pose 3, the long sit, where the web stretches the legs out (measurements spawn.restLegsUp)
    long_sit = g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("LongSitSpots"), ItemToFind=spot)
    pose = g.op("SelectInt", A=2, B=g.op("SelectInt", A=3, B=1, bPickA=long_sit), bPickA=lie)
    delta = g.op("NormalizeAxis", Angle=g.op("Subtract_DoubleDouble", A=yaw, B=seat_yaw))
    head = g.op("SelectFloat", A=0, B=delta, bPickA=lie)
    bases = g.get("RootBases")
    legacy = g.branch(g.pure("KismetArrayLibrary:Array_IsValidIndex", TargetArray=bases, IndexToTest=spot))
    actual = g.op("Add_VectorVector", A=g.item(bases, spot),
                  B=g.op("Multiply_VectorFloat", A=g.item(g.get("RootOffsets"), spot), B=g.get("BodyScale")))
    for chain, anchor in ((g, actual), (g.fork(legacy, 900), feet)):
        chain.ret(Packet=chain.pure(ME + "FormatFrame", result="Packet", Feet=anchor, BodyYaw=seat_yaw, Pitch=pitch,
                                    Crouched=False, Pose=pose, HeadYaw=head, Ride="", Fishing=""))

    g, _ = pp.function(bp, "SyncPresence")
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("SessionPath"))))
    g.branch(g.op("Not_PreBool", A=g.get("Away")))
    g.run(ME + "ReadPeers")
    # Keep one ordinary frame on disk if the launcher is slow or gone. On consumption take a fresh sample.
    last = g.get("LastGameFile")
    ours = g.pure(S + "StartsWith", SourceString=last, InPrefix=join(g, [g.get("SessionPath"), "/game-"]))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=ours, B=g.pure("BlueprintPathsLibrary:FileExists", InPath=last))))
    packet = g.pure(ME + "LocalFrame", result="Packet")
    g.branch(g.op("Not_PreBool", A=empty(g, packet)))
    written = g.pure(ME + "WritePacket", result="Written", Packet=packet)
    g.set("HasPublished", g.op("BooleanOR", A=g.get("HasPublished"), B=written))


def build(rest, hz, listener, held_rules):
    bp = pp.fresh_component(COMPONENT, FUNCTIONS)
    # UStringTable cannot be a Blueprint member type in UE 5.8. Keep the assets loaded
    # through hard UObject references and use their registered IDs in the stock CSV nodes.
    table_type = pp.BP.get_object_reference_type(u.Object.static_class())
    pp.variables(bp, {"SessionPath": pp.STRING, "DisplayName": pp.STRING, "Appearance": pp.STRING, "LastPeersPacket": pp.STRING,
                      "Away": pp.BOOL, "HasPublished": pp.BOOL, "OnlineVisitors": pp.INT, "NextSequence": pp.INT, "AttemptFile": pp.STRING,
                      "LastGameFile": pp.STRING, "GameTableAsset": table_type, "PeerTableAsset": table_type,
                      "GameTableId": pp.NAME, "PeerTableId": pp.NAME, "FirstHeight": pp.INT,
                      "RootBases": pp.array(pp.VEC), "RootOffsets": pp.array(pp.VEC), "BodyScale": pp.REAL,
                      "HeightScales": pp.array(pp.REAL), "SeedScales": pp.array(pp.REAL), "LongSitSpots": pp.array(pp.INT),
                      # #2698: "", "r" (the rod in the hand) or "r,x,y,z,bite" (the float on the water, cm): set every tick by the
                      # river fishing station (river_fishing_wire.py), the web's `hi: 'rod'` / `fb`
                      "FishingWire": pp.STRING,
                      # #3002: "" or "dx,dz,w", the billiard cue while aiming at the table (billiard_peers.py SendCue), `cq`
                      "CueWire": pp.STRING,
                      # #3486: "" or "c,<yaw>", thrown off by a wall: set by BP_LundenMirror (ride_crash.py), the web's `cr`
                      "CrashWire": pp.STRING,
                      # #3026: 0, or the dance (1 floss, 2 Gangnam Style): set by BP_LundenDj (dj_dance.py), the web's `dn`
                      "DanceCode": pp.INT,
                      # #3232: 0, 1 the jetpack worn, 2 thrusting: set by BP_LundenJetpack (jetpack_peers.py), the web's `jp`
                      "JetCode": pp.INT,
                      # #3233: the Spider-Man suit is on: set by BP_LundenSpiderSuit (build_spider_suit.py), the web's `sp`
                      "SuitOn": pp.BOOL,
                      # #3233: 0, 3 climbing, 2 swinging, 1 flung off a strand: set by BP_LundenSpiderSuit (SendSuit), the web's `am`
                      "SuitAir": pp.INT,
                      # #3011: "" or "kind,phase" while exercising at the outdoor gym, with the figure's root (cm) and the
                      # apparatus heading (Unreal yaw): set by BP_LundenOutdoorGym (build_outdoor_gym.py SendPose), the web's `gx`
                      "GymWire": pp.STRING, "GymRoot": pp.VEC, "GymYaw": pp.REAL,
                      # #3011: the own arm pump 0 … 1 in hundredths (SamplePump, BPC_LundenStats.GymPumpNow): row 21, the web's `bp`
                      "PumpNow": pp.REAL,
                      # #2355: "" or the web's held category of a thing its own Blueprint holds instead of the hand (set by
                      # BP_LundenPicnic, build_picnic.py: its glass 'cup', its bottle 'bottle'): HeldState's `hi` while the hand is empty
                      "HeldWire": pp.STRING})
    network_events.build(bp, listener)
    profile(bp)
    exchange(bp)
    player(bp, held_rules)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(ME + "ConfigureBridge", CommandLine=g.pure(K + "GetCommandLine"))
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("SessionPath"))))
    g.run(K + "K2_SetTimer", FunctionName="RefreshProfile", Time=2.0, bLooping=True)
    g.run(K + "K2_SetTimer", FunctionName="SyncPresence", Time=1.0 / hz, bLooping=True, bMaxOncePerFrame=True)
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 550)
    g.branch(g.get("HasPublished"))
    g.run(ME + "WritePacket", Packet="away")
    pp.compiled(bp)
    default = u.get_default_object(bp.generated_class())
    scales = rest.get("networkBodyScales", {})
    anchors = [s.get("networkRoot") for s in rest["spots"]]
    # Older exports still publish capsule feet, poses and heading until their rest anchors are re-exported.
    for prop, val in (("NextSequence", 1), ("FirstHeight", scales.get("minHeightCm", 0)), ("HeightScales", scales.get("byHeight", [])),
                      ("SeedScales", scales.get("seeded", [])), ("BodyScale", 1.0)):
        default.set_editor_property(prop, val)
    for prop, key in (("RootBases", "baseCm"), ("RootOffsets", "perBodyScaleCm")):
        default.set_editor_property(prop, [u.Vector(*a[key]) for a in anchors] if all(anchors) else [])
    for prop, path in (("GameTable", GAME_TABLE), ("PeerTable", PEER_TABLE)):
        table = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if not table:
            folder, name = path.rsplit("/", 1)
            table = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.StringTable, u.StringTableFactory())
            if not table or not ASSETS.save_loaded_asset(table, only_if_is_dirty=False):
                raise RuntimeError(f"Could not create/save {path}")
        default.set_editor_property(prop + "Asset", table)
        default.set_editor_property(prop + "Id", u.StringTableLibrary.get_table_id(table))
    return bp


def main(argv):
    root = Path(__file__).resolve().parents[3]
    measurements = next((Path(a) for a in argv if not a.startswith("--")), root / "unreal/Lunden/Import/measurements.json")
    rest = json.loads(measurements.read_text(encoding="utf-8"))["spawn"]["rest"]
    fixture = json.loads((root / "tools/unreal-engine/wire/players.json").read_text(encoding="utf-8"))
    hz = fixture["limits"]["clientHz"]
    anchors = [s.get("networkRoot") for s in rest["spots"]]
    long_sit = [i for i, v in enumerate(json.loads(measurements.read_text(encoding="utf-8"))["spawn"].get("restLegsUp", {}).get("legsUp", [])) if v]
    held_rules = held_kinds.rules(json.loads(measurements.read_text(encoding="utf-8")))
    spec = hashlib.sha256(Path(__file__).read_bytes() + Path(pp.__file__).read_bytes() + network_events.graph_sources() +
                          Path(held_kinds.__file__).read_bytes() + json.dumps(held_rules).encode() +
                          json.dumps([hz, anchors, long_sit, rest.get("networkBodyScales"), bool(u.EditorAssetLibrary.does_asset_exist(CAT)),
                                      bool(u.EditorAssetLibrary.does_asset_exist(NUTS)),
                                      bool(u.EditorAssetLibrary.does_asset_exist(STATS))], sort_keys=True).encode()).hexdigest()
    if not u.load_class(None, pp.class_path(PEERS)):
        raise RuntimeError("Build build_network_peers.py before build_network.py")
    listener = network_events.listener("--check" in argv)
    bp = ASSETS.load_asset(COMPONENT) if ASSETS.does_asset_exist(COMPONENT) else None
    current = bp and ASSETS.get_metadata_tag(bp, TAG) == spec
    if "--check" in argv or (current and "--force" not in argv):
        if not current:
            raise RuntimeError(COMPONENT + " is not built from the current network inputs")
        default = u.get_default_object(bp.generated_class())
        for prop, path in (("GameTable", GAME_TABLE), ("PeerTable", PEER_TABLE)):
            table = ASSETS.load_asset(path)
            if (not table or default.get_editor_property(prop + "Asset") != table or
                    default.get_editor_property(prop + "Id") != u.StringTableLibrary.get_table_id(table)):
                raise RuntimeError(f"{COMPONENT}.{prop} must reference {path}")
    else:
        bp = build(rest, hz, listener, held_rules)
        pp.BP.compile_blueprint(bp)
        u.get_default_object(bp.generated_class()).set_editor_property("LongSitSpots", long_sit)
        ASSETS.set_metadata_tag(bp, TAG, spec)
        if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + COMPONENT)
    u.log("LUNDEN_NETWORK_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
