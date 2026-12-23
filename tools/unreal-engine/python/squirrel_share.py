"""#2946: the squirrels follow a web player's shared squirrels (src/squirrelsync.js, room cloudflare/squirrels.js) instead of
the baked day, installed into BP_LundenSquirrel by squirrels.py.

The launcher (unreal/Launcher/SharedSquirrels.cs) is the room's follower: the game says whether its player is near the
squirrels (`shared sq 1|0`) and reads one row of its Shared table,
  sq follow lead on + 10 x (x y z yaw roll clip rate)
with each animal's pose as squirrels.js `pose` shows it in Unreal cm and degrees (the haunch, the actor's yaw, the nose-up
roll, the clip index and rate), or seven `-` for an animal no snapshot has carried. follow is 1 while a web leader's
snapshot came within SQUIRRELS.sync.follow s.

- TellNear (every second, the first squirrel only): the nearest squirrel's ground distance from the player decides, with
  the web's hysteresis (squirrels.js update: within SQUIRRELS.sync.enter m to join, beyond `leave` m to leave), never
  while snow lies (the web's winter has no squirrels out); the launcher tells the room 'on' / 'off'.
- ReadShare (every 0.1 s): the `sq` row from BPC_LundenSharedRoom's last packet; Shared while it follows and the row has
  this animal's pose.
- FollowPose (each tick while Shared): SquirrelSync.tick's glide, 1 - exp(-8 dt) of the way to the row's place (which
  the launcher has already carried on by the leader's speed) and of the turn, a jump when 15 m off; the roll and the clip
  at its rate as given. Back on the baked day (no web leader for 3 s, or away from the squirrels) the squirrel is where
  the hour puts it again (a jump, as the web's resync).
Deviations: the follower's dead reckoning does not stop at the bank of Höje å (squirrelsync.js asks the walkable rule,
which Unreal does not have; it is at most 0.6 s of the leader's speed), and a Windows player never leads (the launcher
yields the lead to a web player; nobody receives the baked day).
"""

import unreal as u

import player_parts as pp

ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
RC = pp.class_path(ROOM)
S = "KismetStringLibrary:"
A = "KismetArrayLibrary:"
ENTER_CM, LEAVE_CM = 12000.0, 16000.0  # src/config.js SQUIRRELS.sync.enter / leave (m)
JUMP_CM = 1500.0  # squirrelsync.js adopt: 15 m off, the follower jumps
GLIDE = 8.0  # squirrelsync.js tick: 1 - exp(-dt x 8)
READ_EVERY, TELL_EVERY = 0.1, 1.0
FIELDS = 4 + 10 * 7
TAG = "lunden:squirrel"  # every squirrel actor (squirrels.py), for the nearest one


def variables():
    room = pp.BP.get_object_reference_type(u.load_class(None, RC))
    return {"Index": pp.INT, "Room": room, "Shared": pp.BOOL, "WasShared": pp.BOOL, "ShareRow": pp.array(pp.STRING),
            "SharedAt": pp.VEC, "SharedYaw": pp.REAL, "SharedRoll": pp.REAL, "SharedClip": pp.INT, "SharedRate": pp.REAL,
            "ReadAt": pp.REAL, "Near": pp.BOOL, "NearCm": pp.REAL, "Follows": pp.INT}


FUNCTIONS = ("FindRoom", "ReadShare", "TellNear", "FollowPose", "Step")


def num(g, text):
    return g.pure(S + "Conv_StringToDouble", InString=text)


def find_room(bp):
    """FindRoom: the player's BPC_LundenSharedRoom, once the player exists."""
    g, _ = pp.function(bp, "FindRoom")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room"))))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    g.set("Room", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=RC), ROOM))


def read_share(bp, me):
    g, _ = pp.function(bp, "ReadShare")
    now = g.pure("KismetSystemLibrary:GetGameTimeInSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("ReadAt")))
    g.set("ReadAt", g.op("Add_DoubleDouble", A=g.pure("KismetSystemLibrary:GetGameTimeInSeconds"), B=READ_EVERY))
    g.set("Shared", False)
    g.run(me + "FindRoom")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")))
    g.branch(g.get("Joined", RC, g.get("Room")))
    packet = g.get("Previous", RC, g.get("Room"))
    at = g.pure(S + "FindSubstring", SearchIn=packet, Substring="\nsq\t", bUseCase=True, bSearchFromEnd=False, StartPosition=0)
    g.branch(g.op("GreaterEqual_IntInt", A=at, B=0))
    first = g.op("Add_IntInt", A=at, B=1)
    end = g.pure(S + "FindSubstring", SearchIn=packet, Substring="\n", bUseCase=True, bSearchFromEnd=False, StartPosition=first)
    total = g.pure(S + "Len", S=packet)
    length = g.op("Subtract_IntInt", A=g.op("SelectInt", A=total, B=end, bPickA=g.op("Less_IntInt", A=end, B=0)), B=first)
    line = g.pure(S + "GetSubstring", SourceString=packet, StartIndex=first, Length=length)
    g.set("ShareRow", g.pure(S + "ParseIntoArray", SourceString=line, Delimiter="\t", CullEmptyStrings=False))
    row = g.get("ShareRow")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=row), B=FIELDS))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.item(row, 1), B="1"))
    base = g.op("Add_IntInt", A=4, B=g.op("Multiply_IntInt", A=g.get("Index"), B=7))

    def cell(k):
        return g.item(g.get("ShareRow"), g.op("Add_IntInt", A=base, B=k))

    g.branch(g.pure(S + "NotEqual_StrStr", A=cell(0), B="-"))
    g.set("SharedAt", g.op("MakeVector", X=num(g, cell(0)), Y=num(g, cell(1)), Z=num(g, cell(2))))
    g.set("SharedYaw", num(g, cell(3)))
    g.set("SharedRoll", num(g, cell(4)))
    g.set("SharedClip", g.op("Clamp", Value=g.pure(S + "Conv_StringToInt", InString=cell(5)), Min=0,
                             Max=g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Clips")), B=1)))
    g.set("SharedRate", num(g, cell(6)))
    g.set("Shared", True)


def tell_near(bp, me):
    """TellNear (timer): the first squirrel tells the launcher whether the player is near any squirrel."""
    g, _ = pp.function(bp, "TellNear")
    g.branch(g.op("EqualEqual_IntInt", A=g.get("Index"), B=0))
    g.run(me + "FindRoom")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")))
    g.branch(g.get("Joined", RC, g.get("Room")))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    g.set("NearCm", 1e12)
    actors = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=TAG)
    animal, _, done = g.loop(actors)
    d = g.op("Vector_Distance2D", V1=g.pure("Actor:K2_GetActorLocation", target=animal),
             V2=g.pure("Actor:K2_GetActorLocation", target=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)))
    g.set("NearCm", g.op("FMin", A=g.get("NearCm"), B=d))
    t = g.fork(done, g.y + 500)
    reach = t.op("SelectFloat", A=LEAVE_CM, B=ENTER_CM, bPickA=t.get("Near"))
    t.set("Near", t.op("BooleanAND", A=t.op("Not_PreBool", A=t.get("Snow")), B=t.op("Less_DoubleDouble", A=t.get("NearCm"), B=reach)))
    t.run(RC + ":SendShared", t.get("Room"), Command=t.op("SelectString", A="shared\tsq\t1", B="shared\tsq\t0", bPickA=t.get("Near")))


def follow_pose(bp, me):
    """FollowPose: glide to the leader's pose (squirrelsync.js tick) and play its clip at its rate."""
    g, _ = pp.function(bp, "FollowPose")
    animal = g.get("Animal")
    k = g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Exp", A=g.op("Multiply_DoubleDouble", A=-GLIDE,
                                                                       B=g.pure("GameplayStatics:GetWorldDeltaSeconds"))))
    here = g.pure("Actor:K2_GetActorLocation", target=animal)
    jump = g.op("Greater_DoubleDouble", A=g.op("Vector_Distance2D", V1=here, V2=g.get("SharedAt")), B=JUMP_CM)
    k = g.op("SelectFloat", A=1.0, B=k, bPickA=jump)
    where = g.op("VLerp", A=here, B=g.get("SharedAt"), Alpha=k)
    yaw = g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=g.pure("Actor:K2_GetActorRotation", target=animal))
    turn = g.op("Add_DoubleDouble", A=yaw, B=g.op("Multiply_DoubleDouble", A=k, B=g.op(
        "NormalizeAxis", Angle=g.op("Subtract_DoubleDouble", A=g.get("SharedYaw"), B=yaw))))
    g.run("Actor:K2_SetActorLocationAndRotation", animal, NewLocation=where,
          NewRotation=g.op("MakeRotator", Roll=g.get("SharedRoll"), Pitch=0.0, Yaw=turn), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", animal, bNewHidden=g.get("Snow"))
    g.run(me + "PlayClip", Clip=g.get("SharedClip"), Rate=g.get("SharedRate"))  # (squirrel_motion.py, #2954)


def step(bp, me):
    """Step (each tick): the room's row, then the leader's pose or the baked day (its clip started afresh on return)."""
    g, _ = pp.function(bp, "Step")
    g.run(me + "ReadShare")
    g.run(me + "ReadCarry")  # #2947: the leader's `sq-carry` row (squirrel_carry.py)
    g.run(me + "FeedReward")  # #2947: the room committed a feed from this player's hand (squirrel_feed.py)
    baked = g.branch(g.get("Shared"))
    g.set("Off", False)  # #2947: the leader's squirrel is never our scared one
    g.set("Follows", g.op("Add_IntInt", A=g.get("Follows"), B=g.op("SelectInt", A=0, B=1, bPickA=g.get("WasShared"))))
    g.set("WasShared", True)
    g.run(me + "FollowPose")
    b = g.fork(baked, 400)
    b.set("ActiveClip", b.op("SelectInt", A=-1, B=b.get("ActiveClip"), bPickA=b.get("WasShared")))
    b.set("WasShared", False)
    b.run(me + "AdvanceDay")
    b.run(me + "WatchLure")  # #2947: a crouched, still player with a nut (squirrel_feed.py)
    calm = b.branch(b.get("Off"))  # #2947: scared or lured off its day, or watching for a scare or a lure
    scared = b.branch(b.op("GreaterEqual_IntInt", A=b.get("Phase"), B=10))
    b.run(me + "FeedStep")
    b.fork(scared, b.y + 200).run(me + "ScareStep")
    w = b.fork(calm, b.y + 400)
    w.run(me + "ScareCheck")
    w.run(me + "FeedCheck")


def install(bp, me):
    find_room(bp)
    read_share(bp, me)
    tell_near(bp, me)
    follow_pose(bp, me)
    step(bp, me)
