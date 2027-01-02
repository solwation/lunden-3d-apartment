"""#2348: the web's turn steps, leans and jump pose in ABP_LundenAvatar's event graph, for every figure (mirror, peers, own body).

Turn steps (src/avatarmotion.js groundMotion at rest): a standing figure's feet stay planted while the body turns or
shifts; then one foot at a time lifts, turns and lands under the hips. Leans (src/avatarlean.js stepLean and stepAccel):
the head leads into a turn, the torso follows, the body leans into a fast curve, forwards into a start and back against a
stop, with the arms thrown forward, and is steadied against the walking clip's hip bounce and side sway. The jump
(src/avatarjump.js): legs tucked on the way up and stretched on the way down, arms out, flailing after a long fall and a
springy landing. Everything comes from the figure's own frame-to-frame motion and the ground under it (nothing on the
wire); numbers from avatar-contract.json `steps`. Component space: +X = the figure's left, +Y = forward; web yaw (+ to
the left) = minus Unreal's. A positive Unreal roll tips the top forwards.

A jump starts on a fast vertical speed, or `airHeight` over the ground while moving at `VY_OVER` (the web knows its
riders; here a figure standing still on a scooter's deck must not count). Before it, the figure sinks while TakeOff is
set (peer_air.py holds it on the ground for the web's look-ahead `lead`). A jetpack wearer has no jump pose; in the air
with the pack (thrusting, or falling after it) it takes the web's flying pose instead (src/avatar.js airFeet). JumpOn
tells the look (no idle gesture in the air).

#3233: another player's air mode (BP_LundenAvatar.AirMode, the room's `am`: 1 flying, 2 swinging on a strand, 3 climbing a
wall; peer_air.py ShowAir) blends in the web's three air poses on their own (AVATAR_AIR.ease): the flyer's (as the jetpack's),
the swinger's (the same hanging legs with AVATAR_AIR.swing) and the climber's (src/avatar.js airFeet: the feet apart, ahead
against the wall and one at a time lifted on the climbing phase, the hips lower, a forward lean). With one there is no jump
pose and no walking clip. #3097: the hanging legs also trail sideways (`side`), and the climber's knees point outward:
KneePoleL/R, the leg IK's joint targets, go from the rig's own (`tools.knees`) to AVATAR_AIR.climb.knees. (The eyes kept
ahead on a wall: avatar_life.py StepGaze.)

Called by build_avatar_rig.py after the stair and foot sets, which rewrite PelvisOffset, SpineLean and MeshFootL/R every
frame; these sets add to them."""
import math

import unreal as u

DEG = 180.0 / math.pi
VY_OVER = 1.5  # m/s *guess*: above the web's airHeight this also marks a jump or a fall (stairs stay slower)
# upper-arm turns (deg) for the web's hand targets: out to the sides in a jump, forwards when braking, the flail's swings
ARM_OUT, ARM_BRACE, FLAIL_UP, FLAIL_SWING = 75.0, 25.0, 30.0, 25.0  # *guess* by the web's hand offsets on a 57 cm arm
# a web knee pole is a direction from the hip; the leg IK wants a place: HIP_AT (*guess*, the Mannequin's thigh bone) + pole x POLE_CM
HIP_AT, POLE_CM = (10.0, 0.0, 90.0), 80.0


def variables(real, vec, rot, boolean, integer):
    made = {"TurnHas": boolean, "TurnRest": boolean, "TurnValid": boolean, "TurnReplant": boolean, "TurnYaw": real,
            "TurnLastYaw": real, "TurnLast": vec, "TurnStep": integer, "TurnNext": integer, "TurnChosen": integer,
            "TurnAge": real, "TurnDur": real, "TurnU": real, "TurnE": real, "TurnFrom": vec, "TurnFromYaw": real,
            "LeanSpeed": real, "LeanFwd": real, "LeanOn": boolean, "LeanRate": real, "LeanHead": real, "LeanTorso": real,
            "LeanRoll": real, "AccV": real, "AccF": real, "AccPrev": real, "AccA": real, "AccX": real, "AccXV": real,
            "PelvisRot": rot, "HeadLean": rot, "ArmRotL": rot, "ArmRotR": rot, "GaitOn": boolean,
            "JumpVy": real, "JumpHeight": real, "JumpWas": boolean, "JumpUp": boolean, "JumpH": real, "JumpPeak": real,
            "JumpLandT": real, "JumpDepth": real, "JumpAir": real, "JumpTuck": real, "JumpExtend": real, "JumpArms": real,
            "JumpFlail": real, "JumpDip": real, "JumpLean": real, "JumpClock": real, "StabMean": real, "StabSwayMean": real,
            "StabHas": boolean, "StabPitch": real, "StabCounter": real, "StabLast": vec, "FootRotL": rot, "FootRotR": rot, "TurnSteps": integer,
            "JumpAntic": real, "FlyUp": boolean, "FlyAmt": real,
            "SwingAmt": real, "ClimbAmt": real, "ClimbPhase": real, "AirSide": real, "KneePoleL": vec, "KneePoleR": vec}
    for side in "LR":
        made.update({"TurnComp" + side: vec, "TurnNeutral" + side: vec, "TurnPlant" + side: vec, "TurnPlantYaw" + side: real,
                     "TurnMesh" + side: vec, "TurnFootYaw" + side: real})
    return made


def sets(tools, g, typed, dt, owner, K, scale, x, class_path):
    """`tools`: build_avatar_rig's module (inp/out/link/value); returns the setters in exec order."""
    M = "KismetMathLibrary:"
    col = [x]
    made = []

    def f(name, **pins_):
        node = g.call(name if ":" in name else M + name, col[0], 1600)
        col[0] += 120
        for pin, src in sorted(pins_.items(), key=lambda kv: isinstance(kv[1], (int, float, str))):
            if isinstance(src, (int, float, str)):
                tools.value(node, pin, src)
            else:
                tools.link(src, tools.inp(node, pin))
        return node

    def r(name, **pins_):
        return tools.out(f(name, **pins_), "ReturnValue")

    def var(name):
        return tools.out(g.get(name, x=col[0], y=1800), name)

    def theirs(name):
        node = g.get(name, class_path, x=col[0], y=1900)
        tools.link(typed, tools.inp(node, "self"))
        return tools.out(node, name)

    def put(name, src):
        s = g.set(name, x=col[0], y=1400)
        col[0] += 200
        if isinstance(src, str):
            tools.value(s, name, src)
        else:
            tools.link(src, tools.inp(s, name))
        made.append(s)

    add = lambda a, b: r("Add_DoubleDouble", A=a, B=b)
    sub = lambda a, b: r("Subtract_DoubleDouble", A=a, B=b)
    mul = lambda a, b: r("Multiply_DoubleDouble", A=a, B=b)
    div = lambda a, b: r("Divide_DoubleDouble", A=a, B=b)
    gt = lambda a, b: r("Greater_DoubleDouble", A=a, B=b)
    lt = lambda a, b: r("Less_DoubleDouble", A=a, B=b)
    clamp = lambda v, lo, hi: r("FClamp", Value=v, Min=lo, Max=hi)
    pick = lambda c, a, b: r("SelectFloat", A=a, B=b, bPickA=c)
    vpick = lambda c, a, b: r("SelectVector", A=a, B=b, bPickA=c)
    ipick = lambda c, a, b: r("SelectInt", A=a, B=b, bPickA=c)
    both = lambda a, b: r("BooleanAND", A=a, B=b)
    either = lambda a, b: r("BooleanOR", A=a, B=b)
    no = lambda a: r("Not_PreBool", A=a)
    ieq = lambda a, b: r("EqualEqual_IntInt", A=a, B=b)
    flat = lambda a, b: r("VSizeXY", A=r("Subtract_VectorVector", A=a, B=b))
    axis = lambda a: r("NormalizeAxis", Angle=a)
    vec = lambda X, Y, Z: r("MakeVector", X=X, Y=Y, Z=Z)

    def follow(name, goal, tau):
        now = var(name)
        k = sub(1.0, r("Exp", A=div(mul(dt, -1.0), tau)))
        return add(now, mul(sub(goal, now), k))

    T, L, A = K["turn"], K["lean"], K["accel"]
    loc = tools.out(f("Actor:K2_GetActorLocation", self=owner), "ReturnValue")
    yaw = tools.out(f("BreakRotator", InRot=tools.out(f("Actor:K2_GetActorRotation", self=owner), "ReturnValue")), "Yaw")
    fwd = tools.out(f("Actor:GetActorForwardVector", self=owner), "ReturnValue")
    comp = tools.out(f("AnimInstance:GetOwningComponent"), "ReturnValue")
    c2w = tools.out(f("SceneComponent:K2_GetComponentToWorld", self=comp), "ReturnValue")

    # the frame: a teleport, a jump in the heading or a long gap restarts the feet and the filters
    delta = axis(sub(yaw, var("TurnLastYaw")))
    put("TurnValid", both(both(var("TurnHas"), gt(dt, 0.0)),
                          both(lt(flat(loc, var("TurnLast")), T["resetDistance"] * 100),
                               both(lt(r("Abs", A=delta), T["resetTurn"] * DEG), lt(dt, T["resetTime"])))))
    put("TurnYaw", yaw)
    # the jump (stepJump): the vertical speed and the height over the ground under the figure
    J = K["jump"]
    dz = r("Subtract_DoubleDouble", A=tools.out(f("BreakVector", InVec=loc), "Z"), B=tools.out(f("BreakVector", InVec=var("TurnLast")), "Z"))
    seen = both(var("TurnValid"), lt(r("Abs", A=dz), 150.0))
    put("JumpVy", pick(seen, div(dz, mul(r("FMax", A=dt, B=0.0001), 100.0)), 0.0))
    at = f("BreakVector", InVec=loc)
    trace = g.call("KismetSystemLibrary:SphereTraceSingle", col[0], 1600)
    col[0] += 200
    tools.link(vec(tools.out(at, "X"), tools.out(at, "Y"), add(tools.out(at, "Z"), 30.0)), tools.inp(trace, "Start"))
    tools.link(vec(tools.out(at, "X"), tools.out(at, "Y"), sub(tools.out(at, "Z"), 800.0)), tools.inp(trace, "End"))
    tools.value(trace, "Radius", 12.0)  # (a footprint: on stairs the higher step under it counts)
    tools.value(trace, "TraceChannel", "TraceTypeQuery1")
    tools.value(trace, "bIgnoreSelf", "true")
    made.append(trace)
    impact = tools.out(f("BreakVector", InVec=tools.out(f("GameplayStatics:BreakHitResult", Hit=tools.out(trace, "OutHit")), "ImpactPoint")), "Z")
    put("JumpHeight", pick(tools.out(trace, "ReturnValue"), div(sub(tools.out(f("BreakVector", InVec=loc), "Z"), impact), 100.0), 0.0))
    packed = lambda: r("Greater_IntInt", A=theirs("Jetpack"), B=0)
    aloft = lambda: r("Greater_IntInt", A=theirs("AirMode"), B=0)  # #3233: the web's ji.off `!!am`
    off = either(either(either(var("Sitting"), var("LieOn")), gt(var("SwimAmt"), 0.01)), either(packed(), aloft()))
    put("JumpWas", var("JumpUp"))
    over = gt(var("JumpHeight"), J["airHeight"])
    starts = either(gt(var("JumpVy"), J["takeoffVy"]), both(over, gt(r("Abs", A=var("JumpVy")), VY_OVER)))
    put("JumpUp", both(both(seen, no(off)), either(starts, both(var("JumpWas"), over))))
    # flying with the pack: from the thrust until the feet are down again (src/jetpack.js `flying`: thrust or fall)
    seated = either(either(var("Sitting"), var("LieOn")), gt(var("SwimAmt"), 0.01))
    put("FlyUp", either(both(both(packed(), no(seated)), both(over, either(ieq(theirs("Jetpack"), 2), var("FlyUp")))),
                        ieq(theirs("AirMode"), 1)))  # (#3233: or the room's am 1, which a jetpack flyer sends too)
    FLY, SWING, CLIMB = K["fly"], K["swing"], K["climb"]
    put("FlyAmt", follow("FlyAmt", pick(var("FlyUp"), 1.0, 0.0), 1.0 / FLY["ease"]))
    put("SwingAmt", follow("SwingAmt", pick(ieq(theirs("AirMode"), 2), 1.0, 0.0), 1.0 / SWING["ease"]))
    put("ClimbAmt", follow("ClimbAmt", pick(ieq(theirs("AirMode"), 3), 1.0, 0.0), 1.0 / CLIMB["ease"]))
    landing = lambda: both(both(var("JumpWas"), no(var("JumpUp"))), both(no(off), gt(var("JumpPeak"), J["land"]["min"])))
    put("JumpH", pick(var("JumpUp"), r("FMax", A=var("JumpHeight"), B=0.0), 0.0))
    fallen = clamp(div(var("JumpPeak"), J["land"]["full"]), 0.0, 1.0)
    put("JumpDepth", pick(landing(), add(J["land"]["min"], mul(fallen, J["land"]["max"] - J["land"]["min"])), var("JumpDepth")))
    put("JumpLandT", pick(var("JumpUp"), -1.0, pick(landing(), 0.0, var("JumpLandT"))))
    put("JumpPeak", pick(var("JumpUp"), r("FMax", A=var("JumpPeak"), B=var("JumpH")), 0.0))
    landed = lambda: r("GreaterEqual_DoubleDouble", A=var("JumpLandT"), B=0.0)
    put("JumpLandT", pick(landed(), pick(gt(add(var("JumpLandT"), dt), 1.2), -1.0, add(var("JumpLandT"), dt)), -1.0))
    put("JumpAir", follow("JumpAir", pick(var("JumpUp"), 1.0, 0.0), 1.0 / J["ease"]))
    rising = gt(var("JumpVy"), 0.0)
    fall = pick(rising, 0.0, clamp(div(mul(var("JumpVy"), -1.0), J["extendVy"]), 0.0, 1.0))
    put("JumpTuck", mul(var("JumpAir"), pick(rising, 1.0, sub(1.0, clamp(div(fall, 0.6), 0.0, 1.0)))))
    put("JumpExtend", mul(var("JumpAir"), fall))
    put("JumpArms", mul(var("JumpAir"), J["arms"]["amount"]))
    F = J["flail"]
    long_fall = clamp(div(sub(var("JumpPeak"), F["fall"]), F["full"] - F["fall"]), 0.0, 1.0)
    fast = clamp(sub(div(mul(var("JumpVy"), -1.0), F["minVy"]), 0.5), 0.0, 1.0)
    put("JumpFlail", pick(both(var("JumpUp"), no(rising)), mul(mul(var("JumpAir"), long_fall), fast), 0.0))
    put("JumpClock", add(var("JumpClock"), dt))
    D = J["land"]
    spring = mul(mul(var("JumpDepth"), sub(1.0, r("Exp", A=mul(var("JumpLandT"), -D["attack"])))), r("Exp", A=mul(var("JumpLandT"), -D["damp"])))
    # the sink before a take-off (stepJump `antic`), then the landing's spring
    crouching = both(both(theirs("TakeOff"), no(var("JumpUp"))), no(off))
    put("JumpAntic", follow("JumpAntic", pick(crouching, 1.0, 0.0), 1.0 / J["crouchEase"]))
    put("JumpDip", add(pick(landed(), spring, 0.0), mul(var("JumpAntic"), J["crouch"]["dip"])))
    put("JumpLean", add(mul(pick(landed(), spring, 0.0), D["lean"] / D["max"]), mul(var("JumpAntic"), J["crouch"]["lean"])))
    jumping = either(either(gt(var("JumpAir"), 0.3), gt(var("FlyAmt"), 0.3)), either(gt(var("SwingAmt"), 0.3), gt(var("ClimbAmt"), 0.3)))
    s = g.set("JumpOn", class_path, x=col[0], y=1300)
    col[0] += 200
    tools.link(typed, tools.inp(s, "self"))
    tools.link(jumping, tools.inp(s, "JumpOn"))
    made.append(s)
    put("GaitOn", both(var("Moving"), no(jumping)))

    # (DanceSway also carries the standing idle's weight shift, over planted feet: only the dance's own steps count)
    dancing = gt(add(r("VSize", A=theirs("DanceFootL")), r("VSize", A=theirs("DanceFootR"))), 0.01)
    lying = either(var("Sitting"), var("LieOn"))
    ground = both(both(no(either(var("Airborne"), lying)), no(jumping)), both(lt(var("SwimAmt"), 0.01), no(dancing)))
    crouch = theirs("Crouch")
    put("TurnRest", both(ground, both(no(var("Moving")), lt(crouch, T["crouch"]))))

    # lean: the head, the torso and the body against the turn rate; the speeds m/s
    put("LeanOn", ground)
    put("LeanSpeed", pick(var("LeanOn"), mul(div(var("Speed"), 100.0), sub(1.0, crouch)), 0.0))
    velocity = div(r("Dot_VectorVector", A=r("Subtract_VectorVector", A=loc, B=var("TurnLast")), B=fwd), mul(r("FMax", A=dt, B=0.0001), 100.0))
    put("LeanFwd", pick(var("TurnValid"), mul(velocity, sub(1.0, crouch)), 0.0))
    # #3233: the sideways speed (m/s, + to the figure's right) and the climbing phase (airFeet: the climb's speed on the wall
    # over AVATAR_AIR.climb.stride per step cycle; still on the wall the feet stay)
    right = tools.out(f("Actor:GetActorRightVector", self=owner), "ReturnValue")
    side = div(r("Dot_VectorVector", A=r("Subtract_VectorVector", A=loc, B=var("TurnLast")), B=right), mul(r("FMax", A=dt, B=0.0001), 100.0))
    put("AirSide", pick(var("TurnValid"), side, 0.0))
    climbing = ieq(theirs("AirMode"), 3)
    climb_rate = mul(r("Sqrt", A=add(mul(var("AirSide"), var("AirSide")), mul(var("JumpVy"), var("JumpVy")))), 2 * math.pi / CLIMB["stride"])
    put("ClimbPhase", pick(climbing, add(var("ClimbPhase"), mul(dt, climb_rate)), var("ClimbPhase")))
    raw = pick(var("TurnValid"), clamp(div(mul(delta, -1.0 / DEG), r("FMax", A=dt, B=0.0001)), -L["maxRate"], L["maxRate"]), 0.0)
    put("LeanRate", follow("LeanRate", raw, L["rateTau"]))
    t = clamp(div(sub(var("LeanSpeed"), L["speed"][0]), L["speed"][1] - L["speed"][0]), 0.0, 1.0)
    rate = mul(var("LeanRate"), mul(mul(t, t), sub(3.0, mul(t, 2.0))))
    for name, part in (("LeanHead", "head"), ("LeanTorso", "torso")):
        P = L[part]
        put(name, follow(name, clamp(mul(rate, P["share"]), -P["max"], P["max"]), P["tau"]))
    physical = r("Atan", A=div(mul(var("LeanSpeed"), rate), 9.81))
    put("LeanRoll", follow("LeanRoll", clamp(mul(physical, L["lean"]["share"]), -L["lean"]["max"], L["lean"]["max"]), L["lean"]["tau"]))

    # acceleration (stepAccel): a slew-limited, low-passed speed, differentiated, then a damped spring towards the pitch
    tracked = both(var("TurnValid"), var("LeanOn"))
    put("AccPrev", pick(tracked, var("AccF"), var("LeanFwd")))
    step = mul(dt, A["slew"])
    put("AccV", pick(tracked, add(var("AccV"), clamp(sub(var("LeanFwd"), var("AccV")), mul(step, -1.0), step)), var("LeanFwd")))
    put("AccF", pick(tracked, follow("AccF", var("AccV"), A["speedTau"]), var("LeanFwd")))
    put("AccPrev", pick(tracked, var("AccPrev"), var("AccF")))
    change = clamp(div(sub(var("AccF"), var("AccPrev")), r("FMax", A=dt, B=0.0001)), -A["maxAccel"], A["maxAccel"])
    put("AccA", pick(tracked, follow("AccA", change, A["accelTau"]), 0.0))
    over = r("FMax", A=sub(r("Abs", A=var("AccA")), A["dead"]), B=0.0)
    signed = pick(gt(var("AccA"), 0.0), over, mul(over, -1.0))
    target = pick(var("LeanOn"), clamp(mul(r("Atan", A=div(signed, 9.81)), A["share"]), -A["back"], A["forward"]), 0.0)
    h = r("FMin", A=dt, B=0.05)
    w = A["omega"]
    put("AccXV", add(var("AccXV"), mul(sub(mul(sub(target, var("AccX")), w * w), mul(var("AccXV"), 2 * A["zeta"] * w)), h)))
    put("AccX", clamp(add(var("AccX"), mul(var("AccXV"), h)), -A["back"] * A["overshoot"], A["forward"] * A["overshoot"]))

    # turn steps: where each foot would stand now (the clip's ik_foot bone without last frame's offset), and where it is
    for side in "LR":
        bone = f("SceneComponent:GetSocketTransform", self=comp, InSocketName="ik_foot_" + side.lower(), TransformSpace="RTS_Component")
        at = tools.out(f("BreakTransform", InTransform=tools.out(bone, "ReturnValue")), "Location")
        put("TurnComp" + side, r("Subtract_VectorVector", A=at, B=var("TurnMesh" + side)))
        put("TurnNeutral" + side, r("TransformLocation", T=c2w, Location=var("TurnComp" + side)))
    put("TurnReplant", either(no(var("TurnRest")), no(var("TurnValid"))))
    for side in "LR":
        put("TurnPlant" + side, vpick(var("TurnReplant"), var("TurnNeutral" + side), var("TurnPlant" + side)))
        put("TurnPlantYaw" + side, pick(var("TurnReplant"), var("TurnYaw"), var("TurnPlantYaw" + side)))
    put("TurnStep", ipick(var("TurnReplant"), -1, var("TurnStep")))

    def needs(side):
        return either(gt(flat(var("TurnPlant" + side), var("TurnNeutral" + side)), T["settleDistance"] * 100),
                      gt(r("Abs", A=axis(sub(var("TurnYaw"), var("TurnPlantYaw" + side)))), T["turnStep"] * DEG))

    left, right = needs("L"), needs("R")
    first = ieq(var("TurnNext"), 0)
    chosen = ipick(first, ipick(left, 0, ipick(right, 1, -1)), ipick(right, 1, ipick(left, 0, -1)))
    put("TurnChosen", ipick(both(var("TurnRest"), ieq(var("TurnStep"), -1)), chosen, -1))
    started = lambda: no(ieq(var("TurnChosen"), -1))
    put("TurnStep", ipick(started(), var("TurnChosen"), var("TurnStep")))
    put("TurnSteps", ipick(started(), r("Add_IntInt", A=var("TurnSteps"), B=1), var("TurnSteps")))
    put("TurnAge", pick(started(), 0.0, var("TurnAge")))
    chose_left = lambda: ieq(var("TurnChosen"), 0)
    put("TurnFrom", vpick(started(), vpick(chose_left(), var("TurnPlantL"), var("TurnPlantR")), var("TurnFrom")))
    put("TurnFromYaw", pick(started(), pick(chose_left(), var("TurnPlantYawL"), var("TurnPlantYawR")), var("TurnFromYaw")))
    travel = div(flat(var("TurnFrom"), vpick(chose_left(), var("TurnNeutralL"), var("TurnNeutralR"))), 100.0)
    put("TurnDur", pick(started(), add(T["stepTime"], r("FMin", A=mul(travel, T["stepTravel"]), B=T["stepExtra"])), var("TurnDur")))
    put("TurnAge", pick(ieq(var("TurnStep"), -1), var("TurnAge"), add(var("TurnAge"), dt)))
    put("TurnU", clamp(div(var("TurnAge"), r("FMax", A=var("TurnDur"), B=0.01)), 0.0, 1.0))
    q = var("TurnU")
    put("TurnE", mul(mul(mul(q, q), q), add(10.0, mul(q, add(-15.0, mul(q, 6.0))))))
    decay = pick(either(var("Sitting"), var("LieOn")), 0.0, r("Exp", A=mul(dt, -T["settleEase"])))
    for index, side in enumerate("LR"):
        mine = lambda i=index: ieq(var("TurnStep"), i)
        moved = r("VLerp", A=var("TurnFrom"), B=var("TurnNeutral" + side), Alpha=var("TurnE"))
        put("TurnPlant" + side, vpick(mine(), moved, var("TurnPlant" + side)))
        turned = add(var("TurnFromYaw"), mul(axis(sub(var("TurnYaw"), var("TurnFromYaw"))), var("TurnE")))
        put("TurnPlantYaw" + side, pick(mine(), turned, var("TurnPlantYaw" + side)))
        sine = r("Sin", A=mul(var("TurnU"), math.pi))
        lift = pick(mine(), mul(mul(sine, sine), T["stepLift"] * 100), 0.0)
        plant = f("BreakVector", InVec=var("TurnPlant" + side))
        stands = f("BreakVector", InVec=var("TurnNeutral" + side))
        world = vec(tools.out(plant, "X"), tools.out(plant, "Y"), add(tools.out(stands, "Z"), lift))
        offset = r("Subtract_VectorVector", A=r("InverseTransformLocation", T=c2w, Location=world), B=var("TurnComp" + side))
        eased = r("Multiply_VectorFloat", A=var("TurnMesh" + side), B=decay)
        put("TurnMesh" + side, vpick(var("TurnRest"), offset, eased))
        put("TurnFootYaw" + side, pick(var("TurnRest"), axis(sub(var("TurnPlantYaw" + side), var("TurnYaw"))), mul(var("TurnFootYaw" + side), decay)))
        put("FootRot" + side, r("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=var("TurnFootYaw" + side)))
        put("MeshFoot" + side, r("Add_VectorVector", A=var("MeshFoot" + side), B=var("TurnMesh" + side)))
        # the jump: tucked up and back (the right foot less), stretched forwards with one foot ahead on the way down
        T_, X_ = J["tuck"], J["extend"]
        k, ahead = (1.0, 1.0) if side == "L" else (0.85, -1.0)
        forward = add(mul(var("JumpTuck"), -T_["back"] * k * 100 / scale), mul(var("JumpExtend"), (X_["forward"] + ahead * X_["stagger"]) * 100 / scale))
        put("MeshFoot" + side, r("Add_VectorVector", A=var("MeshFoot" + side), B=vec(0.0, forward, mul(var("JumpTuck"), T_["lift"] * k * 100 / scale))))
        # the flyer and (#3233) the swinger: the legs hang from the hips, trailing with the forward speed, lifting with a fall
        # and (#3097) trailing sideways: src/avatar.js airFeet's `back` and `across` (+X is the figure's left, AirSide + right)
        index = 0 if side == "L" else 1
        for P, amount in ((FLY, "FlyAmt"), (SWING, "SwingAmt")):
            sway = mul(r("Sin", A=add(mul(var("JumpClock"), 2 * math.pi * P["swayHz"]), 0.7 * index)), P["sway"])
            behind = add(clamp(sub(add(P["back"], mul(var("LeanFwd"), P["perSpeed"])), mul(var("JumpVy"), P["vertical"])), -0.2, P["max"]), sway)
            across = clamp(mul(var("AirSide"), P["side"]), -0.5, 0.5)
            leg = mul(r("Cos", A=across), P["leg"] * P["share"][index])
            amt = mul(var(amount), 100 / scale)
            put("MeshFoot" + side, r("Add_VectorVector", A=var("MeshFoot" + side), B=vec(
                mul(mul(r("Sin", A=across), P["leg"] * P["share"][index]), amt),
                mul(mul(mul(r("Sin", A=behind), leg), -1.0), amt),
                mul(sub(P["leg"], mul(r("Cos", A=behind), leg)), amt))))
        # #3233: the climber (airFeet): the feet out to feetX, feetZ ahead against the wall, footY up and one at a time
        # lifted `lift` on the climbing phase (left on its rising half). *guess*: the ground pose's ankles at 0, so footY is
        # the offset from them.
        sx = 1.0 if side == "L" else -1.0
        lift = mul(r("FMax", A=mul(r("Sin", A=var("ClimbPhase")), sx), B=0.0), CLIMB["lift"])
        outward = sx * (CLIMB["feetX"] - CLIMB["feetX_hang"]) * 100 / scale
        climb = vec(mul(var("ClimbAmt"), outward), mul(var("ClimbAmt"), CLIMB["feetZ"] * 100 / scale),
                    mul(mul(add(lift, CLIMB["footY"]), var("ClimbAmt")), 100 / scale))
        put("MeshFoot" + side, r("Add_VectorVector", A=var("MeshFoot" + side), B=climb))
        rest, K_ = tools.knees[index], CLIMB["knees"]
        wall = (sx * (HIP_AT[0] + K_[0] * POLE_CM), HIP_AT[1] + K_[2] * POLE_CM, HIP_AT[2] + K_[1] * POLE_CM)
        put("KneePole" + side, vec(*(add(a, mul(var("ClimbAmt"), b - a)) for a, b in zip(rest, wall))))
    done = lambda: both(no(ieq(var("TurnStep"), -1)), r("GreaterEqual_DoubleDouble", A=var("TurnU"), B=1.0))
    put("TurnNext", ipick(done(), r("Subtract_IntInt", A=1, B=var("TurnStep")), var("TurnNext")))
    put("TurnStep", ipick(done(), -1, var("TurnStep")))
    put("TurnLastYaw", var("TurnYaw"))
    put("TurnLast", loc)
    put("TurnHas", "true")

    # steadying against the clip's own hip bounce and side sway (L.stab), read from last frame's pose without our offsets
    S = L["stab"]
    hip = f("SceneComponent:GetSocketTransform", self=comp, InSocketName="pelvis", TransformSpace="RTS_Component")
    body = f("BreakVector", InVec=r("Subtract_VectorVector", A=tools.out(f("BreakTransform", InTransform=tools.out(hip, "ReturnValue")), "Location"), B=var("StabLast")))
    put("StabPitch", mul(tools.out(body, "Z"), -scale / 100.0))  # (first the bounce, + lower, m)
    put("StabCounter", mul(tools.out(body, "X"), scale / 100.0))  # (first the sway, + left, m)
    put("StabMean", pick(var("StabHas"), follow("StabMean", var("StabPitch"), S["meanTau"]), var("StabPitch")))
    put("StabSwayMean", pick(var("StabHas"), follow("StabSwayMean", var("StabCounter"), S["meanTau"]), var("StabCounter")))
    put("StabHas", "true")
    u_ = clamp(div(sub(var("LeanSpeed"), L["speed"][0]), L["speed"][1] - L["speed"][0]), 0.0, 1.0)
    walking = mul(mul(u_, u_), sub(3.0, mul(u_, 2.0)))
    pitch = r("Atan", A=div(sub(var("StabPitch"), var("StabMean")), S["distance"]))
    put("StabPitch", mul(clamp(pitch, -S["max"], S["max"]), walking))
    sway = r("Atan", A=div(sub(var("StabCounter"), var("StabSwayMean")), S["torso"]))
    put("StabCounter", mul(mul(sway, S["sway"]), walking))

    # the leans onto the pelvis, spine and head (a positive Unreal pitch tips the top to the figure's right)
    brace = clamp(div(mul(var("AccX"), -1.0), A["back"]), 0.0, 1.0)
    H = L["lean"]
    hip_x = mul(r("Sin", A=var("LeanRoll")), H["hipShare"] * H["hipHeight"] * 100 / scale)
    shift = vec(hip_x, mul(brace, -A["knee"]["back"] * 100 / scale),
                sub(sub(mul(brace, -A["knee"]["drop"] * 100 / scale), mul(var("JumpDip"), 100 / scale)),
                    mul(var("ClimbAmt"), K["climb"]["hipDrop"] * 100 / scale)))  # (#3233: the climber's hips lower)
    put("PelvisOffset", r("Add_VectorVector", A=var("PelvisOffset"), B=shift))
    put("StabLast", var("PelvisOffset"))
    put("PelvisRot", r("MakeRotator", Roll=0.0, Pitch=mul(var("LeanRoll"), -H["hipRoll"] * DEG), Yaw=0.0))
    spine = f("BreakRotator", InRot=var("SpineLean"))
    counter = mul(var("StabCounter"), DEG)
    # (a positive roll tips the top forwards. The crouch and the landing lean forwards, as config.js AVATAR_JUMP says;
    # the web adds them to poseOlof's `lean`, which tips back. The flyer's negative lean tips forwards, as on the web.)
    upright = add(mul(var("JumpLean"), DEG), mul(var("FlyAmt"), -K["fly"]["lean"] * DEG))
    upright = add(upright, add(mul(var("SwingAmt"), -K["swing"]["lean"] * DEG), mul(var("ClimbAmt"), -K["climb"]["lean"] * DEG)))  # #3233
    # (#2348: HitTorso / HitHead, set by another player's figure (peer_knock.py), add its flinch and its collapse on top)
    hit_torso = f("BreakRotator", InRot=theirs("HitTorso"))
    hit_head = f("BreakRotator", InRot=theirs("HitHead"))
    put("SpineLean", r("MakeRotator", Roll=add(add(add(tools.out(spine, "Roll"), mul(var("AccX"), DEG)), upright), tools.out(hit_torso, "Roll")),
                       Pitch=add(add(mul(var("LeanRoll"), -DEG), counter), tools.out(hit_torso, "Pitch")),
                       Yaw=add(mul(var("LeanTorso"), -DEG), tools.out(hit_torso, "Yaw"))))
    put("HeadLean", r("MakeRotator", Roll=add(mul(add(mul(var("AccX"), A["head"]), var("StabPitch")), -DEG), tools.out(hit_head, "Roll")),
                      Pitch=add(sub(mul(var("LeanRoll"), H["headRight"] * DEG), counter), tools.out(hit_head, "Pitch")),
                      Yaw=add(mul(sub(var("LeanHead"), var("LeanTorso")), -DEG), tools.out(hit_head, "Yaw"))))
    # the arms: out in the air (flailing after a long fall), forwards while braking (a held thing's arm IK comes after)
    phase = mul(var("JumpClock"), J["flail"]["hz"] * 2 * math.pi)
    for side, sign, late in (("L", 1.0, 0.0), ("R", -1.0, math.pi * 0.8)):
        wave = mul(var("JumpFlail"), FLAIL_UP)
        up = add(mul(var("JumpArms"), ARM_OUT), mul(wave, add(0.5, mul(r("Sin", A=add(phase, late)), 0.5))))
        swing = add(mul(brace, -ARM_BRACE), mul(mul(var("JumpFlail"), FLAIL_SWING), r("Cos", A=add(phase, late))))
        put("ArmRot" + side, r("MakeRotator", Roll=swing, Pitch=mul(up, sign), Yaw=0.0))
    return made
