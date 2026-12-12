"""Local grounded bicycle input and collision through the ordinary Lunden character."""

import unreal as u

import player_parts as pp

FOLDER = "/Game/Lunden/Generated/YardBicycle"
BLUEPRINT = FOLDER + "/BP_LundenYardBicycle"
ME = pp.class_path(BLUEPRINT) + ":"
ACTOR = "/Script/Engine.Actor"
CHARACTER = "/Script/Engine.Character"
CONTROLLER = "/Script/Engine.PlayerController"
MATH = "KismetMathLibrary:"
TRACE = "KismetSystemLibrary:"
GAME = "GameplayStatics:"
ARR = "KismetArrayLibrary:"


def xyz(values):
    x, y, z = values
    return f"(X={x},Y={y},Z={z})"


def number(g, operation, a, b):
    return g.op(operation + "_DoubleDouble", A=a, B=b)


def vector(g, operation, a, b):
    return g.op(operation + "_VectorVector", A=a, B=b)


def scale(g, value, factor):
    factors = g.op("MakeVector", X=factor, Y=factor, Z=factor)
    return vector(g, "Multiply", value, factors)


def vertical(g, value):
    return g.op("MakeVector", X=0, Y=0, Z=value)


def minus(g, a, b):
    return number(g, "Subtract", a, b)


def rotation(g, yaw, pitch=0):
    return g.op("MakeRotator", Roll=0, Pitch=pitch, Yaw=yaw)


def position(g, name="Rider"):
    return g.pure("Actor:K2_GetActorLocation", g.get(name))


def valid(g, value):
    return g.pure(TRACE + "IsValid", Object=value)


def options(g):
    return dict(TraceChannel="TraceTypeQuery1", bTraceComplex=False, ActorsToIgnore=g.get("TraceIgnore"),
                DrawDebugType="None", bIgnoreSelf=True)


def require_safe(g, safe):
    g.fork(g.branch(safe), g.y + 270).ret(Safe=False)


def ground_and_collision(bp, params):
    # A supporting surface must lie inside the particular step/drop budget.
    g, p = pp.function(bp, "RideGround", [("Feet", pp.VEC), ("Up", pp.REAL), ("Down", pp.REAL)],
                       [("Safe", pp.BOOL), ("Ground", pp.VEC)])
    start = vector(g, "Add", p["Feet"], vertical(g, p["Up"]))
    end = vector(g, "Subtract", p["Feet"], vertical(g, p["Down"]))
    trace = g.node_of(TRACE + "LineTraceSingle", Start=start, End=end, **options(g))
    hit = g.node_of(GAME + "BreakHitResult", Hit=pp.out(trace, "OutHit"))
    normal = g.node_of(MATH + "BreakVector", InVec=pp.out(hit, "ImpactNormal"))
    upright = number(g, "GreaterEqual", pp.out(normal, "Z"), .72)
    safe = g.op("BooleanAND", A=pp.out(trace, "ReturnValue"), B=upright)
    g.ret(Safe=safe, Ground=pp.out(hit, "ImpactPoint"))

    # This horizontal sweep represents the wheelbase and handlebars in addition
    # to the player's own upright capsule, which stays enabled throughout.
    g, p = pp.function(bp, "RideHull", [("Ground", pp.VEC), ("Angle", pp.REAL)], [("Safe", pp.BOOL)])
    axis = g.op("GetForwardVector", InRot=rotation(g, p["Angle"]))
    middle = vector(g, "Add", p["Ground"], xyz((0, 0, 45)))
    front = vector(g, "Add", middle, scale(g, axis, params["front"]))
    rear = vector(g, "Add", middle, scale(g, axis, params["rear"]))
    result = g.run(TRACE + "SphereTraceSingle", Start=rear, End=front, Radius=params["radius"], **options(g))
    g.ret(Safe=g.op("Not_PreBool", A=pp.out(result, "ReturnValue")))

    # The character can stop partway through a swept move. Restore its last
    # clear centre in that case, so every accepted endpoint is on proven ground.
    g, p = pp.function(bp, "RideReposition", [("Ground", pp.VEC)], [("Safe", pp.BOOL)])
    g.set("BeforeMove", position(g))
    centre = vector(g, "Add", p["Ground"], vertical(g, g.get("CentreHeight")))
    g.run("Actor:K2_SetActorLocation", g.get("Rider"), NewLocation=centre, bSweep=True, bTeleport=True)
    miss = g.op("Vector_Distance", V1=centre, V2=position(g))
    reject = g.fork(g.branch(number(g, "LessEqual", miss, 2)), 640)
    g.ret(Safe=True)
    reject.run("Actor:K2_SetActorLocation", reject.get("Rider"), NewLocation=reject.get("BeforeMove"),
               bSweep=False, bTeleport=True)
    reject.ret(Safe=False)


def speed_graph(bp, params):
    g, p = pp.function(bp, "RideSpeed", [("Input", pp.REAL), ("Step", pp.REAL)], [("Speed", pp.REAL)])
    v, pedal, dt = g.get("Speed"), p["Input"], p["Step"]
    reversing = number(g, "Less", pedal, 0)
    braking = g.op("BooleanAND", A=reversing, B=number(g, "Greater", v, 0))
    coast = g.fork(g.branch(braking), 520)
    v_brake = number(g, "Add", v, number(g, "Multiply", number(g, "Multiply", params["brake"], pedal), dt))
    g.ret(Speed=g.op("FMax", A=0, B=v_brake))

    head = coast.op("SelectFloat", A=params["reverse"], B=params["speed"], bPickA=reversing)
    target = number(coast, "Multiply", head, pedal)
    effort = number(coast, "Multiply", params["pedal"], dt)
    rising = coast.op("FMin", A=target, B=number(coast, "Add", v, effort))
    falling = coast.op("FMax", A=target, B=minus(coast, v, effort))
    forward = coast.op("SelectFloat", A=rising, B=v, bPickA=number(coast, "Less", v, target))
    reverse = coast.op("SelectFloat", A=falling, B=v, bPickA=number(coast, "Greater", v, target))
    pedal_on = number(coast, "NotEqual", pedal, 0)
    wanted = coast.op("SelectFloat", A=reverse, B=forward, bPickA=reversing)
    v_next = coast.op("SelectFloat", A=wanted, B=v, bPickA=pedal_on)
    friction = coast.op("SelectFloat", A=params["rolling"], B=params["coast"], bPickA=pedal_on)
    drag = number(coast, "Add", friction, number(coast, "Multiply", params["drag"], number(coast, "Multiply", v_next, v_next)))
    magnitude = coast.op("FMax", A=0, B=minus(coast, coast.op("Abs", A=v_next), number(coast, "Multiply", drag, dt)))
    signed = number(coast, "Multiply", magnitude, coast.op("SignOfFloat", A=v_next))
    cap = coast.op("SelectFloat", A=-params["reverse"], B=0, bPickA=reversing)
    coast.ret(Speed=coast.op("FClamp", Value=signed, Min=cap, Max=params["cap"]))


def keys(g, plus, minus_keys):
    owner = g.get("Controller")

    def pressed(pair):
        primary, alternate = [g.pure(CONTROLLER + ":IsInputKeyDown", owner, Key=key) for key in pair]
        active = g.op("BooleanOR", A=primary, B=alternate)
        return g.op("SelectFloat", A=1.0, B=0.0, bPickA=active)

    return minus(g, pressed(plus), pressed(minus_keys))


def bike_routing(bp, params):
    g, p = pp.function(bp, "TryRideStep", [("Feet", pp.VEC), ("Angle", pp.REAL)], [("Safe", pp.BOOL)])
    ground = g.run(ME + "RideGround", Feet=p["Feet"], Up=params["maxRise"] + .5, Down=params["maxDrop"] + .5)
    require_safe(g, pp.out(ground, "Safe"))
    floor = pp.out(ground, "Ground")
    clear = g.run(ME + "RideHull", Ground=floor, Angle=p["Angle"])
    require_safe(g, pp.out(clear, "Safe"))
    moved = g.run(ME + "RideReposition", Ground=floor)
    require_safe(g, pp.out(moved, "Safe"))
    g.set("Feet", floor)
    g.set("Heading", p["Angle"])
    # #2702: both wheels on the ground, the frame pitched between them (Player.bikeSupport, up to maxTilt)
    axis = g.op("GetForwardVector", InRot=rotation(g, p["Angle"]))
    heights = []
    for name, at in (("RearGround", params["wheelRear"]), ("FrontGround", params["wheelFront"])):
        wheel = vector(g, "Add", floor, scale(g, axis, at))
        contact = g.run(ME + "RideGround", Feet=wheel, Up=params["maxRise"] + .5, Down=params["maxDrop"] + .5)
        z = pp.out(g.node_of(MATH + "BreakVector", InVec=pp.out(contact, "Ground")), "Z")
        floor_z = pp.out(g.node_of(MATH + "BreakVector", InVec=floor), "Z")
        g.set(name, g.op("SelectFloat", A=z, B=floor_z, bPickA=pp.out(contact, "Safe")))
    rise = minus(g, g.get("FrontGround"), g.get("RearGround"))
    tilt = g.op("FClamp", Value=g.op("DegAtan2", Y=rise, X=params["wheelFront"] - params["wheelRear"]),
                Min=-params["maxTilt"], Max=params["maxTilt"])
    g.set("Pitch", tilt)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Bike"), NewLocation=floor,
          NewRotation=rotation(g, p["Angle"], g.get("Pitch")), bSweep=False, bTeleport=True)
    # #2704: the controller turns with the ride, so the network component reads the heading off it (build_network.py RideState)
    g.run("Actor:K2_SetActorRotation", NewRotation=rotation(g, p["Angle"]), bTeleportPhysics=True)
    g.ret(Safe=True)

    g, p = pp.function(bp, "RideFrame", [("Delta", pp.REAL)])
    g.branch(valid(g, g.get("Rider")))
    g.branch(valid(g, g.get("Controller")))
    step = g.op("FClamp", Value=p["Delta"], Min=0, Max=params["maxDt"])
    g.set("Step", step)
    g.set("LastSpeed", g.get("Speed"))
    pedal = keys(g, ("W", "Up"), ("S", "Down"))
    next_speed = g.run(ME + "RideSpeed", Input=pedal, Step=g.get("Step"))
    g.set("Speed", pp.out(next_speed, "Speed"))
    want = keys(g, ("D", "Right"), ("A", "Left"))
    faced = g.node_of(MATH + "BreakRotator", InRot=g.pure("Controller:GetControlRotation", g.get("Controller")))
    yaw = number(g, "Add", pp.out(faced, "Yaw"), number(g, "Multiply", want, number(g, "Multiply", params["turn"], g.get("Step"))))
    g.set("WantedHeading", yaw)
    average = number(g, "Multiply", number(g, "Add", g.get("Speed"), g.get("LastSpeed")), .5)
    travel = number(g, "Multiply", average, g.get("Step"))
    axis = g.op("GetForwardVector", InRot=rotation(g, g.get("WantedHeading")))
    point = vector(g, "Add", g.get("Feet"), scale(g, axis, travel))
    tried = g.run(ME + "TryRideStep", Feet=point, Angle=g.get("WantedHeading"))
    blocked = g.fork(g.branch(pp.out(tried, "Safe")), 760)
    blocked.set("Speed", 0)
    blocked.run(ME + "TryRideStep", Feet=blocked.get("Feet"), Angle=blocked.get("WantedHeading"))
    blocked.run(ME + "RideView")
    g.run(ME + "RideView")


def view_and_dismount(bp, params):
    g, _ = pp.function(bp, "RideView")
    owner = g.get("Controller")
    view = g.node_of(MATH + "BreakRotator", InRot=g.pure("Controller:GetControlRotation", owner))
    heading = rotation(g, g.get("Heading"), pp.out(view, "Pitch"))
    g.run("Controller:SetControlRotation", owner, NewRotation=heading)
    # Keep the ordinary view trace pointed at this bike's exit action while
    # mounted, regardless of where the rider looks.
    camera = g.pure(GAME + "GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", camera)
    aim = g.pure("PlayerCameraManager:GetCameraRotation", camera)
    direction = g.op("GetForwardVector", InRot=aim)
    pick = vector(g, "Add", eye, scale(g, direction, 65.0))
    g.run("Actor:K2_SetActorLocation", g.get("Pick"), NewLocation=pick, bSweep=False, bTeleport=True)

    g, p = pp.function(bp, "TryStand", [("Distance", pp.REAL)], [("Safe", pp.BOOL)])
    side = g.op("GetRightVector", InRot=rotation(g, g.get("Heading")))
    point = vector(g, "Add", g.get("Feet"), scale(g, side, p["Distance"]))
    ground = g.run(ME + "RideGround", Feet=point, Up=params["standDrop"], Down=params["standDrop"])
    require_safe(g, pp.out(ground, "Safe"))
    move = g.run(ME + "RideReposition", Ground=pp.out(ground, "Ground"))
    g.ret(Safe=pp.out(move, "Safe"))

    g, _ = pp.function(bp, "Dismount")
    for distance in params["stand"]:
        for side in (1, -1):
            step = g.run(ME + "TryStand", Distance=side * distance)
            more = g.fork(g.branch(pp.out(step, "Safe")), g.y + 350)
            g.run(ME + "EndRide")
            g.ret()
            g = more


def install(bp, spec):
    params = spec["motion"]
    ground_and_collision(bp, params)
    speed_graph(bp, params)
    view_and_dismount(bp, params)
    bike_routing(bp, params)
