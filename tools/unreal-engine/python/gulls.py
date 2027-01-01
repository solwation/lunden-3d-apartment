"""The web's gulls in the derived site level (#2945, part of #2663): the circling flock and the low gulls that land.

The web draws ten gulls in the GPU (src/birds.js vert): each circles the flock's centre (BIRDS.center) on its own seeded radius,
height and speed, bobbing, banking and gliding now and then; three high ones circle far above and hide behind the cloud deck. The
seven low ones land now and then (src/birdflock.js GullRoost): from where the circle is when a cycle starts they glide down to a
roof ridge or a river bank spot (gullSpots), stand there with folded wings turning their heads, and rise back into the circle.
All of it is a pure function of the page's clock, so gull-day.mjs (export-small-birds.js) exports the seeds and every landing cycle
of one day (measurements.json site.smallBirds.gulls), and BP_LundenGull evaluates the same formulas at BP_LundenSky.Hour x 3600:
every Windows player, and one who joins later, sees each gull at the same place. A standing gull flies up when the eye comes
within the web's flush distance (GullRoost.flush: away from it, back into the circle over BIRD_LIFE.gull.takeoff s), locally, as on
the web. The bird is the web's gull model (src/birdmodel.js, every feather) with M_LundenSmallBird (small_birds.py), its wing flapping with
the circle's glide gate or the landing's flap. Shown as the web's Birds.update: BIRDS.day daylight, below BIRDS.rain, no snow, the
eye within BIRDS.far of the centre; the high ones only under a clear sky (SKYLAYER.cloudy). Logs LUNDEN_GULLS_OK.
Deviations: no fade in or out (they appear and go at once); the near/far model switch (GULL_SURFACE.lodNear) is not ported, the
near model is drawn at every distance. The calls and the alarm: bird_calls.py (#2345).
"""

import math

import unreal as u

import player_parts as pp
import river_material
import snow_cover
from river_ducks import join

ARRAY = "KismetArrayLibrary:"
NAME = "BP_LundenGull"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
ACTOR = u.BlueprintEditorLibrary.get_object_reference_type(u.Actor.static_class())
BODY = u.BlueprintEditorLibrary.get_object_reference_type(u.StaticMeshComponent.static_class())
DAYLIGHT, RAIN = 0.3, 0.1  # BIRDS.day, BIRDS.rain (small_birds.py)
R, V, I, B = pp.REAL, pp.VEC, pp.INT, pp.BOOL
VARS = {
    "Sky": ACTOR, "Bird": ACTOR, "Body": BODY, "Index": I, "Centre": V, "A0": R, "Radius": R, "Alt": R, "W": R, "Phase": R, "High": B,
    "Times": pp.array(R), "Lands": pp.array(R), "Ups": pp.array(R), "Ends": pp.array(R), "Froms": pp.array(V), "Spots": pp.array(V),
    "Yaws": pp.array(R), "Clock": R, "Lo": I, "Hi": I, "Mid": I, "Hit": B, "Key": I,
    "BobHz": R, "BobCm": R, "SeedPhase": R, "BankBase": R, "BankSway": R, "BankRate": R, "GlideRate": R, "Gate0": R, "Gate1": R,
    "Takeoff": R, "FlushCm": R, "FlushUpCm": R, "Cloudy": R, "FarCm": R,
    "FlushK": I, "FlushAt": R, "FlushFrom": V, "FlushYaw": R, "Flushing": B, "Flushes": I,
    "Pos": V, "Yaw": R, "Pitch": R, "Bank": R, "Flap": R, "Fold": R, "Standing": B, "InCycle": B, "Circ": V, "CircYaw": R,
    "CircBank": R, "Glide": R, "U": R, "Shown": B, "Visible": B, "Updates": I,
}


def smooth(g, u_pin):
    """birdflock.js smooth: u clamped to 0..1, u^2 (3 - 2u)."""
    k = g.op("FClamp", Value=u_pin, Min=0.0, Max=1.0)
    return g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=k, B=k),
                B=g.op("Subtract_DoubleDouble", A=3.0, B=g.op("Multiply_DoubleDouble", A=2.0, B=k)))


def xyz(g, v):
    br = g.node_of("KismetMathLibrary:BreakVector", InVec=v)
    return pp.out(br, "X"), pp.out(br, "Y"), pp.out(br, "Z")


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def toward(g, a, b, k):
    """a + (b - a) k."""
    return add(g, a, mul(g, sub(g, b, a), k))


def functions(bp, me):
    # Circle(T): birds.js vert's circling pose (web x/z -> Unreal X/Y, y -> Z), its heading, bank and the glide gate of the flap
    g, p = pp.function(bp, "Circle", [("T", R)])
    t = p["T"]
    ph = add(g, g.get("A0"), mul(g, t, g.get("W")))
    s = g.op("SignOfFloat", A=g.get("W"))
    cx, cy, _ = xyz(g, g.get("Centre"))
    bob = mul(g, g.op("Sin", A=add(g, mul(g, t, g.get("BobHz")), mul(g, g.get("A0"), g.get("SeedPhase")))), g.get("BobCm"))
    g.set("Circ", g.op("MakeVector", X=add(g, cx, mul(g, g.op("Cos", A=ph), g.get("Radius"))),
                       Y=add(g, cy, mul(g, g.op("Sin", A=ph), g.get("Radius"))), Z=add(g, g.get("Alt"), bob)))
    g.set("CircYaw", g.op("Atan2", Y=mul(g, mul(g, g.op("Sin", A=ph), -1.0), s), X=mul(g, g.op("Cos", A=ph), s)))
    g.set("CircBank", add(g, mul(g, mul(g, s, -1.0), g.get("BankBase")),
                          mul(g, g.op("Sin", A=add(g, mul(g, t, g.get("BankRate")), g.get("A0"))), g.get("BankSway"))))
    gate = g.op("Divide_DoubleDouble", A=sub(g, g.op("Sin", A=add(g, mul(g, t, g.get("GlideRate")), g.get("Phase"))), g.get("Gate0")),
                B=sub(g, g.get("Gate1"), g.get("Gate0")))
    g.set("Glide", smooth(g, gate))

    # Rise(From, T0, T1, T, HasYaw, GivenYaw): GullRoost.rise, from a spot back into the turning circle (Circ at T)
    g, p = pp.function(bp, "Rise", [("From", V), ("T0", R), ("T1", R), ("T", R), ("HasYaw", B), ("GivenYaw", R)])
    g.set("U", g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=sub(g, p["T"], p["T0"]), B=g.op("FMax", A=sub(g, p["T1"], p["T0"]), B=0.001)),
                    Min=0.0, Max=1.0))
    e = smooth(g, g.get("U"))
    ey = mul(g, g.get("U"), g.get("U"))
    fx, fy, fz = xyz(g, p["From"])
    ox, oy, oz = xyz(g, g.get("Circ"))
    hop = mul(g, mul(g, g.op("FMin", A=mul(g, g.get("U"), 6.0), B=1.0), 150.0), sub(g, 1.0, g.get("U")))
    g.set("Pos", g.op("MakeVector", X=toward(g, fx, ox, e), Y=toward(g, fy, oy, e), Z=add(g, toward(g, fz, oz, ey), hop)))
    g.set("Yaw", g.op("SelectFloat", A=p["GivenYaw"], B=g.op("Atan2", Y=sub(g, ox, fx), X=sub(g, oy, fy)), bPickA=p["HasYaw"]))
    g.set("Flap", 1.0)
    g.set("Fold", 0.0)
    g.set("Bank", 0.0)
    g.set("Pitch", mul(g, -0.2, sub(g, 1.0, g.get("U"))))

    # Orient() -> Rot: birds.js vert's yaw, then tip by pitch and roll by bank in the bird's frame (small-birds-day.mjs birdRotator):
    # the bill (local +Y of the imported model) and up (local +Z) as world vectors, MakeRotFromYZ
    g, _ = pp.function(bp, "Orient", outputs=[("Rot", pp.ROT)])
    sy, cy_ = g.op("Sin", A=g.get("Yaw")), g.op("Cos", A=g.get("Yaw"))
    sp, cp = g.op("Sin", A=g.get("Pitch")), g.op("Cos", A=g.get("Pitch"))
    sb, cb = g.op("Sin", A=g.get("Bank")), g.op("Cos", A=g.get("Bank"))

    def world(l0, l1, l2):  # r * l0 + up * l1 + f * l2 with r = (-cos y, 0, sin y), f = (sin y, 0, cos y); web (x, y, z) -> Unreal (x, z, y)
        return g.op("MakeVector", X=add(g, mul(g, mul(g, cy_, -1.0), l0), mul(g, sy, l2)), Y=add(g, mul(g, sy, l0), mul(g, cy_, l2)), Z=l1)
    bill = world(mul(g, sp, sb), mul(g, mul(g, sp, -1.0), cb), cp)
    up = world(mul(g, mul(g, cp, -1.0), sb), mul(g, cp, cb), sp)
    g.ret(Rot=g.op("MakeRotFromYZ", Y=bill, Z=up))


def advance(bp, me, sky_class):
    from small_birds import flock_clock, eye
    g, _ = pp.function(bp, "Advance")
    weather = river_material.WEATHER + "." + river_material.WEATHER.rsplit("/", 1)[1]
    scalar = lambda name: g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=weather, ParameterName=name)  # noqa: E731
    snow = g.pure("KismetMaterialLibrary:GetScalarParameterValue",
                  Collection=snow_cover.COLLECTION + "." + snow_cover.COLLECTION.rsplit("/", 1)[1], ParameterName="SnowLies")
    manager, at = eye(g)
    fair = g.op("BooleanAND", A=g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=scalar("Daylight"), B=DAYLIGHT),
                                                    B=g.op("Less_DoubleDouble", A=scalar("Rain"), B=RAIN)),
                B=g.op("Less_DoubleDouble", A=snow, B=0.5))
    sky = g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("High")), B=g.op("LessEqual_DoubleDouble", A=scalar("Overcast"), B=g.get("Cloudy")))
    near = g.op("Less_DoubleDouble", A=g.op("Vector_Distance2D", V1=at, V2=g.get("Centre")), B=g.get("FarCm"))
    g.set("Shown", g.op("BooleanAND", A=g.op("BooleanAND", A=fair, B=sky),
                        B=g.op("BooleanAND", A=near, B=g.pure("KismetSystemLibrary:IsValid", Object=manager))))
    toggle = g.fork(g.branch(g.op("EqualEqual_BoolBool", A=g.get("Shown"), B=g.get("Visible"))), 500)
    toggle.set("Visible", toggle.get("Shown"))
    toggle.run("Actor:SetActorHiddenInGame", toggle.get("Bird"), bNewHidden=toggle.op("Not_PreBool", A=toggle.get("Visible")))
    join(g, g.exec, toggle.exec)
    g.branch(g.get("Visible"))
    flock_clock(g, sky_class, 0.0, 86400.0)
    t = g.get("Clock")
    g.run(me + "Circle", T=t)
    g.set("Pos", g.get("Circ"))
    g.set("Yaw", g.get("CircYaw"))
    g.set("Bank", g.get("CircBank"))
    g.set("Pitch", 0.0)
    g.set("Flap", g.get("Glide"))
    g.set("Fold", 0.0)
    g.set("Standing", False)
    g.set("InCycle", False)
    # a flushed take-off runs from where it stood back into the circle (GullRoost.pose: g.from)
    calm = g.branch(g.get("Flushing"))
    late = g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=t, B=g.get("FlushAt")),
                         B=g.op("Less_DoubleDouble", A=t, B=add(g, g.get("FlushAt"), g.get("Takeoff")))))
    g.run(me + "Rise", From=g.get("FlushFrom"), T0=g.get("FlushAt"), T1=add(g, g.get("FlushAt"), g.get("Takeoff")), T=t, HasYaw=True,
          GivenYaw=g.get("FlushYaw"))
    flown = g.exec
    over = g.fork(late, 300)
    over.set("Flushing", False)
    c = g.fork(None, 700)
    join(c, calm, over.exec)
    # the landing cycle at T (GullRoost.cycle; FindKey: the last cycle started)
    circling = [c.branch(c.op("Greater_IntInt", A=c.pure(ARRAY + "Array_Length", TargetArray=c.get("Times")), B=0))]
    c.run(me + "FindKey")
    key = c.get("Key")
    circling.append(c.branch(c.op("GreaterEqual_DoubleDouble", A=t, B=c.item(c.get("Times"), key))))
    circling.append(c.branch(c.op("Less_DoubleDouble", A=t, B=c.item(c.get("Ends"), key))))
    circling.append(c.branch(c.op("NotEqual_IntInt", A=key, B=c.get("FlushK"))))
    c.set("InCycle", True)
    land, upt = c.item(c.get("Lands"), key), c.item(c.get("Ups"), key)
    spot = c.item(c.get("Spots"), key)
    gliding = c.branch(c.op("Less_DoubleDouble", A=t, B=land))
    # the glide down from the circle point at t0, eased; flaps only at the end (the flare)
    t0 = c.item(c.get("Times"), key)
    c.set("U", c.op("FClamp", Value=c.op("Divide_DoubleDouble", A=sub(c, t, t0), B=c.op("FMax", A=sub(c, land, t0), B=0.001)), Min=0.0, Max=1.0))
    e = smooth(c, c.get("U"))
    ey = sub(c, 1.0, mul(c, sub(c, 1.0, c.get("U")), sub(c, 1.0, c.get("U"))))
    fx, fy, fz = xyz(c, c.item(c.get("Froms"), key))
    sx, sy_, sz = xyz(c, spot)
    c.set("Pos", c.op("MakeVector", X=toward(c, fx, sx, e), Y=toward(c, fy, sy_, e), Z=toward(c, fz, sz, ey)))
    c.set("Yaw", c.item(c.get("Yaws"), key))
    flare = c.op("Greater_DoubleDouble", A=c.get("U"), B=0.85)
    c.set("Flap", c.op("SelectFloat", A=1.0, B=0.0, bPickA=flare))
    c.set("Bank", mul(c, mul(c, 0.25, c.op("Sin", A=mul(c, c.get("U"), 2 * math.pi))), sub(c, 1.0, c.get("U"))))
    c.set("Pitch", c.op("SelectFloat", A=-0.35, B=0.05, bPickA=flare))
    glided = c.exec
    s = c.fork(gliding, 1000)
    rising = s.branch(s.op("Less_DoubleDouble", A=t, B=s.item(s.get("Ups"), s.get("Key"))))
    # standing: wings folded, now and then turning its head side to side (the whole bird, small)
    s.set("Pos", s.item(s.get("Spots"), s.get("Key")))
    s.set("Yaw", add(s, s.item(s.get("Yaws"), s.get("Key")),
                     mul(s, 0.35, s.op("Sin", A=add(s, mul(s, sub(s, t, s.item(s.get("Lands"), s.get("Key"))), 0.4),
                                                       s.op("Conv_IntToDouble", InInt=s.get("Index")))))))
    s.set("Flap", 0.0)
    s.set("Fold", 1.0)
    s.set("Bank", 0.0)
    s.set("Pitch", 0.0)
    s.set("Standing", True)
    stood = s.exec
    r = s.fork(rising, 1300)
    r.run(me + "Rise", From=r.item(r.get("Spots"), r.get("Key")), T0=r.item(r.get("Ups"), r.get("Key")),
          T1=r.item(r.get("Ends"), r.get("Key")), T=t, HasYaw=False, GivenYaw=0.0)
    # GullRoost.flush: a gull from 1.5 s before touchdown until its take-off, the eye within the flush reach: up and away from it
    f = c.fork(None, 1600)
    join(f, glided, stood, r.exec)
    calm2 = [f.branch(f.op("GreaterEqual_DoubleDouble", A=t, B=sub(f, f.item(f.get("Lands"), f.get("Key")), 1.5))),
             f.branch(f.op("Less_DoubleDouble", A=t, B=f.item(f.get("Ups"), f.get("Key"))))]
    _, eye_at = eye(f)
    px, py, pz = xyz(f, f.get("Pos"))
    ex, ey2, ez = xyz(f, eye_at)
    calm2.append(f.branch(f.op("Less_DoubleDouble", A=f.op("Vector_Distance2D", V1=eye_at, V2=f.get("Pos")), B=f.get("FlushCm"))))
    calm2.append(f.branch(f.op("Less_DoubleDouble", A=f.op("Abs", A=sub(f, ez, pz)), B=f.get("FlushUpCm"))))
    f.set("FlushK", f.get("Key"))
    f.set("FlushAt", t)
    f.set("FlushFrom", f.get("Pos"))
    f.set("FlushYaw", f.op("Atan2", Y=sub(f, px, ex), X=sub(f, py, ey2)))
    f.set("Flushing", True)
    f.set("Flushes", f.op("Add_IntInt", A=f.get("Flushes"), B=1))
    # place the bird
    pl = c.fork(None, 1900)
    join(pl, flown, f.exec, *circling, *calm2)
    rot = pp.out(pl.run(me + "Orient"), "Rot")
    pl.run("Actor:K2_SetActorLocationAndRotation", pl.get("Bird"), NewLocation=pl.get("Pos"), NewRotation=rot, bSweep=False, bTeleport=True)
    pl.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", pl.get("Body"), DataIndex=0, Value=pl.get("Flap"))
    pl.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", pl.get("Body"), DataIndex=1, Value=pl.get("Fold"))
    pl.set("Updates", pl.op("Add_IntInt", A=pl.get("Updates"), B=1))


def graph(bp, me, sky_class):
    functions(bp, me)
    advance(bp, me, sky_class)


def build(spec, folder, spawner, mesh, controller, sky_class):
    """One BP_LundenGull and one gull mesh actor per web gull. `controller` is small_birds.controller.
    Returns (the class, the gulls' day actors) for bird_calls.py (#2345)."""
    if not spec:
        return None, []
    cls = controller(folder, NAME, VARS, graph, sky_class)
    size = float(spec["sizeCm"]) / 100.0
    cycles, days = 0, []
    for i, row in enumerate(spec["gulls"]):
        body_actor = spawner.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*spec["centreCm"]), u.Rotator())
        body_actor.set_actor_label(f"Gull {i}")
        body_actor.tags = [u.Name("gulls:bird"), u.Name(f"gull:{i}")]
        body_actor.set_actor_scale3d(u.Vector(size, size, size))
        body_actor.set_actor_hidden_in_game(True)
        body = body_actor.static_mesh_component
        body.set_mobility(u.ComponentMobility.MOVABLE)
        body.set_static_mesh(mesh)
        body.set_collision_profile_name("NoCollision")
        body.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        body.set_editor_property("cast_shadow", True)
        body.set_custom_primitive_data_float(0, 0.0)
        body.set_custom_primitive_data_float(1, 0.0)
        body.set_custom_primitive_data_float(2, float(row["phase"]))  # birds.js aSeed2.x: the wingbeat's phase
        body.set_custom_primitive_data_float(3, float(spec["flapHz"]))  # BIRDS.flap (BIRD_LIFE.gull.flapHz while landing: the same)
        body.set_custom_primitive_data_float(4, 1.0)  # the gulls' full far enlargement (birds.js writePose(..., 1))
        cy = row["cycles"]
        day = spawner.spawn_actor_from_class(cls, u.Vector(*spec["centreCm"]), u.Rotator())
        day.set_actor_label(f"Gull day {i}")
        day.tags = [u.Name("gulls:day"), u.Name(f"gull-day:{i}")]
        day.set_editor_properties({
            "Bird": body_actor, "Body": body, "Index": i, "Centre": u.Vector(*spec["centreCm"]), "A0": float(row["a0"]),
            "Radius": float(row["radiusCm"]), "Alt": float(row["altCm"]), "W": float(row["w"]), "Phase": float(row["phase"]), "High": bool(row["high"]),
            "Times": [float(q["t0"]) for q in cy], "Lands": [float(q["land"]) for q in cy], "Ups": [float(q["up"]) for q in cy],
            "Ends": [float(q["end"]) for q in cy], "Froms": [u.Vector(*q["fromCm"]) for q in cy], "Spots": [u.Vector(*q["spotCm"]) for q in cy],
            "Yaws": [float(q["yaw"]) for q in cy], "BobHz": float(spec["bob"]["hz"]), "BobCm": float(spec["bob"]["cm"]),
            "SeedPhase": float(spec["bob"]["seedPhase"]), "BankBase": float(spec["bank"]), "BankSway": float(spec["bankSway"]),
            "BankRate": float(spec["bankRate"]), "GlideRate": float(spec["glideRate"]), "Gate0": float(spec["glideGate"][0]),
            "Gate1": float(spec["glideGate"][1]), "Takeoff": float(spec["takeoff"]), "FlushCm": float(spec["flushCm"]),
            "FlushUpCm": float(spec["flushUpCm"]), "Cloudy": float(spec["cloudy"]), "FarCm": float(spec["farCm"]), "FlushK": -1})
        cycles += len(cy)
        days.append(day)
    u.log(f"LUNDEN_GULLS_OK {len(spec['gulls'])} gulls, {cycles} landing cycles, {spec['spots']} spots")
    return cls, days

