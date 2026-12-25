"""#2348: the web's turn steps and leans in ABP_LundenAvatar's event graph, for every figure (mirror, peers, own body).

Turn steps (src/avatarmotion.js groundMotion at rest): a standing figure's feet stay planted while the body turns or
shifts; then one foot at a time lifts, turns and lands under the hips. Leans (src/avatarlean.js stepLean and stepAccel):
the head leads into a turn, the torso follows, the body leans into a fast curve, forwards into a start and back against a
stop. Everything comes from the figure's own frame-to-frame motion; numbers from avatar-contract.json `turn`/`lean`.
Component space: +X = the figure's left, +Y = forward; web yaw (+ to the left) = minus Unreal's. The gait's bounce/sway
steadying and the braking arms are not ported (the template clips keep their own).

Called by build_avatar_rig.py after the stair and foot sets, which rewrite PelvisOffset, SpineLean and MeshFootL/R every
frame; these sets add to them."""
import math

import unreal as u

DEG = 180.0 / math.pi


def variables(real, vec, rot, boolean, integer):
    made = {"TurnHas": boolean, "TurnRest": boolean, "TurnValid": boolean, "TurnReplant": boolean, "TurnYaw": real,
            "TurnLastYaw": real, "TurnLast": vec, "TurnStep": integer, "TurnNext": integer, "TurnChosen": integer,
            "TurnAge": real, "TurnDur": real, "TurnU": real, "TurnE": real, "TurnFrom": vec, "TurnFromYaw": real,
            "LeanSpeed": real, "LeanFwd": real, "LeanOn": boolean, "LeanRate": real, "LeanHead": real, "LeanTorso": real,
            "LeanRoll": real, "AccV": real, "AccF": real, "AccPrev": real, "AccA": real, "AccX": real, "AccXV": real,
            "PelvisRot": rot, "HeadLean": rot, "FootRotL": rot, "FootRotR": rot, "TurnSteps": integer}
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
    # (DanceSway also carries the standing idle's weight shift, over planted feet: only the dance's own steps count)
    dancing = gt(add(r("VSize", A=theirs("DanceFootL")), r("VSize", A=theirs("DanceFootR"))), 0.01)
    lying = either(var("Sitting"), var("LieOn"))
    ground = both(no(either(var("Airborne"), lying)), both(lt(var("SwimAmt"), 0.01), no(dancing)))
    crouch = theirs("Crouch")
    put("TurnRest", both(ground, both(no(var("Moving")), lt(crouch, T["crouch"]))))

    # lean: the head, the torso and the body against the turn rate; the speeds m/s
    put("LeanOn", ground)
    put("LeanSpeed", pick(var("LeanOn"), mul(div(var("Speed"), 100.0), sub(1.0, crouch)), 0.0))
    velocity = div(r("Dot_VectorVector", A=r("Subtract_VectorVector", A=loc, B=var("TurnLast")), B=fwd), mul(r("FMax", A=dt, B=0.0001), 100.0))
    put("LeanFwd", pick(var("TurnValid"), mul(velocity, sub(1.0, crouch)), 0.0))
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
    done = lambda: both(no(ieq(var("TurnStep"), -1)), r("GreaterEqual_DoubleDouble", A=var("TurnU"), B=1.0))
    put("TurnNext", ipick(done(), r("Subtract_IntInt", A=1, B=var("TurnStep")), var("TurnNext")))
    put("TurnStep", ipick(done(), -1, var("TurnStep")))
    put("TurnLastYaw", var("TurnYaw"))
    put("TurnLast", loc)
    put("TurnHas", "true")

    # the leans onto the pelvis, spine and head (a positive Unreal pitch tips the top to the figure's right)
    brace = clamp(div(mul(var("AccX"), -1.0), A["back"]), 0.0, 1.0)
    H = L["lean"]
    hip_x = mul(r("Sin", A=var("LeanRoll")), H["hipShare"] * H["hipHeight"] * 100 / scale)
    shift = vec(hip_x, mul(brace, -A["knee"]["back"] * 100 / scale), mul(brace, -A["knee"]["drop"] * 100 / scale))
    put("PelvisOffset", r("Add_VectorVector", A=var("PelvisOffset"), B=shift))
    put("PelvisRot", r("MakeRotator", Roll=0.0, Pitch=mul(var("LeanRoll"), -H["hipRoll"] * DEG), Yaw=0.0))
    spine = f("BreakRotator", InRot=var("SpineLean"))
    put("SpineLean", r("MakeRotator", Roll=add(tools.out(spine, "Roll"), mul(var("AccX"), -DEG)),
                       Pitch=mul(var("LeanRoll"), -DEG), Yaw=mul(var("LeanTorso"), -DEG)))
    put("HeadLean", r("MakeRotator", Roll=mul(var("AccX"), A["head"] * DEG), Pitch=mul(var("LeanRoll"), H["headRight"] * DEG),
                      Yaw=mul(sub(var("LeanHead"), var("LeanTorso")), -DEG)))
    return made
