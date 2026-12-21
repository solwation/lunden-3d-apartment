"""#2962: the paddock ponies shared with web players (src/paddock.js #1644, room cloudflare/paddock.js RoomPaddock), installed
into BP_LundenPaddockPony by paddock_ponies.py.

The launcher (unreal/Launcher/SharedPaddock.cs) speaks the room's `pk` messages. The room decides by the player's feet who
is at the paddock and makes the earliest the leader; it has no way to step back. The game reads one row of its Shared table,
  pd follow lead others seq + 2 x (x y yaw gait state) + 2 x hay + pet i x y
(Unreal cm, the actor's yaw in degrees, paddock_ponies.py GAITS, src/paddock.js PONY_STATES; `-` before a snapshot).

- ReadShare (every 0.1 s, from AdvancePatrol): Shared while a web leader's snapshot is fresh (follow 1) and has this pony;
  a new snapshot (seq) starts a glide from where the pony stands (a jump when NET.jump m off). ShareLeads while this
  client leads for somebody (lead 1, others > 0). ReadPet: a pat the room forwarded to us as leader (a new number for
  this pony) is a pat from the patter's feet that neither counts nor discovers here (src/paddock.js pet(i, from)).
- FollowStep (each tick while Shared, instead of the day): src/paddock.js followPony: from where it was drawn to the
  snapshot's place over one snapshot interval (NET.every), the heading the short way, on the ground (a trace as WalkTo);
  the snapshot's gait (or the pet clip while this player's own pat lasts), the leader's hay. A pony the leader shows
  petted that is not petted here whinnies and sends its hearts up (onNet's petShow).
- Unshare (the first tick after): the curiosity's walk home (StartHome) to where its day has got to, as after a visit;
  under cover or in winter the shelter logic carries on from where it stands.
- ReportShare (every second while ShareLeads): `shared pd s <Index> <x> <y> <yaw> <state> <hay>`, this pony as src/paddock.js
  snapshot describes it (pet while petted, watch while watching, feed while grazing at the hay, else its gait).
- SendPet (at the start of Pet, not for a remote pat): `shared pd pet <Index>`; the launcher sends it only while it follows.
Deviations: no grass mask (#2951), no `gone` (the web never sets it now); the leader's ponies are the baked day.
"""

import unreal as u

import build_stats as stats
import player_parts as pp

ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
RC = pp.class_path(ROOM)
S = "KismetStringLibrary:"
A = "KismetArrayLibrary:"
FIELDS = 5 + 2 * 5 + 2 + 4  # SharedPaddock.Fields
EVERY = 1.0  # src/paddock.js NET.every (s): one snapshot interval, the follower's glide
JUMP_CM = 600.0  # NET.jump (m): beyond it the follower places the pony
READ_EVERY, REPORT_EVERY = 0.1, 1.0
PET_STATE, WATCH_STATE, FEED_STATE = 4, 3, 5  # PONY_STATES
SEND_PET = "shared\tpd\tpet\t"
REPORT = "shared\tpd\ts\t"


def variables(room_type):
    return {"Room": room_type, "Shared": pp.BOOL, "WasShared": pp.BOOL, "ShareLeads": pp.BOOL, "ShareRow": pp.array(pp.STRING),
            "ShareReadAt": pp.REAL, "ShareSeq": pp.INT, "SharedTo": pp.VEC, "SharedToYaw": pp.REAL, "GlideFrom": pp.VEC,
            "GlideFromYaw": pp.REAL, "GlideT": pp.REAL, "SharedGait": pp.INT, "SharedState": pp.INT, "LastSharedState": pp.INT,
            "SharedHay": pp.REAL, "PetSeen": pp.INT, "RemotePat": pp.BOOL, "NewPat": pp.BOOL, "Follows": pp.INT,
            "ShareReport": pp.STRING, "PetsSent": pp.INT}


def room_type():
    return pp.BP.get_object_reference_type(u.load_class(None, RC))


FUNCTIONS = ("FindRoom", "CountPet", "SendPet", "ReadPet", "ReadShare", "FollowStep", "Unshare", "ReportShare")


def num(g, text):
    return g.pure(S + "Conv_StringToDouble", InString=text)


def integer(g, text):
    return g.pure(S + "Conv_StringToInt", InString=text)


def join(g, *parts):
    out = parts[0]
    for part in parts[1:]:
        out = g.pure(S + "Concat_StrStr", A=out, B=part)
    return out


def find_room(bp):
    """FindRoom: the player's BPC_LundenSharedRoom, once the player exists."""
    g, _ = pp.function(bp, "FindRoom")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room"))))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    g.set("Room", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=RC), ROOM))


def send_pet(bp, me):
    """SendPet (Pet's first step): this player's own pat goes to the room as `shared pd pet <Index>`."""
    # #2876: CountPet: main.js paddock.onPet, bump('ponyPets'): a fresh pat, not one while it is still petted (Pet calls
    # SendPet before it sets PetT)
    g, _ = pp.function(bp, "CountPet")
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0))
    g.run(stats.ME + "Bump", stats.local_stats(g), Key="ponyPets", Amount=1)

    g, _ = pp.function(bp, "SendPet")
    g.branch(g.op("Not_PreBool", A=g.get("RemotePat")))
    g.run(me + "CountPet")
    g.run(me + "FindRoom")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")))
    g.branch(g.get("Joined", RC, g.get("Room")))
    g.set("PetsSent", g.op("Add_IntInt", A=g.get("PetsSent"), B=1))
    g.run(RC + ":SendShared", g.get("Room"), Command=join(g, SEND_PET, g.pure(S + "Conv_IntToString", InInt=g.get("Index"))))


def read_pet(bp, me):
    """ReadPet: a pat the room forwarded to us as leader: a new number for this pony is a pat from the patter's feet."""
    g, _ = pp.function(bp, "ReadPet")
    row = g.get("ShareRow")
    seq = integer(g, g.item(row, 17))
    g.branch(g.op("Greater_IntInt", A=seq, B=g.get("PetSeen")))
    g.set("PetSeen", integer(g, g.item(g.get("ShareRow"), 17)))
    g.branch(g.op("EqualEqual_IntInt", A=integer(g, g.item(g.get("ShareRow"), 18)), B=g.get("Index")))
    z = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))), "Z")
    at = g.op("MakeVector", X=num(g, g.item(g.get("ShareRow"), 19)), Y=num(g, g.item(g.get("ShareRow"), 20)), Z=g.op("Add_DoubleDouble", A=z, B=150.0))
    g.set("RemotePat", True)
    g.run(me + "Pet", From=at)
    g.set("RemotePat", False)


def read_share(bp, me):
    """ReadShare (every READ_EVERY s): the `pd` row from BPC_LundenSharedRoom's last packet."""
    g, _ = pp.function(bp, "ReadShare")
    now = g.pure("KismetSystemLibrary:GetGameTimeInSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("ShareReadAt")))
    g.set("ShareReadAt", g.op("Add_DoubleDouble", A=g.pure("KismetSystemLibrary:GetGameTimeInSeconds"), B=READ_EVERY))
    g.set("Shared", False)
    g.set("ShareLeads", False)
    g.run(me + "FindRoom")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")))
    g.branch(g.get("Joined", RC, g.get("Room")))
    packet = g.get("Previous", RC, g.get("Room"))
    at = g.pure(S + "FindSubstring", SearchIn=packet, Substring="\npd\t", bUseCase=True, bSearchFromEnd=False, StartPosition=0)
    g.branch(g.op("GreaterEqual_IntInt", A=at, B=0))
    first = g.op("Add_IntInt", A=at, B=1)
    end = g.pure(S + "FindSubstring", SearchIn=packet, Substring="\n", bUseCase=True, bSearchFromEnd=False, StartPosition=first)
    total = g.pure(S + "Len", S=packet)
    length = g.op("Subtract_IntInt", A=g.op("SelectInt", A=total, B=end, bPickA=g.op("Less_IntInt", A=end, B=0)), B=first)
    line = g.pure(S + "GetSubstring", SourceString=packet, StartIndex=first, Length=length)
    g.set("ShareRow", g.pure(S + "ParseIntoArray", SourceString=line, Delimiter="\t", CullEmptyStrings=False))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("ShareRow")), B=FIELDS))
    row = g.get("ShareRow")
    g.set("ShareLeads", g.op("BooleanAND", A=g.pure(S + "EqualEqual_StrStr", A=g.item(row, 2), B="1"),
                             B=g.pure(S + "NotEqual_StrStr", A=g.item(g.get("ShareRow"), 3), B="0")))
    g.run(me + "ReadPet")
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.item(g.get("ShareRow"), 1), B="1"))
    base = g.op("Add_IntInt", A=5, B=g.op("Multiply_IntInt", A=g.get("Index"), B=5))

    def cell(k):
        return g.item(g.get("ShareRow"), g.op("Add_IntInt", A=base, B=k))

    g.branch(g.pure(S + "NotEqual_StrStr", A=cell(0), B="-"))
    g.set("SharedTo", g.op("MakeVector", X=num(g, cell(0)), Y=num(g, cell(1)), Z=0.0))
    g.set("SharedToYaw", num(g, cell(2)))
    g.set("SharedGait", g.op("Clamp", Value=integer(g, cell(3)), Min=0, Max=3))
    g.set("SharedState", integer(g, cell(4)))
    hay = g.item(g.get("ShareRow"), g.op("Add_IntInt", A=15, B=g.get("Index")))
    g.set("SharedHay", g.op("SelectFloat", A=-1.0, B=num(g, hay), bPickA=g.pure(S + "EqualEqual_StrStr", A=hay, B="-")))
    g.set("Shared", True)
    seq = integer(g, g.item(g.get("ShareRow"), 4))
    g.branch(g.op("NotEqual_IntInt", A=seq, B=g.get("ShareSeq")))
    g.set("ShareSeq", integer(g, g.item(g.get("ShareRow"), 4)))
    here = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    jump = g.op("Greater_DoubleDouble", A=g.op("Vector_Distance2D", V1=here, V2=g.get("SharedTo")), B=JUMP_CM)
    g.set("GlideT", g.op("SelectFloat", A=1.0, B=0.0, bPickA=jump))
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=g.get("Bird"))), "Yaw")
    g.set("GlideFrom", g.pure("Actor:K2_GetActorLocation", target=g.get("Bird")))
    g.set("GlideFromYaw", yaw)


def follow_step(bp, me, pet_gait):
    """FollowStep(Delta): src/paddock.js followPony, the snapshot's gait and hay, and onNet's petShow."""
    g, p = pp.function(bp, "FollowStep", [("Delta", pp.REAL)])
    g.set("Follows", g.op("Add_IntInt", A=g.get("Follows"), B=g.op("SelectInt", A=0, B=1, bPickA=g.get("WasShared"))))
    g.set("WasShared", True)
    g.set("Returning", False)
    g.set("GlideT", g.op("FMin", A=1.0, B=g.op("Add_DoubleDouble", A=g.get("GlideT"), B=g.op("Divide_DoubleDouble", A=p["Delta"], B=EVERY))))
    to = g.op("VLerp", A=g.get("GlideFrom"), B=g.get("SharedTo"), Alpha=g.get("GlideT"))
    nx = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=to), "X")
    ny = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=to), "Y")
    hz = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))), "Z")
    yaw = g.op("Add_DoubleDouble", A=g.get("GlideFromYaw"), B=g.op("Multiply_DoubleDouble", A=g.get("GlideT"), B=g.op(
        "NormalizeAxis", Angle=g.op("Subtract_DoubleDouble", A=g.get("SharedToYaw"), B=g.get("GlideFromYaw")))))
    # the ground under the place (as WalkTo: the camera channel, the player ignored)
    start = g.op("MakeVector", X=nx, Y=ny, Z=g.op("Add_DoubleDouble", A=hz, B=300.0))
    end = g.op("MakeVector", X=nx, Y=ny, Z=g.op("Subtract_DoubleDouble", A=hz, B=600.0))
    ignored = g.named("Utilities|Array|MakeArray")
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery2",
                  bTraceComplex=False, ActorsToIgnore=pp.out(ignored, "Array"), bIgnoreSelf=True)
    pp.link(g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), pp.inp(ignored, "[0]"))
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    ground = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=pp.out(hit, "ImpactPoint")), "Z")
    z = g.op("SelectFloat", A=ground, B=hz, bPickA=pp.out(trace, "ReturnValue"))
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Bird"), NewLocation=g.op("MakeVector", X=nx, Y=ny, Z=z),
          NewRotation=g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw), bSweep=False, bTeleport=True)
    g.set("PetT", g.op("Subtract_DoubleDouble", A=g.get("PetT"), B=p["Delta"]))
    g.run(me + "PlayGait", Gait=g.op("SelectInt", A=pet_gait, B=g.get("SharedGait"),
                                     bPickA=g.op("Greater_DoubleDouble", A=g.get("PetT"), B=0.0)))
    g.set("HayAmount", g.op("SelectFloat", A=g.get("SharedHay"), B=g.get("HayAmount"),
                            bPickA=g.op("GreaterEqual_DoubleDouble", A=g.get("SharedHay"), B=0.0)))
    g.run(me + "ShowHay")
    g.set("NewPat", g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("SharedState"), B=PET_STATE),
                         B=g.op("NotEqual_IntInt", A=g.get("LastSharedState"), B=PET_STATE)))
    g.set("LastSharedState", g.get("SharedState"))
    g.branch(g.get("NewPat"))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0))
    nose = g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=g.get("Bird")),
                B=g.op("Multiply_VectorFloat", A=g.pure("Actor:GetActorRightVector", target=g.get("Bird")),
                        B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=300.0)))  # #3208: a number literal on B would be dropped (zero)
    g.set("RemotePat", True)
    g.run(me + "Pet", From=nose)
    g.set("RemotePat", False)


def unshare(bp, me, mode_is):
    """Unshare: the first tick without a leader: back to the day from where the pony stands."""
    g, _ = pp.function(bp, "Unshare")
    g.branch(g.get("WasShared"))
    g.set("WasShared", False)
    g.set("ShareSeq", -1)
    g.set("LastSharedState", -1)
    g.branch(mode_is(g, "patrol", "curious", "watch", "home"))
    g.run(me + "StartHome")


def report_share(bp, me, mode_is, gaits):
    """ReportShare (timer): while this client leads for somebody, this pony as a snapshot entry for the launcher."""
    g, _ = pp.function(bp, "ReportShare")
    g.branch(g.get("ShareLeads"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")))
    gait = g.get("ActiveGait")
    feeding = g.op("BooleanAND", A=mode_is(g, "patrol"), B=g.op("GreaterEqual_IntInt", A=g.item(g.get("Feeds"), g.op("FFloor", A=g.get("Cursor"))), B=0))
    m1 = g.op("SelectInt", A=2, B=0, bPickA=g.op("EqualEqual_IntInt", A=gait, B=gaits.index("walk")))
    m2 = g.op("SelectInt", A=g.op("SelectInt", A=FEED_STATE, B=1, bPickA=feeding), B=m1,
              bPickA=g.op("EqualEqual_IntInt", A=g.get("ActiveGait"), B=gaits.index("graze")))
    m3 = g.op("SelectInt", A=WATCH_STATE, B=m2, bPickA=mode_is(g, "watch"))
    state = g.op("SelectInt", A=PET_STATE, B=m3, bPickA=g.op("Greater_DoubleDouble", A=g.get("PetT"), B=0.0))
    loc = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    split = g.node_of("KismetMathLibrary:BreakVector", InVec=loc)
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=g.get("Bird"))), "Yaw")
    d2s = lambda v: g.pure(S + "Conv_DoubleToString", InDouble=v)  # noqa: E731
    g.set("ShareReport", join(g, REPORT, g.pure(S + "Conv_IntToString", InInt=g.get("Index")), "\t", d2s(pp.out(split, "X")), "\t",
                              d2s(pp.out(split, "Y")), "\t", d2s(yaw), "\t", g.pure(S + "Conv_IntToString", InInt=state), "\t",
                              d2s(g.get("HayAmount"))))
    g.run(RC + ":SendShared", g.get("Room"), Command=g.get("ShareReport"))
