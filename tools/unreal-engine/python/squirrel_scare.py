"""#2947: a player who runs or rises near a squirrel on the ground, or comes right up to it, frightens it up a tree
(src/squirrelbrain.js scared / frighten / startToTree(flee), src/squirrels.js trackVisitor; #1698), installed into
BP_LundenSquirrel by squirrels.py.

The web's rule: a squirrel in a ground state (foraging, eating, running about) is scared by a visitor within SQUIRRELS.touch
(1.5 m), or within its look's `shy` x SQUIRRELS.scareReach who moves faster than SQUIRRELS.scareSpeed (1.1 m/s) or rose
from a crouch within SQUIRRELS.roseFor (1.5 s). It then flees at SQUIRRELS.flee x its speed to the nearest trunk, climbs it
and stays calm for SQUIRRELS.scareTime (14-30 s) x its `calm` before it carries on (measurements.site.squirrels.scare).

Unreal: ScareCheck runs after AdvanceDay every 0.1 s while the baked day shows the squirrel out on the ground (an idle,
run, flick or eat key with the ground within GROUND_CM under it) and the local player's ground distance, speed and crouch
meet the rule. The squirrel then leaves its baked day (Off) and ScareStep places it:
  1 flee: straight over the ground (a trace for its height) at the flee speed to the foot of the nearest trunk it climbs in
    its own baked day (the first key of each climb rising at least CLIMB_CM, ClimbFrom / ClimbTo);
  2 up: that climb's own keys (the spiral on the drawn trunk, at the baked pace);
  3 calm: it clings at the climb's top for the calm time, then waits until its baked day is on the ground again (or in the
    drey: it goes in);
  4 down: the same keys backwards, head first;
  5 back: over the ground at the run speed to where the hour now puts it in its day, and rejoins it.
The other players frighten it too (#3350, the web leader's `cand`: squirrels.js watchPlayer, squirrelbrain.js scared):
WatchPeers applies the same rule to every BP_LundenPeer that is not away (its feet, SpeedCm, and a rise from its Crouch
within RoseSeconds, tracked per peer in PeerSeen / PeerCrouched / PeerRoseUntil). Every Windows player plays the same
baked day and sees the same peers, so they see the same squirrel take fright.
Each scare counts Scares; only a scare the local player caused (ByMe) records the bestiary's `squirrel:<name>` `scare`
(BPC_LundenBestiary.Record), as the web's onScare does for the local player alone. Deviations: the flight runs straight (the web's moveTo keeps to the walkable ground); the trunk is one of the
squirrel's own baked climbs, not any tree of the web's graph; the way back may end with a jump up a trunk when the day
has climbed one meanwhile.
"""

import unreal as u

import player_parts as pp
import squirrel_motion

V, R, I, B = pp.VEC, pp.REAL, pp.INT, pp.BOOL
BESTIARY = "/Game/Lunden/Bestiary/BPC_LundenBestiary"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"  # #3350: another player's ghost (build_network_peers.py)
PEER_TRACK = 16  # the per-peer rise tracking starts afresh beyond this many peers seen (squirrels.js keeps its track at 8)
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
K = "KismetSystemLibrary:"
A = "KismetArrayLibrary:"
GROUND_CM = 40.0  # the squirrel counts as on the ground with the surface this close under its haunch (*guess*)
CLIMB_CM = 150.0  # a baked climb that rises this much is a trunk to flee up (*guess*)
ESTIMATE_CM, ABOVE_CM = 600.0, 100.0  # #3350/#3362: without a traced surface, a climb from more than ABOVE_CM over the lowest ground-clip key within ESTIMATE_CM starts on a limb (*guess*)
TRUNK_SAME_CM = 100.0  # climbs starting this close together are the same trunk
CHECK_EVERY = 0.1
IDLE, RUN, FLICK, CLIMB, EAT = 0, 1, 2, 3, 4  # export-squirrels.js SQUIRREL_CLIPS

VARS = {
    "Off": B, "Phase": I, "BakedAt": V, "BakedRot": pp.ROT, "BakedOut": B, "ClimbFrom": pp.array(I), "ClimbTo": pp.array(I),
    "Speed": R, "ShyCm": R, "Calm": R, "TouchCm": R, "ReachFactor": R, "ScareSpeedCm": R, "RoseSeconds": R, "CalmMin": R,
    "CalmMax": R, "FleeCm": R, "RunCm": R, "Pick": I, "PhaseT": R, "CalmUntil": R, "WasCrouched": B, "RoseUntil": R,
    "CheckAt": R, "Scares": I, "DiscoveryId": pp.STRING, "Here": V, "HereRot": pp.ROT, "Goal": V, "GroundHit": B, "GroundAt": R,
    "PlayerAt": V, "PlayerSpeed": R, "Best": R, "Reached": B, "Gap": R, "StepCm": R,
    "ByMe": B, "PeerFright": B, "PeerSeen": pp.array(ACTOR), "PeerCrouched": pp.array(B), "PeerRoseUntil": pp.array(R),
    "PeerIndex": I,
}
FUNCTIONS = ("GroundUnder", "PlayClip", "PoseAt", "Place", "OnGround", "Watch", "WatchPeers", "StartScare", "ScareCheck", "RunTo",
             "ScareStep")


def now(g):
    return g.pure(K + "GetGameTimeInSeconds")


def climbs(day, grounded=None):
    """The first and last key of each baked climb that starts on the ground and rises CLIMB_CM, one per trunk.
    #3350: `grounded(cm)` (squirrels.py: a trace in the site's collision) leaves out a climb that starts on a limb after a
    run along it (the run clip before it is not the ground). Where the trace finds no surface (None: the home block has no
    ground collision, nor have the river park's banks outside the collected zones) the lowest key of a ground clip within
    ESTIMATE_CM stands for the ground (#3362: a climb out of a crown after a run along a limb starts metres above it)."""
    times, clip, cm = day["times"], day["clip"], day["cm"]
    out, i, n = [], 0, len(times)
    while i < n:
        if clip[i] != CLIMB:
            i += 1
            continue
        j = i
        while j + 1 < n and clip[j + 1] == CLIMB:
            j += 1
        from_ground = i > 0 and clip[i - 1] in (IDLE, RUN, FLICK, EAT) and (grounded is None or on_ground_at(day, i, grounded))
        if from_ground and cm[j][2] - cm[i][2] >= CLIMB_CM and times[j] > times[i]:
            if all((cm[i][0] - cm[a][0]) ** 2 + (cm[i][1] - cm[a][1]) ** 2 > TRUNK_SAME_CM ** 2 for a, _ in out):
                out.append((i, j))
        i = j + 1
    return out


def on_ground_at(day, i, grounded):
    """#3350: whether key i stands on the ground: the trace, else the lowest ground-clip key near it (see climbs)."""
    found = grounded(day["cm"][i])
    if found is not None:
        return found
    x, y, z = day["cm"][i]
    near = [c[2] for c, k in zip(day["cm"], day["clip"]) if k in (IDLE, RUN, FLICK, EAT)
            and (c[0] - x) ** 2 + (c[1] - y) ** 2 < ESTIMATE_CM ** 2]
    return not near or z - min(near) < ABOVE_CM


def defaults(spec, row, index, grounded=None):
    """The instance values of one squirrel's scare layer."""
    scare = spec["scare"]
    look = scare["animals"][index]
    if look["name"] != row["name"]:
        raise RuntimeError("measurements.json site.squirrels.scare lists another squirrel order: export again")
    pairs = climbs(row["day"], grounded)
    if not pairs:
        raise RuntimeError(f"Squirrel {row['name']} climbs no trunk in its baked day to flee up")
    return {"ClimbFrom": [a for a, _ in pairs], "ClimbTo": [b for _, b in pairs], "Speed": float(look["speed"]),
            "ShyCm": float(look["shyCm"]), "Calm": float(look["calm"]), "TouchCm": float(scare["touchCm"]),
            "ReachFactor": float(scare["reachFactor"]), "ScareSpeedCm": float(scare["speedCmPerSec"]),
            "RoseSeconds": float(scare["roseSeconds"]), "CalmMin": float(scare["calmSeconds"][0]),
            "CalmMax": float(scare["calmSeconds"][1]), "FleeCm": float(scare["fleeCmPerSec"]),
            "RunCm": float(scare["runCmPerSec"]), "DiscoveryId": f"squirrel:{row['name']}"}


def in_season(g, key):
    """#3350: whether the baked key lies in the season's day (squirrels.py DayBase ... + DAY)."""
    t = g.item(g.get("Times"), key)
    return g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=t, B=g.get("DayBase")),
                B=g.op("Less_DoubleDouble", A=t, B=g.op("Add_DoubleDouble", A=g.get("DayBase"), B=86400.0)))


def ground_under(bp):
    """GroundUnder(P): GroundHit and GroundAt, the first surface under P (from 60 cm above to 400 cm below)."""
    g, p = pp.function(bp, "GroundUnder", [("P", V)])
    up = g.op("Add_VectorVector", A=p["P"], B=g.op("MakeVector", X=0.0, Y=0.0, Z=60.0))
    down = g.op("Subtract_VectorVector", A=p["P"], B=g.op("MakeVector", X=0.0, Y=0.0, Z=400.0))
    node = g.node_of(K + "LineTraceSingle", Start=up, End=down, TraceChannel="TraceTypeQuery1", bTraceComplex=False, bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(node, "OutHit"))
    g.set("GroundHit", pp.out(node, "ReturnValue"))
    g.set("GroundAt", g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=pp.out(hit, "ImpactPoint")))


def pose_at(bp, me):
    """PoseAt(T): Here / HereRot, the baked day at its own clock T (FindKey, straight interpolation as AdvanceDay)."""
    g, p = pp.function(bp, "PoseAt", [("T", R)])
    g.set("Clock", p["T"])
    g.run(me + "FindKey")
    times = g.get("Times")
    key = g.get("Key")
    after = g.op("Min", A=g.op("Add_IntInt", A=key, B=1), B=g.op("Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=times), B=1))
    t0 = g.item(times, key)
    span = g.op("FMax", A=g.op("Subtract_DoubleDouble", A=g.item(times, after), B=t0), B=0.001)
    alpha = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("Clock"), B=t0), B=span), Min=0.0, Max=1.0)
    g.set("Here", g.op("VLerp", A=g.item(g.get("Positions"), key), B=g.item(g.get("Positions"), after), Alpha=alpha))
    g.set("HereRot", g.op("RLerp", A=g.item(g.get("Rotations"), key), B=g.item(g.get("Rotations"), after), Alpha=alpha, bShortestPath=True))


def place(bp):
    g, _ = pp.function(bp, "Place")
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Animal"), NewLocation=g.get("Here"), NewRotation=g.get("HereRot"),
          bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", g.get("Animal"), bNewHidden=g.get("Snow"))


def on_ground(bp, me):
    """OnGround -> Yes: the baked day shows the squirrel out on the ground (a ground clip, the surface under it)."""
    g, p = pp.function(bp, "OnGround", [], [("Yes", B)])
    no = g.branch(g.get("BakedOut"))
    want = g.get("Want")
    ground_clip = g.op("BooleanOR", A=g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=want, B=IDLE), B=g.op("EqualEqual_IntInt", A=want, B=RUN)),
                       B=g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=want, B=FLICK), B=g.op("EqualEqual_IntInt", A=want, B=EAT)))
    no2 = g.branch(ground_clip)
    g.run(me + "GroundUnder", P=g.get("BakedAt"))
    z = g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=g.get("BakedAt"))
    g.ret(Yes=g.op("BooleanAND", A=g.get("GroundHit"), B=g.op("Less_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=z, B=g.get("GroundAt"))), B=GROUND_CM)))
    n = g.fork(no, g.y + 300)
    n.ret(Yes=False)
    n2 = g.fork(no2, g.y + 500)
    n2.ret(Yes=False)


def watch(bp):
    """Watch: the local player's feet, ground speed and a rise from a crouch (squirrels.js trackVisitor `rose`)."""
    g, _ = pp.function(bp, "Watch")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    g.set("PlayerAt", g.pure("Actor:K2_GetActorLocation", target=pawn))
    v = g.pure("Actor:GetVelocity", target=pawn)
    g.set("PlayerSpeed", g.op("VSizeXY", A=v))
    moves = g.pure("Pawn:GetMovementComponent", target=pawn)
    crouched = g.pure("NavMovementComponent:IsCrouching", target=moves)
    rose = g.op("BooleanAND", A=g.get("WasCrouched"), B=g.op("Not_PreBool", A=crouched))
    g.set("RoseUntil", g.op("SelectFloat", A=g.op("Add_DoubleDouble", A=now(g), B=g.get("RoseSeconds")), B=g.get("RoseUntil"), bPickA=rose))
    g.set("WasCrouched", g.pure("NavMovementComponent:IsCrouching", target=g.pure("Pawn:GetMovementComponent", target=pawn)))


def start_scare(bp, me):
    """StartScare: off the baked day towards the nearest trunk foot; counts and records the scare."""
    g, _ = pp.function(bp, "StartScare")
    g.set("Off", True)
    g.set("Phase", 1)
    g.set("PhaseT", 0.0)
    g.set("Here", g.get("BakedAt"))
    g.set("HereRot", g.get("BakedRot"))
    g.set("Pick", 0)
    g.set("Best", 1e12)
    item, index, done = g.loop(g.get("ClimbFrom"))
    g.branch(in_season(g, item))  # #3350: a trunk of this season's day
    d = g.op("Vector_Distance2D", V1=g.item(g.get("Positions"), item), V2=g.get("BakedAt"))
    g.branch(g.op("Less_DoubleDouble", A=d, B=g.get("Best")))
    g.set("Best", d)
    g.set("Pick", index)
    t = g.fork(done, g.y + 400)
    t.set("Scares", t.op("Add_IntInt", A=t.get("Scares"), B=1))
    t.branch(t.get("ByMe"))  # #3350: the book counts only the local player's scares (squirrels.js onScare: cand[0])
    pc = t.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)  # (the book lives on the player controller)
    t.branch(t.pure(K + "IsValid", Object=pc))
    book = pp.cast_component(t, t.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(BESTIARY)), BESTIARY)
    t.run(pp.class_path(BESTIARY) + ":Record", book, Id=t.get("DiscoveryId"), Action="scare", Times=1)


def watch_peers(bp):
    """WatchPeers (#3350): PeerFright, whether another player's ghost frightens it (squirrelbrain.js scared over the
    leader's `cand`: within touch, or within the shy reach moving faster than scareSpeed or just risen from a crouch)."""
    peer_class = u.load_class(None, PEER)
    if not peer_class:
        raise RuntimeError("BP_LundenPeer is required for the other players' scares: build the network first")
    g, _ = pp.function(bp, "WatchPeers")
    g.set("PeerFright", False)
    seen = g.pure(A + "Array_Length", TargetArray=g.get("PeerSeen"))
    g.run(A + "Array_Resize", TargetArray=g.get("PeerSeen"), Size=g.op("SelectInt", A=0, B=seen, bPickA=g.op("Greater_IntInt", A=seen, B=PEER_TRACK)))
    actors = g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=PEER)
    item, _, _ = g.loop(actors)
    peer = g.cast(item, ("CastToActor",), u.Actor.static_class(), peer_class)
    g.branch(g.op("Not_PreBool", A=g.get("Away", PEER, peer)))
    g.run(A + "Array_AddUnique", TargetArray=g.get("PeerSeen"), NewItem=item)
    size = g.pure(A + "Array_Length", TargetArray=g.get("PeerSeen"))
    g.run(A + "Array_Resize", TargetArray=g.get("PeerCrouched"), Size=size)
    g.run(A + "Array_Resize", TargetArray=g.get("PeerRoseUntil"), Size=g.pure(A + "Array_Length", TargetArray=g.get("PeerSeen")))
    g.set("PeerIndex", g.pure(A + "Array_Find", TargetArray=g.get("PeerSeen"), ItemToFind=item))
    crouch = g.get("Crouch", PEER, peer)
    rose = g.op("BooleanAND", A=g.item(g.get("PeerCrouched"), g.get("PeerIndex")), B=g.op("Not_PreBool", A=crouch))
    until = g.op("SelectFloat", A=g.op("Add_DoubleDouble", A=now(g), B=g.get("RoseSeconds")),
                 B=g.item(g.get("PeerRoseUntil"), g.get("PeerIndex")), bPickA=rose)
    g.run(A + "Array_Set", TargetArray=g.get("PeerRoseUntil"), Index=g.get("PeerIndex"), Item=until, bSizeToFit=False)
    g.run(A + "Array_Set", TargetArray=g.get("PeerCrouched"), Index=g.get("PeerIndex"), Item=g.get("Crouch", PEER, peer), bSizeToFit=False)
    d = g.op("Vector_Distance2D", V1=g.pure("Actor:K2_GetActorLocation", target=item), V2=g.get("BakedAt"))
    reach = g.op("Multiply_DoubleDouble", A=g.get("ShyCm"), B=g.get("ReachFactor"))
    lively = g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=g.get("SpeedCm", PEER, peer), B=g.get("ScareSpeedCm")),
                  B=g.op("Less_DoubleDouble", A=now(g), B=g.item(g.get("PeerRoseUntil"), g.get("PeerIndex"))))
    hit = g.op("BooleanOR", A=g.op("Less_DoubleDouble", A=d, B=g.get("TouchCm")), B=g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=d, B=reach), B=lively))
    g.set("PeerFright", g.op("BooleanOR", A=g.get("PeerFright"), B=hit))


def scare_check(bp, me):
    """ScareCheck (every 0.1 s on the baked day): squirrelbrain.js scared() for the local player and (#3350) the others."""
    g, _ = pp.function(bp, "ScareCheck")
    g.run(me + "Watch")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now(g), B=g.get("CheckAt")))
    g.set("CheckAt", g.op("Add_DoubleDouble", A=now(g), B=CHECK_EVERY))
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("ClimbFrom")), B=0))
    d = g.op("Vector_Distance2D", V1=g.get("PlayerAt"), V2=g.get("BakedAt"))
    reach = g.op("Multiply_DoubleDouble", A=g.get("ShyCm"), B=g.get("ReachFactor"))
    # (a lured squirrel is not frightened by the touch: squirrels.js onScare `d < touch && !lure`, squirrel_feed.py)
    touch = g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=d, B=g.get("TouchCm")), B=g.op("Not_PreBool", A=g.get("Lure")))
    lively = g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=g.get("PlayerSpeed"), B=g.get("ScareSpeedCm")),
                  B=g.op("Less_DoubleDouble", A=now(g), B=g.get("RoseUntil")))
    g.set("ByMe", g.op("BooleanOR", A=touch, B=g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=d, B=reach), B=lively)))
    g.run(me + "WatchPeers")  # #3350
    g.branch(g.op("BooleanOR", A=g.get("ByMe"), B=g.get("PeerFright")))
    ground = g.pure(me + "OnGround", result="Yes")
    g.branch(ground)
    g.run(me + "StartScare")


def run_to(bp, me):
    """RunTo(Goal, CmPerSec) -> Arrived: one step over the ground towards Goal (x, y), facing the way it runs."""
    g, p = pp.function(bp, "RunTo", [("To", V), ("CmPerSec", R)], [("Arrived", B)])
    dt = g.pure("GameplayStatics:GetWorldDeltaSeconds")
    step = g.op("Multiply_DoubleDouble", A=p["CmPerSec"], B=dt)
    here = g.get("Here")
    flat = g.op("MakeVector", X=g.pure("KismetMathLibrary:BreakVector", result="X", InVec=p["To"]),
                Y=g.pure("KismetMathLibrary:BreakVector", result="Y", InVec=p["To"]), Z=g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=here))
    g.set("Gap", g.op("Vector_Distance2D", V1=here, V2=p["To"]))
    g.set("StepCm", step)
    g.set("Reached", g.op("LessEqual_DoubleDouble", A=g.get("Gap"), B=g.get("StepCm")))
    step = g.get("StepCm")
    toward = g.op("Normal", A=g.op("Subtract_VectorVector", A=flat, B=g.get("Here")), Tolerance=0.0001)
    yaw = g.op("Subtract_DoubleDouble", A=g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=g.op("Conv_VectorToRotator", InVec=toward)),
               B=90.0)
    g.set("HereRot", g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw))
    g.set("Here", g.op("SelectVector", A=flat, B=g.op("Add_VectorVector", A=g.get("Here"), B=g.op("Multiply_VectorFloat", A=toward, B=step)),
                       bPickA=g.get("Reached")))
    g.run(me + "GroundUnder", P=g.get("Here"))
    br = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("Here"))
    g.set("Here", g.op("MakeVector", X=pp.out(br, "X"), Y=pp.out(br, "Y"),
                       Z=g.op("SelectFloat", A=g.get("GroundAt"), B=pp.out(br, "Z"), bPickA=g.get("GroundHit"))))
    g.ret(Arrived=g.get("Reached"))


def scare_step(bp, me):
    """ScareStep (each tick while Off): the five phases (see the module doc)."""
    g, _ = pp.function(bp, "ScareStep")
    phase = g.get("Phase")
    dt = g.pure("GameplayStatics:GetWorldDeltaSeconds")
    pick_from = g.item(g.get("ClimbFrom"), g.get("Pick"))
    pick_to = g.item(g.get("ClimbTo"), g.get("Pick"))

    # 1 flee to the trunk's foot
    not1 = g.branch(g.op("EqualEqual_IntInt", A=phase, B=1))
    arrived = g.pure(me + "RunTo", result="Arrived", To=g.item(g.get("Positions"), pick_from),
                     CmPerSec=g.op("Multiply_DoubleDouble", A=g.get("FleeCm"), B=g.get("Speed")))
    g.run(me + "Place")
    g.run(me + "PlayClip", Clip=RUN, Rate=g.get("Speed"))
    g.branch(arrived)
    g.set("Phase", 2)
    g.set("PhaseT", 0.0)

    # 2 up the trunk on the climb's own keys
    h = g.fork(not1, g.y + 500)
    not2 = h.branch(h.op("EqualEqual_IntInt", A=phase, B=2))
    h.set("PhaseT", h.op("Add_DoubleDouble", A=h.get("PhaseT"), B=dt))
    up_t = h.op("FMin", A=h.op("Add_DoubleDouble", A=h.item(h.get("Times"), h.item(h.get("ClimbFrom"), h.get("Pick"))), B=h.get("PhaseT")),
                B=h.item(h.get("Times"), h.item(h.get("ClimbTo"), h.get("Pick"))))
    h.run(me + "PoseAt", T=up_t)
    h.run(me + "Place")
    h.run(me + "PlayClip", Clip=CLIMB, Rate=1.0)
    span = h.op("Subtract_DoubleDouble", A=h.item(h.get("Times"), h.item(h.get("ClimbTo"), h.get("Pick"))),
                B=h.item(h.get("Times"), h.item(h.get("ClimbFrom"), h.get("Pick"))))
    h.branch(h.op("GreaterEqual_DoubleDouble", A=h.get("PhaseT"), B=span))
    h.set("Phase", 3)
    calm = h.op("Multiply_DoubleDouble", A=h.op("RandomFloatInRange", Min=h.get("CalmMin"), Max=h.get("CalmMax")), B=h.get("Calm"))
    h.set("CalmUntil", h.op("Add_DoubleDouble", A=now(h), B=calm))

    # 3 calm at the top, then until the day is on the ground again (or in the drey)
    c = h.fork(not2, h.y + 500)
    not3 = c.branch(c.op("EqualEqual_IntInt", A=phase, B=3))
    c.run(me + "PoseAt", T=c.item(c.get("Times"), c.item(c.get("ClimbTo"), c.get("Pick"))))
    c.run(me + "Place")
    c.run(me + "PlayClip", Clip=IDLE, Rate=1.0)
    c.branch(c.op("GreaterEqual_DoubleDouble", A=now(c), B=c.get("CalmUntil")))
    asleep = c.branch(c.get("BakedOut"))
    c.branch(c.pure(me + "OnGround", result="Yes"))
    c.set("Phase", 4)
    c.set("PhaseT", 0.0)
    s = c.fork(asleep, c.y + 250)  # the day has gone into the drey: in with it
    s.set("Off", False)
    s.set("ActiveClip", -1)

    # 4 down the same keys, head first
    d = c.fork(not3, c.y + 500)
    not4 = d.branch(d.op("EqualEqual_IntInt", A=phase, B=4))
    d.set("PhaseT", d.op("Add_DoubleDouble", A=d.get("PhaseT"), B=dt))
    top = d.item(d.get("Times"), d.item(d.get("ClimbTo"), d.get("Pick")))
    foot = d.item(d.get("Times"), d.item(d.get("ClimbFrom"), d.get("Pick")))
    d.run(me + "PoseAt", T=d.op("FMax", A=d.op("Subtract_DoubleDouble", A=top, B=d.get("PhaseT")), B=foot))
    turned = d.node_of("KismetMathLibrary:BreakRotator", InRot=d.get("HereRot"))
    d.set("HereRot", d.op("MakeRotator", Roll=d.op("Multiply_DoubleDouble", A=pp.out(turned, "Roll"), B=-1.0), Pitch=0.0,
                          Yaw=d.op("Add_DoubleDouble", A=pp.out(turned, "Yaw"), B=180.0)))
    d.run(me + "Place")
    d.run(me + "PlayClip", Clip=CLIMB, Rate=1.0)
    d.branch(d.op("GreaterEqual_DoubleDouble", A=d.get("PhaseT"), B=d.op("Subtract_DoubleDouble", A=top, B=foot)))
    d.set("Phase", 5)

    # 5 back over the ground to where the hour puts it, then the day again
    b = d.fork(not4, d.y + 500)
    home = b.pure(me + "RunTo", result="Arrived", To=b.get("BakedAt"), CmPerSec=b.op("Multiply_DoubleDouble", A=b.get("RunCm"), B=b.get("Speed")))
    b.run(me + "Place")
    b.run(me + "PlayClip", Clip=RUN, Rate=b.get("Speed"))
    b.branch(home)
    b.set("Off", False)
    b.set("ActiveClip", -1)


def install(bp, me):
    ground_under(bp)
    squirrel_motion.play_clip(bp)  # #2954: the clip's time and rate for the look's AnimBlueprint
    pose_at(bp, me)
    place(bp)
    on_ground(bp, me)
    watch(bp)
    watch_peers(bp)
    start_scare(bp, me)
    scare_check(bp, me)
    run_to(bp, me)
    scare_step(bp, me)
