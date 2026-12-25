"""#2965: the weekly shark on the rod (the web's #1769: src/fishing.js appetite / strike / caught / sharkSpot / landShark), part of
BP_LundenRiverFishing (build_river_fishing.py).

- SharkAppetite (in Appetite, after the fish): the shark weighs SHARK.bite x (1 - distance / radius) like a fish, measured from
  the shark's controller (river_shark.py PlaceTarget, tag `river-shark:controller`: at the shark while Shark.near would find it,
  else far away), unless it is shy. Its weight is the last of `Weights`, so a pick of that index is the shark: SharkHooked makes
  Hooked -1 (the web's id) and says "Något stort nappar!".
- The bite's window is SHARK.strike.window for the shark (SharkMissShy: a missed shark is shy, not a fish).
- StrikeShark (E or the click in BITE with Hooked -1): it tears loose at SHARK.strike.slip before anybody is asked; else the
  rod reels in (Phase FISH: waiting for the room) and the landing pose is sharkSpot's (SharkSpot: SHARK.landOff from where you
  stand, away from the river, on the ground; nose downstream). In a room (the launcher's `rf-shark` row: SharedRiverFish.cs)
  `shared rf sc x y z yaw` asks it (LastSharkCommand); SharkFrame reads the row's answer for the next request number: `ok`
  lands it, `no` or `timeout` (or nothing after FISHING.wait.answer s) and it tore loose. Without a room it lands at once.
- LandShark: the rod at your feet, `catches`, the stats' `sharkFin` (score's first reward), the landing line, the bestiary's
  `fish:shark` `catch` (BPC_LundenBestiary.Record, as main.js onSharkCatch). The carcass and
  the skeleton on the bank are the shark controller's, from the room's `rf-landed` row.
- #2355: LandShark puts the fin into the hand (river_fishing_fin.py AddFin), as landShark's fin.take(), with the web's line.
- #2355: SharkRecord plays onSharkCatch's sfx.pling(null, 0.8) in 2D (fishing_audio.py; SharkPlings counts it), so the rod's
  shark and the harpoon's fin both pling once.
Numbers and words from shark-contract.json. Not ported: the solo catch's carcass (no `rf-landed` row offline)
and the walk-away reel-in while the room decides (the 5 s answer limit ends it).
"""

import json
from pathlib import Path

import unreal as u

import fishing_audio  # #2355: the catch's pling
import player_parts as pp
from river_fishing_input import ACTOR, ME, add, game_time, horizontal, location, pawn, scale, subtract, z

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "shark-contract.json"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
RC = pp.class_path(ROOM)
TAG = "river-shark:controller"
BESTIARY = "/Game/Lunden/Bestiary/BPC_LundenBestiary"  # #2965: the catch records the shark's card
SHARK_CARD = "fish:shark"  # src/bestiary.js / src/main.js onSharkCatch
TEXT = "KismetStringLibrary:"
ARRAY = "KismetArrayLibrary:"
LOOK_EVERY = 2.0  # s between looks for the shark's controller while it is not there
EARLY = ("SharkFind", "SharkWeigh", "SharkAppetite", "SharkHooked", "SharkMissShy")  # (early() and hooked())
LATE = ("SharkFindRoom", "SharkReadRow", "SharkSpot", "SharkRecord", "LandShark", "SharkMissed", "SharkAsk", "StrikeShark", "Strike",
        "SharkFrame", "LandSpearedShark", "SpearShark", "SpearSharkBack", "SpearSharkFrame")
METHODS = EARLY + LATE
EDITABLE = ("SharkSlip", "SharkStrikeS", "SharkShy", "SharkLanded", "SharkSlips", "SharkRefused", "SharkAsks", "LastSharkCommand",
            "SharkAt", "SharkYaw", "SharkWeight", "SpearVerdict", "SpearPending", "SpearLanded", "SpearSlips", "LastSpearCommand", "SharkPlings",
            "SharkPling")


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def variables():
    room = pp.BP.get_object_reference_type(u.load_class(None, RC))
    return {"Shark": ACTOR, "SharkLookAt": pp.REAL, "SharkShy": pp.REAL, "SharkWeight": pp.REAL, "SharkSlip": pp.REAL,
            "SharkStrikeS": pp.REAL, "SharkRoom": room, "SharkRow": pp.array(pp.STRING), "SharkRowOk": pp.BOOL, "SharkSeq": pp.INT,
            "SharkAt": pp.VEC, "SharkYaw": pp.REAL, "SharkBest": pp.REAL, "SharkFoot": pp.VEC, "SharkAlong": pp.VEC,
            "SharkLanded": pp.INT, "SharkSlips": pp.INT, "SharkRefused": pp.INT, "SharkAsks": pp.INT, "LastSharkCommand": pp.STRING,
            # #2355: the harpoon's shark (SpearShark): asked, the room's verdict (0 none yet, 1 ok, 2 lost), the spear back
            "SpearPending": pp.BOOL, "SpearAsking": pp.BOOL, "SpearSeq": pp.INT, "SpearVerdict": pp.INT, "SpearBack": pp.BOOL,
            "SpearSince": pp.REAL, "SpearLanded": pp.INT, "SpearSlips": pp.INT, "LastSpearCommand": pp.STRING,
            # #2355: onSharkCatch's sfx.pling(null, 0.8) and how often it played
            "SharkPling": pp.BP.get_object_reference_type(u.SoundBase), "SharkPlings": pp.INT}


def properties(C):
    c = C["catch"]
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    return {"SharkSlip": float(c["slip"]), "SharkStrikeS": float(c["strikeS"]), "SharkPling": fishing_audio.build(project)}


def now(g):
    return game_time(g)


def early(bp, C):
    """Before Appetite and TryBite (river_fishing_species.build) and FishingFrame, which call these."""
    c = C["catch"]
    g, _ = pp.function(bp, "SharkFind")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Shark"))))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now(g), B=g.get("SharkLookAt")))
    g.set("SharkLookAt", g.op("Add_DoubleDouble", A=now(g), B=LOOK_EVERY))
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=TAG)
    actors = pp.out(found, "OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=actors), B=0))
    g.set("Shark", g.item(actors, 0))

    # SharkWeigh: SharkWeight = the web's k for the shark round the float (0 when far, shy or not there)
    g, _ = pp.function(bp, "SharkWeigh")
    g.set("SharkWeight", 0.0)
    g.run(ME + "SharkFind")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Shark")))
    d = g.op("Vector_Distance2D", V1=location(g, g.get("Shark")), V2=g.get("WaterPoint"))
    near = g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=d, B=c["radiusCm"]),
                B=g.op("LessEqual_DoubleDouble", A=g.get("SharkShy"), B=now(g)))
    weight = g.op("Multiply_DoubleDouble", A=c["appetite"],
                  B=g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=1, B=g.op("Divide_DoubleDouble", A=d, B=c["radiusCm"]))))
    g.set("SharkWeight", g.op("SelectFloat", A=weight, B=0.0, bPickA=near))

    # SharkAppetite: the shark's weight as the last of Weights, in the sum and the count of biters near
    g, _ = pp.function(bp, "SharkAppetite")
    g.run(ME + "SharkWeigh")
    g.run(ARRAY + "Array_Add", TargetArray=g.get("Weights"), NewItem=g.get("SharkWeight"))
    g.set("AppetiteSum", g.op("Add_DoubleDouble", A=g.get("AppetiteSum"), B=g.get("SharkWeight")))
    g.set("Near", g.op("Add_IntInt", A=g.get("Near"), B=g.op("SelectInt", A=1, B=0, bPickA=g.op("Greater_DoubleDouble", A=g.get("SharkWeight"), B=0))))


def hooked(bp, C):
    """After Say; before TryBite, which calls it."""
    # SharkHooked: the pick was the shark (the index after the fish): Hooked -1 and the web's words
    g, _ = pp.function(bp, "SharkHooked")
    g.branch(g.op("EqualEqual_IntInt", A=g.get("Picked"), B=g.pure(ARRAY + "Array_Length", TargetArray=g.get("FishActors"))))
    g.set("Hooked", -1)
    g.run(ME + "Say", Words=C["texts"]["bite"])

    # SharkMissShy(Seconds): the bite not struck in time: that fish, or the shark, is shy for that long
    g, p = pp.function(bp, "SharkMissShy", [("Seconds", pp.REAL)])
    shark = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Hooked"), B=0))
    g.run(ARRAY + "Array_Set", TargetArray=g.get("FishShy"), Index=g.get("Hooked"),
          Item=g.op("Add_DoubleDouble", A=now(g), B=p["Seconds"]), bSizeToFit=False)
    s = g.fork(shark, g.y + 300)
    s.set("SharkShy", s.op("Add_DoubleDouble", A=now(s), B=p["Seconds"]))


def field(g, i):
    return g.item(g.get("SharkRow"), i)


def late(bp, C, phases):
    """After PutRod, SetPhase, Say, CountStat and LandCatch; before UseFishing and FishingFrameAll, which call these."""
    c, t = C["catch"], C["texts"]
    WAIT, BITE, FISH = phases["WAIT"], phases["BITE"], phases["FISH"]

    g, _ = pp.function(bp, "SharkFindRoom")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("SharkRoom"))))
    who = pawn(g)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=who))
    g.set("SharkRoom", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=who, ComponentClass=RC), ROOM))

    # SharkReadRow: the launcher's `rf-shark seed test roomMs sequence status` (in the river room), or SharkRowOk false
    g, _ = pp.function(bp, "SharkReadRow")
    g.set("SharkRowOk", False)
    g.run(ME + "SharkFindRoom")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("SharkRoom")))
    g.branch(g.get("Joined", RC, g.get("SharkRoom")))
    packet = g.get("Previous", RC, g.get("SharkRoom"))
    start = g.pure(TEXT + "FindSubstring", SearchIn=packet, Substring="\nrf-shark\t", bUseCase=True, bSearchFromEnd=False, StartPosition=0)
    g.branch(g.op("GreaterEqual_IntInt", A=start, B=0))
    first = g.op("Add_IntInt", A=start, B=1)
    end = g.pure(TEXT + "FindSubstring", SearchIn=packet, Substring="\n", bUseCase=True, bSearchFromEnd=False, StartPosition=first)
    total = g.pure(TEXT + "Len", S=packet)
    length = g.op("Subtract_IntInt", A=g.op("SelectInt", A=total, B=end, bPickA=g.op("Less_IntInt", A=end, B=0)), B=first)
    line = g.pure(TEXT + "GetSubstring", SourceString=packet, StartIndex=first, Length=length)
    g.set("SharkRow", g.pure(TEXT + "ParseIntoArray", SourceString=line, Delimiter="\t", CullEmptyStrings=False))
    g.set("SharkRowOk", g.op("EqualEqual_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("SharkRow")), B=6))

    # SharkSpot: sharkSpot: SHARK.landOff from the feet away from the river's centre line, on the ground (else at the feet's
    # height), the nose downstream (the line's direction: riverPoint's normal (-dz, dx) turned back, atan2(nz, -nx))
    g, _ = pp.function(bp, "SharkSpot")
    g.set("SharkBest", 1e12)
    last = g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("RiverPoints")), B=2)
    i, done = g.count(0, last)
    a, b = g.item(g.get("RiverPoints"), i), g.item(g.get("RiverPoints"), g.op("Add_IntInt", A=i, B=1))
    seg = horizontal(g, subtract(g, b, a))
    span = g.op("FMax", A=g.op("VSize", A=seg), B=.001)
    along = g.op("Divide_VectorFloat", A=seg, B=span)
    k = g.op("FClamp", Value=g.op("Dot_VectorVector", A=horizontal(g, subtract(g, location(g, pawn(g)), a)), B=along), Min=0, Max=span)
    foot = add(g, horizontal(g, a), g.op("Multiply_VectorFloat", A=along, B=k))
    d = g.op("VSize", A=subtract(g, horizontal(g, location(g, pawn(g))), foot))
    g.branch(g.op("Less_DoubleDouble", A=d, B=g.get("SharkBest")))
    g.set("SharkBest", d)
    g.set("SharkFoot", foot)
    g.set("SharkAlong", along)
    g = g.fork(done, 700)
    who = pawn(g)
    here = location(g, who)
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", g.get("CapsuleComponent", "/Script/Engine.Character", who))
    feet = g.op("Subtract_DoubleDouble", A=z(g, here), B=half)
    away = g.op("Vector_Normal2D", A=subtract(g, horizontal(g, here), g.get("SharkFoot")))
    xy = add(g, horizontal(g, here), scale(g, away, c["landOffCm"]))
    if not g.g.add_local_variable("Ignore", pp.array(ACTOR), ""):
        raise RuntimeError("Could not add the shark spot's trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run(ARRAY + "Array_Add", TargetArray=ignored, NewItem=who)
    top = add(g, xy, g.op("MakeVector", X=0, Y=0, Z=g.op("Add_DoubleDouble", A=feet, B=c["groundUpCm"])))
    bottom = add(g, xy, g.op("MakeVector", X=0, Y=0, Z=g.op("Subtract_DoubleDouble", A=feet, B=c["groundKeepCm"] + 50)))
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=top, End=bottom, TraceChannel="TraceTypeQuery1",
                      bTraceComplex=False, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    ground = g.pure("GameplayStatics:BreakHitResult", result="ImpactPoint", Hit=pp.out(trace, "OutHit"))
    close = g.op("BooleanAND", A=pp.out(trace, "ReturnValue"),
                 B=g.op("Less_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=z(g, ground), B=feet)), B=c["groundKeepCm"]))
    g.set("SharkAt", add(g, xy, g.op("MakeVector", X=0, Y=0, Z=g.op("SelectFloat", A=z(g, ground), B=feet, bPickA=close))))
    split = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("SharkAlong"))
    # Unreal's yaw of a mesh whose nose is its local +Y (the launcher's pose: -(the web's yaw) in degrees)
    g.set("SharkYaw", g.op("RadiansToDegrees", A=g.op("Atan2", Y=g.op("Multiply_DoubleDouble", A=pp.out(split, "X"), B=-1.0),
                                                       X=pp.out(split, "Y"))))

    # SharkRecord: main.js onSharkCatch: the stats' `sharkFin` (the score's first reward) and discoverCreature('fish:shark',
    # 'catch') (the book lives on the player controller)
    g, _ = pp.function(bp, "SharkRecord")
    g.run(ME + "CountStat", Key=C["score"]["key"], Amount=1)
    g.set("SharkPlings", g.op("Add_IntInt", A=g.get("SharkPlings"), B=1))  # #2355: sfx.pling?.(null, 0.8), without a position
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("SharkPling"))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    book = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(BESTIARY)), BESTIARY)
    g.run(pp.class_path(BESTIARY) + ":Record", book, Id=SHARK_CARD, Action="catch", Times=1)

    # LandShark: landShark: the rod at your feet, the fin in the hand, the catch counted (stats `sharkFin`: the score's first
    # reward), the line
    g, _ = pp.function(bp, "LandShark")
    g.run(ME + "PutRod")
    g.set("Catches", g.op("Add_IntInt", A=g.get("Catches"), B=1))
    g.set("SharkLanded", g.op("Add_IntInt", A=g.get("SharkLanded"), B=1))
    g.run(ME + "AddFin", Take=True)  # #2355: its fin into the hand (river_fishing_fin.py)
    g.run(ME + "Say", Words=t["landed"])
    g.run(ME + "SharkRecord")

    # SharkMissed: caught(-1, false): it tore loose (the room said no, or no answer); the float stays for the next bite
    g, _ = pp.function(bp, "SharkMissed")
    g.set("Misses", g.op("Add_IntInt", A=g.get("Misses"), B=1))
    g.set("SharkRefused", g.op("Add_IntInt", A=g.get("SharkRefused"), B=1))
    g.run(ME + "SetPhase", Phase=WAIT)
    g.run(ME + "Say", Words=t["slip"])

    # SharkAsk: the room's catchShark: `shared rf sc x y z yaw` with the landing pose (SharkAt, SharkYaw); the command in
    # LastSpearCommand (the rod copies it to LastSharkCommand)
    g, _ = pp.function(bp, "SharkAsk")
    at = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("SharkAt"))
    number = lambda v: g.pure(TEXT + "Conv_DoubleToString", InDouble=v)  # noqa: E731
    parts = ["shared\trf\tsc\t", number(pp.out(at, "X")), "\t", number(pp.out(at, "Y")), "\t", number(pp.out(at, "Z")), "\t",
             number(g.get("SharkYaw"))]
    command = parts[0]
    for part in parts[1:]:
        command = g.pure(TEXT + "Concat_StrStr", A=command, B=part)
    g.set("LastSpearCommand", command)
    g.set("SharkAsks", g.op("Add_IntInt", A=g.get("SharkAsks"), B=1))
    g.run(RC + ":SendShared", g.get("SharkRoom"), Command=g.get("LastSpearCommand"))

    # StrikeShark: strike() with the shark on the hook
    g, _ = pp.function(bp, "StrikeShark")
    held = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("RandomFloat"), B=g.get("SharkSlip")))
    s = g.fork(held, g.y + 400)
    s.set("SharkShy", s.op("Add_DoubleDouble", A=now(s), B=c["shyS"]))
    s.set("Misses", s.op("Add_IntInt", A=s.get("Misses"), B=1))
    s.set("SharkSlips", s.op("Add_IntInt", A=s.get("SharkSlips"), B=1))
    s.run(ME + "SetPhase", Phase=WAIT)
    s.run(ME + "Say", Words=t["slip"])
    g.run(ME + "SharkSpot")
    g.run(ME + "SetPhase", Phase=FISH)
    g.run(ME + "SharkReadRow")
    solo = g.branch(g.get("SharkRowOk"))
    g.fork(solo, g.y + 300).run(ME + "LandShark")
    g.set("SharkSeq", g.pure(TEXT + "Conv_StringToInt", InString=field(g, 4)))
    g.run(ME + "SharkAsk")
    g.set("LastSharkCommand", g.get("LastSpearCommand"))

    # Strike: E or the click on a bite: the shark's strike, else the fish's catch
    g, _ = pp.function(bp, "Strike")
    fish = g.branch(g.op("EqualEqual_IntInt", A=g.get("Hooked"), B=-1))
    g.run(ME + "StrikeShark")
    g.fork(fish, g.y + 300).run(ME + "LandCatch")

    # SharkFrame (every frame near the rod): in FISH, the room's answer to our request, or none in FISHING.wait.answer s
    g, _ = pp.function(bp, "SharkFrame")
    g.branch(g.op("EqualEqual_IntInt", A=g.get("Phase"), B=FISH))
    late_ = g.branch(g.op("LessEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now(g), B=g.get("StateSince")), B=c["answerS"]))
    g.fork(late_, g.y + 300).run(ME + "SharkMissed")
    g.run(ME + "SharkReadRow")
    g.branch(g.get("SharkRowOk"))
    g.branch(g.op("NotEqual_IntInt", A=g.pure(TEXT + "Conv_StringToInt", InString=field(g, 4)), B=g.get("SharkSeq")))
    status = field(g, 5)
    other = g.branch(g.pure(TEXT + "EqualEqual_StrStr", A=status, B="ok"))
    g.run(ME + "LandShark")
    n = g.fork(other, g.y + 300)
    n.branch(n.op("BooleanOR", A=n.pure(TEXT + "EqualEqual_StrStr", A=field(n, 5), B="no"),
                  B=n.pure(TEXT + "EqualEqual_StrStr", A=field(n, 5), B="timeout")))
    n.run(ME + "SharkMissed")
    spear(bp, C)


def spear(bp, C):
    """#2355: the harpoon's shark (src/harpoon.js strike / landed, src/fishing.js spear / landSpearedShark); BP_LundenHarpoon
    calls SpearShark when the spear meets the shark's fin and SpearSharkBack once the spear is in the gun again.
    - SpearShark: Fishing.spear({ shark }): the room is asked (SharkAsk, with SharkSpot's landing pose) or, without a room,
      it is yours at once (SpearVerdict 1).
    - SpearSharkFrame (every tick): the room's answer to the request (`ok` 1, `no` / `timeout` 2), or none within
      FISHING.wait.answer s (2, giveUpSpear); once the spear is back: landSpearedShark (1) or the slip's words (2).
    - LandSpearedShark: a fin laid at your feet (AddFin without taking it), the catch counted, the web's words, onSharkCatch."""
    c, t = C["catch"], C["texts"]
    g, _ = pp.function(bp, "LandSpearedShark")
    g.run(ME + "AddFin", Take=False)
    g.set("Catches", g.op("Add_IntInt", A=g.get("Catches"), B=1))
    g.set("SpearLanded", g.op("Add_IntInt", A=g.get("SpearLanded"), B=1))
    g.run(ME + "Say", Words=t["speared"])
    g.run(ME + "SharkRecord")

    g, _ = pp.function(bp, "SpearShark")
    g.set("SpearPending", True)
    g.set("SpearBack", False)
    g.set("SpearVerdict", 0)
    g.set("SpearSince", now(g))
    g.run(ME + "SharkSpot")
    g.run(ME + "SharkReadRow")
    solo = g.branch(g.get("SharkRowOk"))
    g.fork(solo, g.y + 300).set("SpearVerdict", 1)
    g.set("SpearSeq", g.pure(TEXT + "Conv_StringToInt", InString=field(g, 4)))
    g.set("SpearAsking", True)
    g.run(ME + "SharkAsk")

    g, _ = pp.function(bp, "SpearSharkBack")
    g.branch(g.get("SpearPending"))
    g.set("SpearBack", True)

    g, _ = pp.function(bp, "SpearSharkFrame")
    g.branch(g.get("SpearPending"))
    # the room's answer (or none in time)
    a = g.fork(g.branch(g.get("SpearAsking")), g.y + 900)
    late_ = g.branch(g.op("LessEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now(g), B=g.get("SpearSince")), B=c["answerS"]))
    lost = g.fork(late_, g.y + 300)
    lost.set("SpearAsking", False)
    lost.set("SpearVerdict", 2)
    g.run(ME + "SharkReadRow")
    g.branch(g.get("SharkRowOk"))
    g.branch(g.op("NotEqual_IntInt", A=g.pure(TEXT + "Conv_StringToInt", InString=field(g, 4)), B=g.get("SpearSeq")))
    g.set("SpearAsking", False)
    g.set("SpearVerdict", g.op("SelectInt", A=1, B=2, bPickA=g.pure(TEXT + "EqualEqual_StrStr", A=field(g, 5), B="ok")))
    # the spear back in the gun: what it brought (Harpoon.landed)
    a.branch(a.get("SpearBack"))
    a.branch(a.op("Greater_IntInt", A=a.get("SpearVerdict"), B=0))
    a.set("SpearPending", False)
    a.set("SpearBack", False)
    slip = a.branch(a.op("EqualEqual_IntInt", A=a.get("SpearVerdict"), B=1))
    a.run(ME + "LandSpearedShark")
    m = a.fork(slip, a.y + 300)
    m.set("SpearSlips", m.op("Add_IntInt", A=m.get("SpearSlips"), B=1))
    m.run(ME + "Say", Words=t["spearSlip"])
