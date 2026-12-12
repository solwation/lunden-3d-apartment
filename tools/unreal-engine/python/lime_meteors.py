"""#2694: Meteoriter on the clubhouse computers, in BP_LundenLime (build_clubhouse_blocks.py; lime_catalogue.py chooses it).

src/meteors.js MeteorsGame in Blueprint, in METEORS's units (a 32 x 20 field, seconds), stepped at the web's fixed 60 Hz:
a turning, thrusting, shooting ship with inertia and wrap-around, meteors that split in two smaller, faster ones when hit,
three lives, waves that grow and speed up; drawn on the computer's canvas as src/arcadeview.js drawMeteors (outlines,
bullets, the ship blinking while it cannot be hit, its flame, score, wave and lives, and the start / game-over card with
the profile's best rounds). tools/unreal-engine/game-catalogue.json has the rules and a fixture: a seeded game (Seeded,
Seed: the contract's LCG instead of the engine's random) under scripted input, which tests/test_lime_catalogue.py replays.
"""

import player_parts as pp

A, S, M = "KismetArrayLibrary:", "KismetStringLibrary:", "KismetMathLibrary:"
CANVAS = "Canvas:"
ROCKS = ("MRX", "MRY", "MRVX", "MRVY", "MRR", "MRSpin")
BULLETS = ("MBX", "MBY", "MBVX", "MBVY", "MBLife")
FUNCTIONS = ("MRandom", "MWrap", "MNear", "MNewShip", "MReset", "MAddRock", "MNextWave", "MSplit", "MFire", "MTick", "MStep",
             "MStart", "MDraw")


def variables():
    return {**{k: pp.array(pp.REAL) for k in ROCKS + BULLETS}, "MRSize": pp.array(pp.INT),
            "MSX": pp.REAL, "MSY": pp.REAL, "MSVX": pp.REAL, "MSVY": pp.REAL, "MSA": pp.REAL, "MAlive": pp.BOOL,
            "MSafeUntil": pp.REAL, "MDeadAt": pp.REAL, "MScore": pp.INT, "MLives": pp.INT, "MWave": pp.INT, "MMs": pp.REAL,
            "MAcc": pp.REAL, "MCooldown": pp.REAL, "MRunning": pp.BOOL, "MOver": pp.BOOL, "MHits": pp.INT,
            "MLeft": pp.BOOL, "MRight": pp.BOOL, "MThrust": pp.BOOL, "MFireHeld": pp.BOOL, "MSeeded": pp.BOOL, "MSeed": pp.BP.get_basic_type_by_name("int64")}


EDITABLE = ("MSX", "MSY", "MSA", "MAlive", "MSafeUntil", "MScore", "MLives", "MWave", "MRunning", "MOver", "MRX", "MRSize", "MBX",
            "MLeft", "MRight", "MThrust", "MFireHeld", "MSeeded", "MSeed", "MMs")


def d(g, op, a, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


def i(g, op, a, b):
    return g.op(op + "_IntInt", A=a, B=b)


def real(g, value):
    return g.op("Conv_IntToDouble", InInt=value)


def push(g, name, value):
    g.run(A + "Array_Add", TargetArray=g.get(name), NewItem=value)


def put(g, name, index, value):
    g.run(A + "Array_Set", TargetArray=g.get(name), Index=index, Item=value, bSizeToFit=True)


def side(g):
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 450)


def merge(g, *execs):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for e in execs:
        pp.link(e, pp.inp(node, "execute"))


def install(bp, c, me):
    from build_network_peers import local_value
    from build_stats import local, lget, lset
    C = c["meteors"]
    W, H = float(C["width"]), float(C["height"])

    # the web's Math.random, or the contract's LCG for the fixture
    g, _ = pp.function(bp, "MRandom", [], [("Value", pp.REAL)])
    engine = g.branch(g.get("MSeeded"))
    nxt = g.op("Percent_Int64Int64", A=g.op("Multiply_Int64Int64", A=g.get("MSeed"), B=16807), B=2147483647)  # (Park-Miller)
    g.set("MSeed", nxt)
    g.ret(Value=d(g, "Divide", g.op("Conv_Int64ToDouble", InInt=g.get("MSeed")), 2147483647.0))
    e = g.fork(engine, g.y + 400)
    e.ret(Value=e.op("RandomFloat"))

    g, p = pp.function(bp, "MWrap", [("V", pp.REAL), ("Max", pp.REAL)], [("Wrapped", pp.REAL)], pure=True)
    floor = real(g, g.op("FFloor", A=d(g, "Divide", p["V"], p["Max"])))
    g.ret(Wrapped=d(g, "Subtract", p["V"], d(g, "Multiply", floor, p["Max"])))

    g, p = pp.function(bp, "MNear", [("AX", pp.REAL), ("AY", pp.REAL), ("BX", pp.REAL), ("BY", pp.REAL), ("R", pp.REAL)],
                       [("Near", pp.BOOL)], pure=True)
    dx = g.op("Abs", A=d(g, "Subtract", p["AX"], p["BX"]))
    dy = g.op("Abs", A=d(g, "Subtract", p["AY"], p["BY"]))
    wx = g.op("FMin", A=dx, B=d(g, "Subtract", W, dx))
    wy = g.op("FMin", A=dy, B=d(g, "Subtract", H, dy))
    g.ret(Near=d(g, "Less", d(g, "Add", d(g, "Multiply", wx, wx), d(g, "Multiply", wy, wy)), d(g, "Multiply", p["R"], p["R"])))

    def near(h, ax, ay, bx, by, r):
        return h.pure(me + "MNear", result="Near", AX=ax, AY=ay, BX=bx, BY=by, R=r)

    def wrap(h, v, m):
        return h.pure(me + "MWrap", result="Wrapped", V=v, Max=m)

    def rnd(h, name):
        node = h.node_of(me + "MRandom")
        return local_value(h, name, pp.REAL, pp.out(node, "Value"))

    g, p = pp.function(bp, "MNewShip", [("Ms", pp.REAL)])
    for k, v in (("MSX", W / 2), ("MSY", H / 2), ("MSVX", 0.0), ("MSVY", 0.0), ("MSA", -3.141592653589793 / 2), ("MAlive", True)):
        g.set(k, v)
    g.set("MSafeUntil", d(g, "Add", p["Ms"], float(C["invulnMs"])))
    g.set("MDeadAt", 0.0)

    g, _ = pp.function(bp, "MReset")
    g.run(me + "MNewShip", Ms=0.0)
    for k in ROCKS + BULLETS + ("MRSize",):
        g.run(A + "Array_Clear", TargetArray=g.get(k))
    for k, v in (("MScore", 0), ("MLives", C["lives"]), ("MWave", 0), ("MMs", 0.0), ("MAcc", 0.0), ("MCooldown", 0.0),
                 ("MRunning", False), ("MOver", False), ("MHits", 0)):
        g.set(k, v)

    # rock(size, x, y, angle, speed): spin = random * 6 after the velocity (the object literal's order)
    g, p = pp.function(bp, "MAddRock", [("Size", pp.INT), ("X", pp.REAL), ("Y", pp.REAL), ("Angle", pp.REAL), ("Speed", pp.REAL)])
    spin = rnd(g, "Spin")
    push(g, "MRSize", p["Size"])
    push(g, "MRX", p["X"])
    push(g, "MRY", p["Y"])
    radius = g.op("SelectFloat", A=C["sizes"][0], B=g.op("SelectFloat", A=C["sizes"][1], B=C["sizes"][2], bPickA=i(g, "EqualEqual", p["Size"], 1)),
                  bPickA=i(g, "EqualEqual", p["Size"], 0))
    push(g, "MRR", radius)
    push(g, "MRVX", d(g, "Multiply", g.op("Cos", A=p["Angle"]), p["Speed"]))
    push(g, "MRVY", d(g, "Multiply", g.op("Sin", A=p["Angle"]), p["Speed"]))
    push(g, "MRSpin", d(g, "Multiply", spin, 6.0))

    def speed_of(h, size_index):
        if isinstance(size_index, int):
            base = C["speeds"][size_index]
            return d(h, "Multiply", base, d(h, "Add", 1.0, d(h, "Multiply", C["waveSpeedUp"], real(h, i(h, "Subtract", h.get("MWave"), 1)))))
        base = h.op("SelectFloat", A=C["speeds"][0], B=h.op("SelectFloat", A=C["speeds"][1], B=C["speeds"][2], bPickA=i(h, "EqualEqual", size_index, 1)),
                    bPickA=i(h, "EqualEqual", size_index, 0))
        return d(h, "Multiply", base, d(h, "Add", 1.0, d(h, "Multiply", C["waveSpeedUp"], real(h, i(h, "Subtract", h.get("MWave"), 1)))))

    g, _ = pp.function(bp, "MNextWave")
    g.set("MWave", i(g, "Add", g.get("MWave"), 1))
    n = i(g, "Add", C["waveStart"] - 1, g.get("MWave"))
    speed = local_value(g, "Speed", pp.REAL, speed_of(g, 0))
    k, done = g.count(1, n)
    x = rnd(g, "PX")
    y = rnd(g, "PY")
    local(g, "X", pp.REAL, "0")
    local(g, "Y", pp.REAL, "0")
    lset(g, "X", d(g, "Multiply", x, W))
    lset(g, "Y", d(g, "Multiply", y, H))
    t, retried = g.count(1, 19)
    g.branch(near(g, lget(g, "X"), lget(g, "Y"), g.get("MSX"), g.get("MSY"), float(C["spawnClearance"])))
    lset(g, "X", d(g, "Multiply", g.pure(me + "MRandom", result="Value"), W))
    lset(g, "Y", d(g, "Multiply", g.pure(me + "MRandom", result="Value"), H))
    after = g.fork(retried, g.y + 500)
    angle = rnd(after, "Angle")
    after.run(me + "MAddRock", Size=0, X=lget(after, "X"), Y=lget(after, "Y"), Angle=d(after, "Multiply", angle, 6.283185307179586), Speed=speed)

    g, p = pp.function(bp, "MSplit", [("Index", pp.INT)])
    size = local_value(g, "Size", pp.INT, g.item(g.get("MRSize"), p["Index"]))
    rx = local_value(g, "RX", pp.REAL, g.item(g.get("MRX"), p["Index"]))
    ry = local_value(g, "RY", pp.REAL, g.item(g.get("MRY"), p["Index"]))
    heading = local_value(g, "Heading", pp.REAL, g.op("Atan2", Y=g.item(g.get("MRVY"), p["Index"]), X=g.item(g.get("MRVX"), p["Index"])))
    for k in ROCKS + ("MRSize",):
        g.run(A + "Array_Remove", TargetArray=g.get(k), IndexToRemove=p["Index"])
    points = g.op("SelectInt", A=C["points"][0], B=g.op("SelectInt", A=C["points"][1], B=C["points"][2], bPickA=i(g, "EqualEqual", size, 1)),
                  bPickA=i(g, "EqualEqual", size, 0))
    g.set("MScore", i(g, "Add", g.get("MScore"), points))
    g.set("MHits", i(g, "Add", g.get("MHits"), 1))
    g.branch(i(g, "Less", i(g, "Add", size, 1), len(C["sizes"])))
    smaller = local_value(g, "Smaller", pp.INT, i(g, "Add", size, 1))
    fast = local_value(g, "Fast", pp.REAL, speed_of(g, smaller))
    for s in (-1, 1):
        g.run(me + "MAddRock", Size=smaller, X=rx, Y=ry, Angle=d(g, "Add", heading, s * C["splitSpread"]), Speed=fast)

    g, _ = pp.function(bp, "MFire", [], [("Fired", pp.BOOL)])
    no = g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("MAlive"), B=i(g, "Less", g.pure(A + "Array_Length", TargetArray=g.get("MBX")), C["maxBullets"])),
                       B=d(g, "LessEqual", g.get("MCooldown"), 0.0)))
    g.set("MCooldown", C["fireMs"] / 1000)
    cos, sin = g.op("Cos", A=g.get("MSA")), g.op("Sin", A=g.get("MSA"))
    push(g, "MBX", d(g, "Add", g.get("MSX"), d(g, "Multiply", cos, C["shipRadius"])))
    push(g, "MBY", d(g, "Add", g.get("MSY"), d(g, "Multiply", sin, C["shipRadius"])))
    push(g, "MBVX", d(g, "Add", g.get("MSVX"), d(g, "Multiply", cos, C["bulletSpeed"])))
    push(g, "MBVY", d(g, "Add", g.get("MSVY"), d(g, "Multiply", sin, C["bulletSpeed"])))
    push(g, "MBLife", C["bulletLife"])
    g.ret(Fired=True)
    g.fork(no, g.y + 400).ret(Fired=False)

    g, p = pp.function(bp, "MTick", [("Dt", pp.REAL)])
    dt = p["Dt"]
    g.set("MMs", d(g, "Add", g.get("MMs"), d(g, "Multiply", dt, 1000.0)))
    g.set("MCooldown", g.op("FMax", A=0.0, B=d(g, "Subtract", g.get("MCooldown"), dt)))
    # the ship: turn, thrust, drag, the speed limit, wrap, fire; or the respawn in the middle once it is clear
    h = side(g)
    dead = h.branch(h.get("MAlive"))
    turn = d(h, "Subtract", h.op("SelectFloat", A=1.0, B=0.0, bPickA=h.get("MRight")), h.op("SelectFloat", A=1.0, B=0.0, bPickA=h.get("MLeft")))
    h.set("MSA", d(h, "Add", h.get("MSA"), d(h, "Multiply", d(h, "Multiply", turn, C["turn"]), dt)))
    coast = h.branch(h.get("MThrust"))
    h.set("MSVX", d(h, "Add", h.get("MSVX"), d(h, "Multiply", d(h, "Multiply", h.op("Cos", A=h.get("MSA")), C["thrust"]), dt)))
    h.set("MSVY", d(h, "Add", h.get("MSVY"), d(h, "Multiply", d(h, "Multiply", h.op("Sin", A=h.get("MSA")), C["thrust"]), dt)))
    merge(h, coast)
    drag = local_value(h, "Drag", pp.REAL, h.op("FMax", A=0.0, B=d(h, "Subtract", 1.0, d(h, "Multiply", C["drag"], dt))))
    h.set("MSVX", d(h, "Multiply", h.get("MSVX"), drag))
    h.set("MSVY", d(h, "Multiply", h.get("MSVY"), drag))
    v = local_value(h, "V", pp.REAL, h.op("Sqrt", A=d(h, "Add", d(h, "Multiply", h.get("MSVX"), h.get("MSVX")), d(h, "Multiply", h.get("MSVY"), h.get("MSVY")))))
    slow = h.branch(d(h, "Greater", v, C["maxSpeed"]))
    h.set("MSVX", d(h, "Multiply", h.get("MSVX"), d(h, "Divide", C["maxSpeed"], v)))
    h.set("MSVY", d(h, "Multiply", h.get("MSVY"), d(h, "Divide", C["maxSpeed"], v)))
    merge(h, slow)
    h.set("MSX", wrap(h, d(h, "Add", h.get("MSX"), d(h, "Multiply", h.get("MSVX"), dt)), W))
    h.set("MSY", wrap(h, d(h, "Add", h.get("MSY"), d(h, "Multiply", h.get("MSVY"), dt)), H))
    h.branch(h.get("MFireHeld"))
    h.node_of(me + "MFire")
    r = h.fork(dead, h.y + 900)
    r.branch(d(r, "GreaterEqual", d(r, "Subtract", r.get("MMs"), r.get("MDeadAt")), float(C["respawnMs"])))
    local(r, "Blocked", pp.BOOL, "false")
    rock, ri, rdone = r.loop(r.get("MRX"))
    r.branch(near(r, rock, r.item(r.get("MRY"), ri), W / 2, H / 2, d(r, "Add", r.item(r.get("MRR"), ri), C["spawnClearance"] / 3)))
    lset(r, "Blocked", True)
    rr = r.fork(rdone, r.y + 400)
    rr.branch(rr.op("Not_PreBool", A=lget(rr, "Blocked")))
    rr.run(me + "MNewShip", Ms=rr.get("MMs"))
    # bullets and meteors move
    h = side(g)
    b, bi, bdone = h.loop(h.get("MBX"))
    put(h, "MBX", bi, wrap(h, d(h, "Add", b, d(h, "Multiply", h.item(h.get("MBVX"), bi), dt)), W))
    put(h, "MBY", bi, wrap(h, d(h, "Add", h.item(h.get("MBY"), bi), d(h, "Multiply", h.item(h.get("MBVY"), bi), dt)), H))
    put(h, "MBLife", bi, d(h, "Subtract", h.item(h.get("MBLife"), bi), dt))
    h2 = h.fork(bdone, h.y + 400)
    x, xi, _ = h2.loop(h2.get("MRX"))
    put(h2, "MRX", xi, wrap(h2, d(h2, "Add", x, d(h2, "Multiply", h2.item(h2.get("MRVX"), xi), dt)), W))
    put(h2, "MRY", xi, wrap(h2, d(h2, "Add", h2.item(h2.get("MRY"), xi), d(h2, "Multiply", h2.item(h2.get("MRVY"), xi), dt)), H))
    # bullet hits: the first meteor within its radius splits
    h = side(g)
    count = local_value(h, "Shots", pp.INT, h.pure(A + "Array_Length", TargetArray=h.get("MBX")))
    j, jdone = h.count(0, i(h, "Subtract", count, 1))
    h.branch(d(h, "Greater", h.item(h.get("MBLife"), j), 0.0))
    local(h, "Hit", pp.INT, "-1")
    lset(h, "Hit", -1)
    rock, ri, rdone = h.loop(h.get("MRX"))
    h.branch(h.op("BooleanAND", A=i(h, "EqualEqual", lget(h, "Hit"), -1),
                  B=near(h, h.item(h.get("MBX"), j), h.item(h.get("MBY"), j), rock, h.item(h.get("MRY"), ri), h.item(h.get("MRR"), ri))))
    lset(h, "Hit", ri)
    hh = h.fork(rdone, h.y + 400)
    hh.branch(i(hh, "GreaterEqual", lget(hh, "Hit"), 0))
    put(hh, "MBLife", j, 0.0)
    hh.run(me + "MSplit", Index=lget(hh, "Hit"))
    # spent bullets go (from the back, so the order stays)
    h = side(g)
    last = local_value(h, "Last", pp.INT, i(h, "Subtract", h.pure(A + "Array_Length", TargetArray=h.get("MBX")), 1))
    k, _ = h.count(0, last)
    back = local_value(h, "Back", pp.INT, i(h, "Subtract", last, k))
    h.branch(d(h, "LessEqual", h.item(h.get("MBLife"), back), 0.0))
    for name in BULLETS:
        h.run(A + "Array_Remove", TargetArray=h.get(name), IndexToRemove=back)
    # the ship hit by a meteor (once it can be hit)
    h = side(g)
    h.branch(h.op("BooleanAND", A=h.get("MAlive"), B=d(h, "GreaterEqual", h.get("MMs"), h.get("MSafeUntil"))))
    local(h, "Struck", pp.INT, "-1")
    lset(h, "Struck", -1)
    rock, ri, rdone = h.loop(h.get("MRX"))
    h.branch(h.op("BooleanAND", A=i(h, "EqualEqual", lget(h, "Struck"), -1),
                  B=near(h, h.get("MSX"), h.get("MSY"), rock, h.item(h.get("MRY"), ri), d(h, "Add", h.item(h.get("MRR"), ri), C["shipRadius"] * .8))))
    lset(h, "Struck", ri)
    hh = h.fork(rdone, h.y + 400)
    hh.branch(i(hh, "GreaterEqual", lget(hh, "Struck"), 0))
    hh.run(me + "MSplit", Index=lget(hh, "Struck"))
    hh.set("MAlive", False)
    hh.set("MDeadAt", hh.get("MMs"))
    hh.set("MLives", i(hh, "Subtract", hh.get("MLives"), 1))
    hh.branch(i(hh, "LessEqual", hh.get("MLives"), 0))
    hh.set("MRunning", False)
    hh.set("MOver", True)
    # a cleared field: the next wave
    g.branch(g.op("BooleanAND", A=g.get("MRunning"), B=i(g, "EqualEqual", g.pure(A + "Array_Length", TargetArray=g.get("MRX")), 0)))
    g.run(me + "MNextWave")

    # step(ms): the fixed ticks the frame's time covers (at most catchUp)
    g, p = pp.function(bp, "MStep", [("Seconds", pp.REAL)])
    g.branch(g.get("MRunning"))
    g.set("MAcc", d(g, "Add", g.get("MAcc"), g.op("FMin", A=p["Seconds"], B=C["catchUp"])))
    _, done = g.count(1, int(C["catchUp"] / C["step"]) + 2)
    g.branch(g.op("BooleanAND", A=g.get("MRunning"), B=d(g, "GreaterEqual", g.get("MAcc"), C["step"])))
    g.set("MAcc", d(g, "Subtract", g.get("MAcc"), C["step"]))
    g.run(me + "MTick", Dt=C["step"])

    g, _ = pp.function(bp, "MStart")
    g.run(me + "MReset")
    g.set("MRunning", True)
    g.run(me + "MNextWave")


def draw(bp, c, me, w, h, text, rectangle, color, top_list):
    """drawMeteors on the computer's canvas (MDraw(Canvas)); `top_list(g, canvas, x, y, w, h)` draws the best rounds."""
    from build_network_peers import local_value
    C = c["meteors"]
    T = c["texts"]
    g, p = pp.function(bp, "MDraw", [("Canvas", pp.BP.get_object_reference_type(pp.u.Canvas))])
    canvas = p["Canvas"]
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=canvas))  # #2724: no canvas, no drawing
    rectangle(g, canvas, 0, 0, w, h, color(0x05070F))
    scale = min(w / C["width"], h / C["height"])
    ox, oy = (w - C["width"] * scale) / 2, (h - C["height"] * scale) / 2

    def at(hh, x, y):
        return hh.op("MakeVector2D", X=d(hh, "Add", ox, d(hh, "Multiply", x, scale)), Y=d(hh, "Add", oy, d(hh, "Multiply", y, scale)))

    def line(hh, a, b, shade, thick=1.6):
        hh.run(CANVAS + "K2_DrawLine", canvas, ScreenPositionA=a, ScreenPositionB=b, Thickness=thick, RenderColor=shade)

    border = color(0x26334A)
    corners = [(0, 0), (C["width"], 0), (C["width"], C["height"]), (0, C["height"])]
    for k in range(4):
        (x0, y0), (x1, y1) = corners[k], corners[(k + 1) % 4]
        line(g, f"(X={ox + x0 * scale},Y={oy + y0 * scale})", f"(X={ox + x1 * scale},Y={oy + y1 * scale})", border)
    # meteors: a nine-point outline each
    hh = side(g)
    rx, ri, _ = hh.loop(hh.get("MRX"))
    ry, rr, spin = hh.item(hh.get("MRY"), ri), hh.item(hh.get("MRR"), ri), hh.item(hh.get("MRSpin"), ri)
    rock = color(0xC9B9A0)

    def corner(q, k):
        a = d(q, "Add", k / 9 * 6.283185307179586, spin)
        radius = d(q, "Multiply", rr, d(q, "Add", .78, d(q, "Multiply", .22, q.op("Abs", A=q.op("Sin", A=d(q, "Add", k * 1.7, spin))))))
        return at(q, d(q, "Add", rx, d(q, "Multiply", q.op("Cos", A=a), radius)), d(q, "Add", ry, d(q, "Multiply", q.op("Sin", A=a), radius)))
    for k in range(9):
        line(hh, corner(hh, k), corner(hh, (k + 1) % 9), rock)
    # bullets
    hh = side(g)
    bx, bi, _ = hh.loop(hh.get("MBX"))
    hh.run(CANVAS + "K2_DrawTexture", canvas, ScreenPosition=at(hh, d(hh, "Subtract", bx, .09), d(hh, "Subtract", hh.item(hh.get("MBY"), bi), .09)),
           ScreenSize=f"(X={.18 * scale},Y={.18 * scale})", RenderColor=color(0xFFE28A))
    # the ship (blinking while it cannot be hit) and its flame
    hh = side(g)
    blink = hh.op("BooleanAND", A=d(hh, "Less", hh.get("MMs"), hh.get("MSafeUntil")),
                  B=i(hh, "EqualEqual", i(hh, "Percent", hh.op("FFloor", A=d(hh, "Divide", hh.get("MMs"), 120.0)), 2), 1))
    hh.branch(hh.op("BooleanAND", A=hh.get("MAlive"), B=hh.op("Not_PreBool", A=blink)))
    R = C["shipRadius"]

    def pt(q, a, r):
        ang = d(q, "Add", q.get("MSA"), a)
        return at(q, d(q, "Add", q.get("MSX"), d(q, "Multiply", q.op("Cos", A=ang), r)), d(q, "Add", q.get("MSY"), d(q, "Multiply", q.op("Sin", A=ang), r)))
    hull = [(0, R * 1.3), (2.5, R), (3.141592653589793, R * .45), (-2.5, R)]
    for k in range(4):
        line(hh, pt(hh, *hull[k]), pt(hh, *hull[(k + 1) % 4]), hh.get("Accent"))  # (#2693: the station's theme)
    flame = hh.op("BooleanAND", A=hh.op("BooleanAND", A=hh.get("MThrust"), B=hh.get("MRunning")),
                  B=i(hh, "EqualEqual", i(hh, "Percent", hh.op("FFloor", A=d(hh, "Divide", hh.get("MMs"), 60.0)), 2), 1))
    hh.branch(flame)
    fire = color(0xFFA65A)
    line(hh, pt(hh, 2.8, R * .7), pt(hh, 3.141592653589793, R * 1.3), fire)
    line(hh, pt(hh, 3.141592653589793, R * 1.3), pt(hh, -2.8, R * .7), fire)
    # score, wave and lives
    hh = side(g)
    text(hh, canvas, hh.pure(S + "Conv_IntToString", InInt=hh.get("MScore")), round(w * .03), round(h * .03), 2.6)
    lives = hh.pure(S + "Left", SourceString="▲▲▲▲▲▲", Count=hh.op("Max", A=0, B=hh.get("MLives")))
    wave = hh.pure(S + "Concat_StrStr", A=hh.pure(S + "Concat_StrStr", A=T["wave"], B=hh.pure(S + "Conv_IntToString", InInt=hh.op("Max", A=1, B=hh.get("MWave")))),
                   B=hh.pure(S + "Concat_StrStr", A=" · ", B=lives))
    text(hh, canvas, wave, round(w * .72), round(h * .035), 2.0)
    # #2695: another player's game: whose it is (as Klossar's sidebar)
    hh = side(g)
    hh.branch(hh.get("Watching"))
    text(hh, canvas, hh.pure(S + "Concat_StrStr", A=hh.get("RoomName"), B=" spelar"), round(w * .03), round(h * .9), 1.6, 0x9FB0C8)
    # the start / game-over card with the profile's best rounds (overlay)
    g.branch(g.op("Not_PreBool", A=g.get("MRunning")))
    rectangle(g, canvas, 0, 0, w, h, "(R=0.002,G=0.003,B=0.006,A=0.72)")
    text(g, canvas, "METEORITER", round(w * .06), round(h * .13), 3.0, g.get("Accent"))
    over = g.get("MOver")
    first = g.op("SelectString", A=g.pure(S + "Concat_StrStr", A=g.pure(S + "Concat_StrStr", A=T["over"], B=g.pure(S + "Conv_IntToString", InInt=g.get("MScore"))), B=T["points"]),
                 B=T["start"], bPickA=over)
    second = g.op("SelectString", A=T["again"], B=T["meteorsHint"], bPickA=over)
    text(g, canvas, first, round(w * .06), round(h * .36), 1.8)
    text(g, canvas, second, round(w * .06), round(h * .47), 1.8)
    import pad_input
    text(g, canvas, pad_input.words(g, me, "2 · Klossar   E · lämna", "Styrkors höger · Klossar   X · lämna"), round(w * .06), round(h * .62), 1.4, 0x9FB0C8)
    top_list(g, canvas, round(w * .58), round(h * .08), round(w * .38), round(h * .84))
