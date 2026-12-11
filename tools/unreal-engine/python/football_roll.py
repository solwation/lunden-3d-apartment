"""Two campus footballs on the ground and in the air (#2351, #2683): a port of src/footballphysics.js advanceFootball.

The state is the web's, in the pitch's own frame in cm (tools/unreal-engine/football-contract.json): per ball the spot
(u across, v along the pitch, as a vector with Z 0), the ground velocity, the height above the ground and its climb
speed, the reset time and the last header time. One fixed 10 ms tick (StepWorld) moves each free ball (gravity, bounce,
air drag or ground friction), lets the local player head it, keeps it off the goal posts and the crossbar, counts a goal
when the whole ball has passed the goal line inside the opening and under the bar, sends it home after a goal or once it
leaves the run-off, and then resolves the two balls against each other. The dribbled ball follows the feet (DribbleTo).
Draw puts each ball on the traced campus ground plus its height. `Dribbling`, `Velocity` (world cm/s) and `ResetAt` are
views of the ball the player plays (`Current`) for the HUD and the older tests.
"""

import json
from pathlib import Path

import player_parts as pp

MATH = "KismetMathLibrary:"
ARRAY = "KismetArrayLibrary:"
BALL = "/Game/Lunden/Football/BP_LundenFootballBall"
PLAY = "/Game/Lunden/Football/BPC_LundenFootball"
ME = pp.class_path(PLAY) + ":"
CONTRACT_FILE = Path(__file__).resolve().parents[1] / "football-contract.json"
CONTRACT = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
K = CONTRACT["constants"]
FUNCTIONS = ("Ask", "PlaceBall", "Draw", "Spawn", "Posts", "Crossing", "Header", "StepBall", "Collide", "StepWorld", "RunTicks",
             "DribbleTo", "Mirror", "ToLocal", "ToWorld")
LEGACY = ("MoveBall", "TryGoal", "SetReset", "AdvanceBall")  # (#2351's one-ball functions, removed on rebuild)
VARIABLES = {"Spots": pp.array(pp.VEC), "Velocities": pp.array(pp.VEC), "Heights": pp.array(pp.REAL),
             "Climbs": pp.array(pp.REAL), "ResetAts": pp.array(pp.REAL), "HeaderAts": pp.array(pp.REAL),
             "Clock": pp.REAL, "Dribble": pp.INT, "Current": pp.INT, "Manual": pp.BOOL,
             "HeaderOn": pp.BOOL, "HeaderFeet": pp.VEC, "HeaderDir": pp.VEC,
             # #2684 (football_shared.py): in a room, a ball another player holds, the room's match, the next "q"
             "Held": pp.array(pp.BOOL), "Shared": pp.BOOL, "AskAt": pp.REAL}


def defaults():
    homes = [(u, v, 0.0) for u, v in CONTRACT["homes"]]
    return {"Spots": homes, "Velocities": [(0.0, 0.0, 0.0)] * 2, "Heights": [0.0, 0.0], "Climbs": [0.0, 0.0],
            "ResetAts": [0.0, 0.0], "HeaderAts": [0.0, 0.0], "Dribble": -1, "Current": 0, "Held": [False, False]}


def vector(xyz):
    return ",".join(str(float(value)) for value in xyz)


def add(g, a, b):
    return g.op("Add_VectorVector", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_VectorVector", A=a, B=b)


def scaled(g, value, scale):
    # A linked vector factor preserves fractional steps across Blueprint save and reload.
    factors = g.op("MakeVector", X=scale, Y=scale, Z=scale)
    return g.op("Multiply_VectorVector", A=value, B=factors)


def horizontal(g, point):
    return g.op("Multiply_VectorVector", A=point, B="1,1,0")


def both(g, a, b):
    return g.op("BooleanAND", A=a, B=b)


def either(g, a, b):
    return g.op("BooleanOR", A=a, B=b)


def delta(g, point, pitch, axis):
    return g.op("Dot_VectorVector", A=sub(g, point, vector(pitch["centreCm"])), B=vector(pitch[axis]))


# small graph helpers --------------------------------------------------------------------------------------------------

def f(g, name, i):
    return g.item(g.get(name), i)


def put(g, name, i, value):
    g.run(ARRAY + "Array_Set", TargetArray=g.get(name), Index=i, Item=value, bSizeToFit=False)


def uv(g, v):
    node = g.node_of(MATH + "BreakVector", InVec=v)
    return pp.out(node, "X"), pp.out(node, "Y")


def flat(g, x, y):
    return g.op("MakeVector", X=x, Y=y, Z=0)


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def plus(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def minus(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def lt(g, a, b):
    return g.op("Less_DoubleDouble", A=a, B=b)


def le(g, a, b):
    return g.op("LessEqual_DoubleDouble", A=a, B=b)


def gt(g, a, b):
    return g.op("Greater_DoubleDouble", A=a, B=b)


def ge(g, a, b):
    return g.op("GreaterEqual_DoubleDouble", A=a, B=b)


def local(g, name, kind, source):
    """A local variable set here (a pure input read later would see the arrays already changed)."""
    if not g.g.add_local_variable(name, kind, ""):
        raise RuntimeError("Could not add the local " + name)
    node = g.g.add_set_local_variable_node(name)
    g.step(node)
    pp.feed(node, name, source)
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def block(g, y):
    """A Sequence: `g` goes on into the conditional block; returns the graph that continues after it."""
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    return g.fork(pp.out(seq, "then_1"), y)


# the port --------------------------------------------------------------------------------------------------------------

def frames(bp, spec):
    pitch = spec["pitch"]
    centre, side, forward = (vector(pitch[k]) for k in ("centreCm", "side", "forward"))
    g, p = pp.function(bp, "ToLocal", [("World", pp.VEC)], [("Local", pp.VEC)], pure=True)
    rel = sub(g, p["World"], centre)
    g.ret(Local=flat(g, g.op("Dot_VectorVector", A=rel, B=side), g.op("Dot_VectorVector", A=rel, B=forward)))
    g, p = pp.function(bp, "ToWorld", [("Local", pp.VEC)], [("World", pp.VEC)], pure=True)
    u, v = uv(g, p["Local"])
    g.ret(World=add(g, centre, add(g, scaled(g, side, u), scaled(g, forward, v))))


def place(bp, spec):
    """PlaceBall(I): the ball on the traced campus ground at its spot, lifted by its height (#2351 MoveBall)."""
    terrain, radius = spec["pitch"]["centreCm"][2], K["ballR"]
    g, p = pp.function(bp, "PlaceBall", [("I", pp.INT)])
    actor = f(g, "Balls", p["I"])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=actor))
    x_y = horizontal(g, g.pure(ME + "ToWorld", result="World", Local=f(g, "Spots", p["I"])))
    up = add(g, x_y, vector((0, 0, terrain + 115)))
    down = add(g, x_y, vector((0, 0, terrain - 150)))
    ray = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=up, End=down,
                    TraceChannel="TraceTypeQuery1", bTraceComplex=True, DrawDebugType="None", bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(ray, "OutHit"))
    floor = g.op("SelectVector", A=pp.out(hit, "ImpactPoint"), B=add(g, x_y, vector((0, 0, terrain))),
                 bPickA=pp.out(ray, "ReturnValue"))
    lift = g.op("MakeVector", X=0, Y=0, Z=plus(g, radius, f(g, "Heights", p["I"])))
    g.run("Actor:K2_SetActorLocation", actor, NewLocation=add(g, floor, lift), bSweep=False, bTeleport=True)

    g, _ = pp.function(bp, "Draw")
    for i in range(2):
        g.run(ME + "PlaceBall", I=i)


def ask(bp):
    """Ask(): in a room, ask where the match is 0.35 s after the own prediction saw a goal, an out, a stop or a ball going
    home (src/football.js confirmAt; the room moves only when a message arrives)."""
    g, _ = pp.function(bp, "Ask")
    g.branch(g.get("Shared"))
    g.branch(le(g, g.get("AskAt"), 0))
    g.set("AskAt", plus(g, g.get("Clock"), .35))


def spawn(bp):
    """Spawn(I): src/footballphysics.js spawn: home, still, on the ground."""
    g, p = pp.function(bp, "Spawn", [("I", pp.INT)])
    home = g.op("SelectVector", A=vector((*CONTRACT["homes"][1], 0)), B=vector((*CONTRACT["homes"][0], 0)),
                bPickA=g.op("EqualEqual_IntInt", A=p["I"], B=1))
    put(g, "Spots", p["I"], home)
    put(g, "Velocities", p["I"], "0,0,0")
    for name in ("Heights", "Climbs", "ResetAts", "HeaderAts"):
        put(g, name, p["I"], 0)
    g.run(ME + "Ask")


def posts_graph(bp):
    g, p = pp.function(bp, "Posts", [("I", pp.INT), ("Old", pp.VEC)])
    i, old = p["I"], p["Old"]
    reach = K["ballR"] + K["postR"]
    half, line, depth = K["goalWidth"] / 2, K["length"] / 2, K["goalDepth"]
    tall = g.branch(le(g, f(g, "Heights", i), K["goalHeight"] + K["ballR"]))
    rest = g.fork(tall, g.y + 4000)
    names = iter(range(100))
    for x in (-half, half):
        for z in (-line, -line - depth, line, line + depth):
            after = block(g, g.y + 300)
            post = vector((x, z, 0))
            spot = f(g, "Spots", i)
            d = sub(g, spot, old)
            den = g.op("Dot_VectorVector", A=d, B=d)
            g.branch(gt(g, den, 0))
            t = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Dot_VectorVector", A=sub(g, post, old), B=d),
                                          B=g.op("FMax", A=den, B=1e-12)), Min=0, Max=1)
            q = sub(g, add(g, old, scaled(g, d, t)), post)
            dist = g.op("VSize", A=q)
            g.branch(lt(g, dist, reach))
            od = g.op("VSize", A=sub(g, old, post))
            back = scaled(g, d, g.op("Divide_DoubleDouble", A=-1, B=g.op("Sqrt", A=den)))
            away = scaled(g, sub(g, old, post), g.op("Divide_DoubleDouble", A=1, B=g.op("FMax", A=od, B=1e-12)))
            along = scaled(g, q, g.op("Divide_DoubleDouble", A=1, B=g.op("FMax", A=dist, B=1e-12)))
            normal = g.op("SelectVector", A=along, B=g.op("SelectVector", A=away, B=back, bPickA=gt(g, od, 1e-8)),
                          bPickA=gt(g, dist, 1e-8))
            k = next(names)
            n = local(g, f"Normal{k}", pp.VEC, normal)
            dot = local(g, f"Dot{k}", pp.REAL, g.op("Dot_VectorVector", A=f(g, "Velocities", i), B=n))
            put(g, "Spots", i, add(g, post, scaled(g, n, reach + .1)))
            g.branch(lt(g, dot, 0))
            put(g, "Velocities", i, sub(g, f(g, "Velocities", i), scaled(g, n, mul(g, 1 + K["postBounce"], dot))))
            g = after
    return g, rest, i, old


def crossbar_steps(g, i, old):
    """src/footballphysics.js crossbar: from 0.7 of the bar's height, a ball that crosses the goal line within the posts
    and within (ball + post) of the bar is turned back and down."""
    gh, reach = K["goalHeight"], K["ballR"] + K["postR"]
    g.branch(ge(g, f(g, "Heights", i), K["crossbarFrom"] * gh))
    for sign in (-1, 1):
        after = block(g, g.y + 300)
        line = sign * K["length"] / 2
        ou, ov = uv(g, old)
        nu, nv = uv(g, f(g, "Spots", i))
        crosses = le(g, mul(g, minus(g, ov, line), minus(g, nv, line)), 0)
        g.branch(both(g, crosses, le(g, g.op("Abs", A=nu), K["goalWidth"] / 2)))
        g.branch(le(g, g.op("Abs", A=minus(g, f(g, "Heights", i), gh)), reach))
        vu, vv = uv(g, f(g, "Velocities", i))
        put(g, "Velocities", i, flat(g, vu, mul(g, mul(g, vv, -1), (1 + K["postBounce"]) * .5)))
        put(g, "Climbs", i, mul(g, g.op("Abs", A=f(g, "Climbs", i)), -(1 + K["postBounce"]) * .5))
        gap = reach + 1
        put(g, "Heights", i, plus(g, gh, g.op("SelectFloat", A=-gap, B=gap, bPickA=lt(g, f(g, "Climbs", i), 0))))
        g = after


def build_posts(bp):
    g, rest, i, old = posts_graph(bp)
    # the bar is tested on every path, after the posts (a high ball skips the posts only)
    seq_rest = rest.named("Utilities|FlowControl|Sequence")
    rest.step(seq_rest, exec_out="then_0")
    pp.link(g.exec, pp.inp(seq_rest, "execute"))
    crossbar_steps(rest, i, old)


def crossing(bp):
    """Crossing(I, Old, At) -> Scored: src/footballphysics.js goalCrossing + crossing (a goal under the bar)."""
    g, p = pp.function(bp, "Crossing", [("I", pp.INT), ("Old", pp.VEC), ("At", pp.REAL)], [("Scored", pp.BOOL)])
    i, old, at = p["I"], p["Old"], p["At"]
    line = K["length"] / 2 + K["ballR"]
    opening = K["goalWidth"] / 2 - K["postR"] - K["ballR"]
    for side, score in ((0, "First"), (1, "Second")):
        sign = 1 if side else -1
        ou, ov = uv(g, old)
        nu, nv = uv(g, f(g, "Spots", i))
        past = ge(g, mul(g, ov, sign), line)
        short = lt(g, mul(g, nv, sign), line)
        skip = g.branch(g.op("Not_PreBool", A=either(g, past, short)))
        t = g.op("Divide_DoubleDouble", A=minus(g, sign * line, ov), B=minus(g, nv, ov))
        at_u = plus(g, ou, mul(g, minus(g, nu, ou), t))
        inside = both(g, both(g, ge(g, t, 0), le(g, t, 1)), le(g, g.op("Abs", A=at_u), opening))
        miss = g.branch(inside)
        # over the bar: no goal at all (goalCrossing returns null at once)
        g.fork(g.branch(lt(g, f(g, "Heights", i), K["goalHeight"])), g.y + 220).ret(Scored=False)
        # (in a room only the room counts goals: its score arrives in the next football row)
        counted = g.fork(g.branch(g.op("Not_PreBool", A=g.get("Shared"))), g.y + 150)
        g.set(score, g.op("Min", A=g.op("Add_IntInt", A=g.get(score), B=1), B=1000000))
        seq = g.named("Utilities|FlowControl|Sequence")
        g.step(seq, exec_out="then_0")
        pp.link(counted.exec, pp.inp(seq, "execute"))
        put(g, "Velocities", i, "0,0,0")
        put(g, "Heights", i, 0)
        put(g, "Climbs", i, 0)
        put(g, "ResetAts", i, plus(g, at, K["goalReset"]))
        put(g, "Spots", i, flat(g, nu, sign * (K["length"] / 2 + K["goalDepth"] * .45)))
        g.run(ME + "Ask")
        mine = g.branch(g.op("EqualEqual_IntInt", A=g.get("Dribble"), B=i))
        g.set("Dribble", -1)
        g.ret(Scored=True)
        g.fork(mine, g.y + 200).ret(Scored=True)
        nxt = g.fork(skip, g.y + 700)
        # both the "not crossing" and the "outside the posts" paths try the other goal
        seq = nxt.named("Utilities|FlowControl|Sequence")
        nxt.step(seq, exec_out="then_0")
        pp.link(miss, pp.inp(seq, "execute"))
        g = nxt
    g.ret(Scored=False)


def header(bp):
    """Header(I, At) -> Headed: src/footballphysics.js headers, for the local player (HeaderOn, HeaderFeet, HeaderDir)."""
    g, p = pp.function(bp, "Header", [("I", pp.INT), ("At", pp.REAL)], [("Headed", pp.BOOL)])
    i, at = p["I"], p["At"]
    no = lambda branch_else: g.fork(branch_else, g.y + 260).ret(Headed=False)  # noqa: E731
    no(g.branch(g.get("HeaderOn")))
    h = f(g, "Heights", i)
    low, high = K["headerHeight"]
    no(g.branch(both(g, ge(g, h, low), le(g, h, high))))
    last = f(g, "HeaderAts", i)
    recent = both(g, gt(g, last, 0), lt(g, minus(g, at, last), K["headerEvery"]))
    no(g.branch(g.op("Not_PreBool", A=recent)))
    feet = g.get("HeaderFeet")
    no(g.branch(le(g, g.op("VSize", A=sub(g, f(g, "Spots", i), feet)), K["headerReach"])))
    d = g.get("HeaderDir")
    speed = g.op("FMax", A=K["headerSpeed"], B=mul(g, g.op("VSize", A=f(g, "Velocities", i)), .85))
    put(g, "Velocities", i, scaled(g, d, speed))
    put(g, "Climbs", i, K["headerLift"])
    put(g, "Heights", i, g.op("FMax", A=f(g, "Heights", i), B=K["headerMinHeight"]))
    put(g, "Spots", i, add(g, feet, scaled(g, d, K["headerAhead"])))
    put(g, "HeaderAts", i, at)
    g.set("Current", i)
    g.ret(Headed=True)


def step_ball(bp):
    """StepBall(I, At): one tick of one free ball (the inner loop of advanceFootball)."""
    g, p = pp.function(bp, "StepBall", [("I", pp.INT), ("At", pp.REAL)])
    i, at, dt = p["I"], p["At"], K["step"]
    waiting = g.branch(gt(g, f(g, "ResetAts", i), 0))
    g.branch(ge(g, at, f(g, "ResetAts", i)))
    g.run(ME + "Spawn", I=i)
    g = g.fork(waiting, 500)
    g.branch(g.op("NotEqual_IntInt", A=g.get("Dribble"), B=i))
    g.branch(g.op("Not_PreBool", A=f(g, "Held", i)))  # (#2684: at another player's feet, from the room's row)
    old = local(g, "Old", pp.VEC, f(g, "Spots", i))
    # gravity, landing and bounce
    after = block(g, 900)
    g.branch(either(g, gt(g, f(g, "Heights", i), 0), g.op("NotEqual_DoubleDouble", A=f(g, "Climbs", i), B=0)))
    put(g, "Climbs", i, minus(g, f(g, "Climbs", i), K["gravity"] * dt))
    put(g, "Heights", i, plus(g, f(g, "Heights", i), mul(g, f(g, "Climbs", i), dt)))
    g.branch(le(g, f(g, "Heights", i), 0))
    put(g, "Heights", i, 0)
    rest = g.branch(lt(g, f(g, "Climbs", i), -K["landSpeed"]))
    put(g, "Climbs", i, mul(g, f(g, "Climbs", i), -K["ballBounce"]))
    put(g, "Velocities", i, scaled(g, f(g, "Velocities", i), K["landKeep"]))
    g.fork(rest, g.y + 200).run(ARRAY + "Array_Set", TargetArray=g.get("Climbs"), Index=i, Item=0, bSizeToFit=False)
    g = after
    # drag in the air, friction on the ground
    air = local(g, "InAir", pp.BOOL, gt(g, f(g, "Heights", i), 0))
    speed = local(g, "Speed", pp.REAL, g.op("VSize", A=f(g, "Velocities", i)))
    drag = g.op("SelectFloat", A=K["airDrag"], B=K["friction"], bPickA=air)
    keep = g.op("SelectFloat", A=g.op("Divide_DoubleDouble", A=g.op("FMax", A=0, B=minus(g, speed, mul(g, drag, dt))),
                                      B=g.op("FMax", A=speed, B=1e-12)), B=0, bPickA=gt(g, speed, 0))
    put(g, "Velocities", i, scaled(g, f(g, "Velocities", i), keep))
    put(g, "Spots", i, add(g, f(g, "Spots", i), scaled(g, f(g, "Velocities", i), dt)))
    g.run(ME + "Header", I=i, At=at)
    g.run(ME + "Posts", I=i, Old=old)
    scored = pp.out(g.run(ME + "Crossing", I=i, Old=old, At=at), "Scored")
    g.branch(g.op("Not_PreBool", A=scored))
    su, sv = uv(g, f(g, "Spots", i))
    out = either(g, gt(g, g.op("Abs", A=su), K["width"] / 2 + K["runoff"]), gt(g, g.op("Abs", A=sv), K["length"] / 2 + K["runoff"]))
    inside = g.branch(out)
    put(g, "Velocities", i, "0,0,0")
    put(g, "Climbs", i, 0)
    put(g, "Heights", i, 0)
    put(g, "ResetAts", i, plus(g, at, K["outReset"]))
    g.run(ME + "Ask")
    mine = g.branch(g.op("EqualEqual_IntInt", A=g.get("Dribble"), B=i))
    g.set("Dribble", -1)
    g = g.fork(inside, g.y + 500)
    still = both(g, both(g, g.op("Not_PreBool", A=air), gt(g, speed, 0)),
                          both(g, lt(g, g.op("VSize", A=f(g, "Velocities", i)), K["stopSpeed"]),
                               lt(g, g.op("Abs", A=f(g, "Climbs", i)), K["restClimb"])))
    g.branch(still)
    put(g, "Velocities", i, "0,0,0")
    put(g, "Climbs", i, 0)
    g.run(ME + "Ask")


def collide(bp):
    """Collide(At): the two balls against each other (equal masses, ballBounce; a dribbled ball does not give way)."""
    g, p = pp.function(bp, "Collide", [("At", pp.REAL)])
    at = p["At"]
    g.branch(both(g, le(g, f(g, "ResetAts", 0), 0), le(g, f(g, "ResetAts", 1), 0)))
    rr = 2 * K["ballR"]
    a, b = f(g, "Spots", 0), f(g, "Spots", 1)
    dist = g.op("VSize", A=sub(g, b, a))
    close = both(g, lt(g, dist, rr), lt(g, g.op("Abs", A=minus(g, f(g, "Heights", 0), f(g, "Heights", 1))), rr))
    g.branch(close)
    old_a = local(g, "OldA", pp.VEC, f(g, "Spots", 0))
    old_b = local(g, "OldB", pp.VEC, f(g, "Spots", 1))
    d = local(g, "Dist", pp.REAL, g.op("VSize", A=sub(g, old_b, old_a)))
    n = local(g, "N", pp.VEC, g.op("SelectVector", A=scaled(g, sub(g, old_b, old_a), g.op("Divide_DoubleDouble", A=1, B=g.op("FMax", A=d, B=1e-12))),
                                    B="1,0,0", bPickA=gt(g, d, 1e-8)))
    dribble = g.get("Dribble")
    held = [either(g, g.op("EqualEqual_IntInt", A=dribble, B=k), f(g, "Held", k)) for k in range(2)]  # (a held ball stays)
    share = local(g, "Share", pp.REAL, g.op("SelectFloat", A=0, B=g.op("SelectFloat", A=1, B=.5, bPickA=held[1]), bPickA=held[0]))
    over = minus(g, rr, d)
    put(g, "Spots", 0, sub(g, old_a, scaled(g, n, mul(g, over, share))))
    put(g, "Spots", 1, add(g, old_b, scaled(g, n, mul(g, over, minus(g, 1, share)))))
    closing = local(g, "Closing", pp.REAL, g.op("Dot_VectorVector", A=sub(g, f(g, "Velocities", 1), f(g, "Velocities", 0)), B=n))
    after = block(g, g.y + 500)
    g.branch(lt(g, closing, 0))
    impulse = mul(g, closing, -(1 + K["ballBounce"]))
    put(g, "Velocities", 0, sub(g, f(g, "Velocities", 0), scaled(g, n, mul(g, impulse, share))))
    put(g, "Velocities", 1, add(g, f(g, "Velocities", 1), scaled(g, n, mul(g, impulse, minus(g, 1, share)))))
    g = after
    for index, old in ((0, old_a), (1, old_b)):
        g.run(ME + "Posts", I=index, Old=old)
        g.run(ME + "Crossing", I=index, Old=old, At=at)


def world_step(bp):
    g, _ = pp.function(bp, "StepWorld")
    g.set("Clock", plus(g, g.get("Clock"), K["step"]))
    for i in range(2):
        g.run(ME + "StepBall", I=i, At=g.get("Clock"))
    g.run(ME + "Collide", At=g.get("Clock"))

    g, p = pp.function(bp, "RunTicks", [("Count", pp.INT)])
    g.count(1, p["Count"])
    g.run(ME + "StepWorld")


def dribble_to(bp, spec):
    """DribbleTo(Foot): the dribbled ball at the feet (a goal still counts; #2351 sends it home past the run-off)."""
    g, p = pp.function(bp, "DribbleTo", [("Foot", pp.VEC)])
    i = g.get("Dribble")
    g.branch(g.op("GreaterEqual_IntInt", A=i, B=0))
    old = local(g, "Old", pp.VEC, f(g, "Spots", i))
    put(g, "Spots", i, p["Foot"])
    put(g, "Velocities", i, "0,0,0")
    put(g, "Heights", i, 0)
    put(g, "Climbs", i, 0)
    g.run(ME + "Posts", I=i, Old=old)
    scored = pp.out(g.run(ME + "Crossing", I=i, Old=old, At=g.get("Clock")), "Scored")
    g.branch(g.op("Not_PreBool", A=scored))
    su, sv = uv(g, f(g, "Spots", i))
    g.branch(either(g, gt(g, g.op("Abs", A=su), K["width"] / 2 + K["runoff"]), gt(g, g.op("Abs", A=sv), K["length"] / 2 + K["runoff"])))
    put(g, "ResetAts", i, plus(g, g.get("Clock"), K["outReset"]))
    g.set("Dribble", -1)


def mirror(bp):
    g, _ = pp.function(bp, "Mirror")
    i = g.get("Current")
    g.set("Dribbling", g.op("GreaterEqual_IntInt", A=g.get("Dribble"), B=0))
    vu, vv = uv(g, f(g, "Velocities", i))
    side, forward = g.pure(ME + "ToWorld", result="World", Local="1,0,0"), g.pure(ME + "ToWorld", result="World", Local="0,1,0")
    origin = g.pure(ME + "ToWorld", result="World", Local="0,0,0")
    g.set("Velocity", add(g, scaled(g, sub(g, side, origin), vu), scaled(g, sub(g, forward, origin), vv)))
    g.set("ResetAt", f(g, "ResetAts", i))


def build(bp, spec):
    frames(bp, spec)
    ask(bp)
    spawn(bp)
    place(bp, spec)
    build_posts(bp)
    crossing(bp)
    header(bp)
    step_ball(bp)
    collide(bp)
    world_step(bp)
    dribble_to(bp, spec)
    mirror(bp)
