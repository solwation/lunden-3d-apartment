"""#2348: the web's handrail hand (src/avatarstairs.js railTarget, src/avatar.js) and the sole's slope (src/avatarfootik.js
slopePitch) in ABP_LundenAvatar, for every figure. Called by build_avatar_rig.py after the stair and turn sets.

The rails are the web's registered polylines (avatar-rails.json, capture-avatar-rails.cjs) as segment ends RailA/RailB
(cm) on BP_LundenAvatar, searched by its function NearestRail only while the figure climbs. A held thing's arm IK
(ABP_LundenLook) runs after the rail hand, so a busy hand keeps its thing."""
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp

RAILS = Path(__file__).resolve().parents[1] / "avatar-rails.json"
DEG = 180.0 / math.pi
# cm per metre of the web's lineTol: half of it, *guess*. The exported stair has a 4.7 cm ledge under a toe at some risers,
# which the web's 1 cm would just let through as a slope; a real ramp lies on its line.
LINE_TOL = 50.0


def rail_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n") + RAILS.read_bytes().replace(b"\r\n", b"\n")


def variables(real, vec, boolean, integer):
    made = {"StairAmt": real, "RailFound": boolean, "RailHit": vec, "RailOk": boolean, "RailSide": integer, "RailNewSide": integer,
            "RailComp": vec, "RailAt": vec, "RailFwd": real, "RailLeft": real, "RailW": real, "RailAlphaL": real, "RailAlphaR": real}
    for side in "LR":
        made.update({"Sole" + side: real, "SoleGoal" + side: real, "SoleAnkle" + side: real, "SoleHeel" + side: real,
                     "SoleToe" + side: real, "SoleHit" + side: boolean, "SoleAt" + side: vec})
    return made


def build_rail_function(bp):
    """NearestRail(Wanted, Point, FloorZ, MaxDist, Low, High) -> Found, Hit: the closest rail point to Point in plan whose
    height over FloorZ is within Low..High (the rail's height interpolated along the segment). Returns the defaults."""
    BP = u.BlueprintEditorLibrary
    if BP.find_graph(bp, "NearestRail"):
        BP.remove_function_graph(bp, "NearestRail")
    pp.variables(bp, {"RailA": pp.array(pp.VEC), "RailB": pp.array(pp.VEC), "RailBest": pp.REAL, "RailPoint": pp.VEC,
                      "RailSeen": pp.BOOL})
    g, p = pp.function(bp, "NearestRail", [("Wanted", pp.BOOL), ("Point", pp.VEC), ("FloorZ", pp.REAL), ("MaxDist", pp.REAL),
                                           ("Low", pp.REAL), ("High", pp.REAL)], [("Found", pp.BOOL), ("Hit", pp.VEC)])
    g.set("RailSeen", False)
    g.set("RailBest", p["MaxDist"])
    no = g.branch(p["Wanted"])
    g.fork(no, 800).ret(Found=False, Hit=g.get("RailPoint"))
    a, index, done = g.loop(g.get("RailA"))
    b = g.item(g.get("RailB"), index)
    point = p["Point"]
    edge = g.op("Subtract_VectorVector", A=b, B=a)
    flat = g.op("MakeVector", X=pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=edge), "X"),
                Y=pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=edge), "Y"), Z=0)
    length = g.op("Dot_VectorVector", A=flat, B=flat)
    along = g.op("Dot_VectorVector", A=g.op("Subtract_VectorVector", A=point, B=a), B=flat)
    t = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=along, B=g.op("FMax", A=length, B=0.001)), Min=0, Max=1)
    at = g.op("VLerp", A=a, B=b, Alpha=t)
    split = g.node_of("KismetMathLibrary:BreakVector", InVec=at)
    height = g.op("Subtract_DoubleDouble", A=pp.out(split, "Z"), B=p["FloorZ"])
    apart = g.op("VSizeXY", A=g.op("Subtract_VectorVector", A=at, B=point))
    g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=height, B=p["Low"]),
                                       B=g.op("LessEqual_DoubleDouble", A=height, B=p["High"])),
                  B=g.op("Less_DoubleDouble", A=apart, B=g.get("RailBest"))))
    g.set("RailPoint", at)  # (before RailBest: the point is read from the same pure nodes)
    g.set("RailBest", apart)
    g.set("RailSeen", True)
    g.fork(done, -800).ret(Found=g.get("RailSeen"), Hit=g.get("RailPoint"))
    pp.compiled(bp)
    rails = json.loads(RAILS.read_text(encoding="utf-8"))["rails"]
    cm = lambda q: u.Vector(q[0] * 100, q[2] * 100, q[1] * 100)  # noqa: E731  (web x, y up, z -> X, Y, Z up)
    return {"RailA": [cm(a) for r in rails for a in r[:-1]], "RailB": [cm(b) for r in rails for b in r[1:]]}


def sets(tools, g, typed, dt, owner, K, x, class_path):
    """The rail hand's target and weight and each sole's slope; K = avatar-contract.json."""
    M = "KismetMathLibrary:"
    col = [x]
    made = []

    def f(name, **pins_):
        node = g.call(name if ":" in name else M + name, col[0], 2400)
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
        return tools.out(g.get(name, x=col[0], y=2600), name)

    def theirs(name):
        node = g.get(name, class_path, x=col[0], y=2700)
        tools.link(typed, tools.inp(node, "self"))
        return tools.out(node, name)

    def put(name, src):
        s = g.set(name, x=col[0], y=2200)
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
    le = lambda a, b: r("LessEqual_DoubleDouble", A=a, B=b)
    clamp = lambda v, lo, hi: r("FClamp", Value=v, Min=lo, Max=hi)
    pick = lambda c, a, b: r("SelectFloat", A=a, B=b, bPickA=c)
    both = lambda a, b: r("BooleanAND", A=a, B=b)
    no = lambda a: r("Not_PreBool", A=a)
    vx = lambda v, axis: tools.out(f("BreakVector", InVec=v), axis)

    def smooth(v, lo, hi):
        t = clamp(div(sub(v, lo), hi - lo), 0.0, 1.0)
        return mul(mul(t, t), sub(3.0, mul(t, 2.0)))

    def follow(name, goal, rate):
        now = var(name)
        return add(now, mul(sub(goal, now), sub(1.0, r("Exp", A=mul(dt, -rate)))))

    stairs, foot = K["stairs"], K["footIK"]
    loc = tools.out(f("Actor:K2_GetActorLocation", self=owner), "ReturnValue")
    fwd = tools.out(f("Actor:GetActorForwardVector", self=owner), "ReturnValue")
    right = tools.out(f("Actor:GetActorRightVector", self=owner), "ReturnValue")
    comp = tools.out(f("AnimInstance:GetOwningComponent"), "ReturnValue")
    c2w = tools.out(f("SceneComponent:K2_GetComponentToWorld", self=comp), "ReturnValue")
    standing = lambda: no(r("BooleanOR", A=r("BooleanOR", A=var("Sitting"), B=var("LieOn")),
                            B=r("BooleanOR", A=var("JumpUp"), B=gt(var("SwimAmt"), 0.01))))

    # the rail hand (avatar.js): wanted by how much of a stair this is, the point a little ahead of the hips
    amount = mul(smooth(r("Abs", A=var("StairC")), *stairs["slope"]), smooth(div(var("StairVh"), 100.0), *stairs["speed"]))
    put("StairAmt", pick(standing(), amount, 0.0))
    scale = theirs("HeightScale")
    ahead = r("Multiply_VectorFloat", A=fwd, B=mul(scale, stairs["ahead"] * 100))
    call = g.g.add_call_function_node(class_path + ":NearestRail")
    g.at(call, col[0], 2400)
    col[0] += 300
    tools.link(typed, tools.inp(call, "self"))
    tools.link(gt(var("StairAmt"), 0.05), tools.inp(call, "Wanted"))
    tools.link(r("Add_VectorVector", A=loc, B=ahead), tools.inp(call, "Point"))
    tools.link(vx(loc, "Z"), tools.inp(call, "FloorZ"))
    tools.link(mul(scale, (stairs["maxDist"] + stairs["ahead"]) * 100), tools.inp(call, "MaxDist"))
    tools.value(call, "Low", stairs["height"][0] * 100)
    tools.value(call, "High", stairs["height"][1] * 100)
    made.append(call)
    put("RailFound", tools.out(call, "Found"))
    put("RailHit", tools.out(call, "Hit"))
    offset = r("Subtract_VectorVector", A=var("RailHit"), B=loc)
    put("RailFwd", div(r("Dot_VectorVector", A=offset, B=fwd), scale))
    put("RailLeft", div(mul(r("Dot_VectorVector", A=offset, B=right), -1.0), scale))
    beside = r("Abs", A=var("RailLeft"))
    put("RailOk", both(both(var("RailFound"), le(beside, stairs["reach"] * 100)), both(gt(beside, 12.0), gt(var("RailFwd"), -30.0))))
    held = clamp(var("RailFwd"), -10.0, stairs["front"] * 100)
    target = r("Subtract_VectorVector", A=var("RailHit"), B=r("Multiply_VectorFloat", A=fwd, B=mul(sub(var("RailFwd"), held), scale)))
    put("RailComp", r("InverseTransformLocation", T=c2w, Location=target))
    put("RailNewSide", r("SelectInt", A=1, B=-1, bPickA=gt(var("RailLeft"), 0.0)))
    fresh = lambda: both(var("RailOk"), r("Less_DoubleDouble", A=var("RailW"), B=0.02))
    put("RailSide", r("SelectInt", A=var("RailNewSide"), B=var("RailSide"), bPickA=var("RailOk")))
    moved = r("VLerp", A=var("RailAt"), B=var("RailComp"), Alpha=sub(1.0, r("Exp", A=mul(dt, -stairs["rate"]))))
    put("RailAt", r("SelectVector", A=var("RailComp"), B=r("SelectVector", A=moved, B=var("RailAt"), bPickA=var("RailOk")), bPickA=fresh()))
    put("RailW", follow("RailW", pick(var("RailOk"), r("FMin", A=mul(var("StairAmt"), 1.5), B=1.0), 0.0), stairs["rate"]))
    weight = pick(gt(var("RailW"), 0.01), var("RailW"), 0.0)
    put("RailAlphaL", pick(r("EqualEqual_IntInt", A=var("RailSide"), B=1), weight, 0.0))
    put("RailAlphaR", pick(r("EqualEqual_IntInt", A=var("RailSide"), B=-1), weight, 0.0))

    # the soles (footGround / slopePitch): ground under the ankle, the heel and the toe along the figure's heading
    heel, toe = foot["heel"] * 100, foot["toe"] * 100
    length = heel + toe

    def ground(prefix, side, x_, y_, top, miss):
        trace = g.call("KismetSystemLibrary:LineTraceSingle", col[0], 2400)
        col[0] += 200
        floor = vx(loc, "Z")
        tools.link(r("MakeVector", X=x_, Y=y_, Z=top), tools.inp(trace, "Start"))
        tools.link(r("MakeVector", X=x_, Y=y_, Z=sub(floor, foot["maxDrop"] * 100 + 30)), tools.inp(trace, "End"))
        tools.value(trace, "TraceChannel", "TraceTypeQuery1")
        tools.value(trace, "bIgnoreSelf", "true")
        made.append(trace)
        result = f("GameplayStatics:BreakHitResult", Hit=tools.out(trace, "OutHit"))
        hit = vx(tools.out(result, "ImpactPoint"), "Z")
        ok = tools.out(trace, "ReturnValue")
        put(prefix + side, pick(ok, hit, miss if miss is not None else floor))
        return ok

    for side in "LR":
        bone = f("SceneComponent:GetSocketLocation", self=comp, InSocketName="ik_foot_" + side.lower())
        put("SoleAt" + side, tools.out(bone, "ReturnValue"))
        at = var("SoleAt" + side)
        ax, ay = vx(at, "X"), vx(at, "Y")
        root_top = add(vx(loc, "Z"), foot["reach"] * 100)
        first = ground("SoleAnkle", side, ax, ay, root_top, None)
        put("SoleHit" + side, first)
        ref = add(var("SoleAnkle" + side), foot["edgeTol"] * 100)
        for prefix, d in (("SoleHeel", -heel), ("SoleToe", toe)):
            ground(prefix, side, add(ax, mul(vx(fwd, "X"), d)), add(ay, mul(vx(fwd, "Y"), d)), ref, var("SoleAnkle" + side))
        rise = sub(var("SoleToe" + side), var("SoleHeel" + side))
        line = add(var("SoleHeel" + side), mul(rise, heel / length))
        straight = both(le(r("Abs", A=rise), foot["edgeSlope"] * length),
                        le(r("Abs", A=sub(var("SoleAnkle" + side), line)), add(foot["lineTol"] * LINE_TOL, mul(r("Abs", A=rise), foot["lineShare"]))))
        angle = clamp(r("DegAtan2", Y=rise, X=length), -foot["maxPitch"] * DEG, foot["maxPitch"] * DEG)
        put("SoleGoal" + side, pick(both(both(straight, var("SoleHit" + side)), standing()), angle, 0.0))
        put("Sole" + side, follow("Sole" + side, var("SoleGoal" + side), foot["rate"]))
        # (a positive Unreal roll is toe down; the turn step's yaw stays)
        put("FootRot" + side, r("MakeRotator", Roll=mul(var("Sole" + side), -1.0), Pitch=0.0, Yaw=var("TurnFootYaw" + side)))
    return made
