"""Local grounded bicycle input and collision through the ordinary Lunden character.

#3033: the ride also follows the web's speed on a slope and in the air (bikemotion.js bicycleSpeed), takes off over a
crest (bicycleTakeoff, Player.bikeStep: travel in BICYCLE.step substeps, a flight under gravity, the frame pitched to the
flight), turns the wheels, the crank and the pedals (bikeride.js stepBikeRide) and says the web's line when there is no
safe place to step off (main.js standUp).
#3040: the e-scooters take off with their own launch speed and lift cap, and their jump's slow motion scales the step
(scooter_ride.py).
#3045: B rings the bicycle bell while riding (main.js ringBell, peer_bell.py): RingBell plays it without a position and
sends the sound event "bell" to the room (shared_mouth.py).
#3486: ridden straight into a wall at speed, the rider is thrown off (ride_crash.py TryCrash).
#3226: the fork, front wheel and handlebar steer with the turn (bikeride.js stepBikeRide `steer`; TurnSteer). The own bike
does not lean or rise from the saddle, as on the web (bikeride.js `roll` / `stand` pose only another player's bike,
ghosts.js poseBike; the own camera's cameraRoll is 0)."""

import math

import unreal as u

import peer_bell
import player_parts as pp
import ride_crash
import say_hud
import shared_mouth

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


def both(g, *conditions):
    value = conditions[0]
    for other in conditions[1:]:
        value = g.op("BooleanAND", A=value, B=other)
    return value


def pick(g, a, b, choose_a):
    return g.op("SelectFloat", A=a, B=b, bPickA=choose_a)


def ease(g, rate_times_step):
    """1 - exp(-rate * dt) (bikeride.js ease)."""
    return minus(g, 1.0, g.op("Exp", A=number(g, "Multiply", -1.0, rate_times_step)))


def wrap(g, angle):
    """angle modulo a full turn (rad)."""
    turns = g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=number(g, "Divide", angle, 2 * math.pi)))
    return minus(g, angle, number(g, "Multiply", turns, 2 * math.pi))


NO_STAND = "Här finns ingen säker plats att kliva av."  # main.js standUp (bicycle-contract.json texts.noStand)
SAVED_GROUND_CM = 2.5  # Player.bicycleSavePlace: the saved spot's ground within .02 m of it (+ the capsule's 2.5 cm lift slack)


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


def profile(g, params, key, value=None):
    """A profile term: the literal, or (#3040) a tuned scooter's own (params["tuned"]) while its Tuned is set."""
    value = params[key] if value is None else value
    tuned = params.get("tuned", {}).get(key)
    return value if tuned is None else g.op("SelectFloat", A=tuned, B=value, bPickA=g.get("Tuned"))


def negative(g, params, key):
    """-profile(key) (a literal stays a literal: a promotable operator cannot type two literals)."""
    tuned = params.get("tuned", {}).get(key)
    return -params[key] if tuned is None else g.op("SelectFloat", A=-tuned, B=-params[key], bPickA=g.get("Tuned"))


def speed_graph(bp, params):
    g, p = pp.function(bp, "RideSpeed", [("Input", pp.REAL), ("Step", pp.REAL)], [("Speed", pp.REAL)])
    v, pedal, dt = g.get("Speed"), p["Input"], p["Step"]
    # #3033: in the air only the air drag (bicycleSpeed airborne); on the ground gravity along the slope
    flying = g.fork(g.branch(g.op("Not_PreBool", A=g.get("Airborne"))), 1500)
    decay = flying.op("Exp", A=number(flying, "Multiply", -params["airDrag"], dt))
    flying.ret(Speed=flying.op("FClamp", Value=number(flying, "Multiply", flying.get("Speed"), decay),
                               Min=negative(flying, params, "reverse"), Max=profile(flying, params, "cap")))
    slope = number(g, "Multiply", -params["gravity"], g.op("DegSin", A=g.get("Pitch")))
    reversing = number(g, "Less", pedal, 0)
    braking = g.op("BooleanAND", A=reversing, B=number(g, "Greater", v, 0))
    coast = g.fork(g.branch(braking), 520)
    v_brake = number(g, "Add", v, number(g, "Multiply", number(g, "Add", slope, number(g, "Multiply", profile(g, params, "brake"), pedal)), dt))
    g.ret(Speed=g.op("FMax", A=0, B=v_brake))

    head = coast.op("SelectFloat", A=profile(coast, params, "reverse"), B=profile(coast, params, "speed"), bPickA=reversing)
    target = number(coast, "Multiply", head, pedal)
    effort = number(coast, "Multiply", profile(coast, params, "pedal"), dt)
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
    # (a stopped rider stays stopped until pedalling)
    rolling = coast.op("BooleanOR", A=number(coast, "Greater", coast.op("Abs", A=signed), params["still"]), B=pedal_on)
    sloped = number(coast, "Add", signed, pick(coast, number(coast, "Multiply", slope, dt), 0.0, rolling))
    cap = coast.op("SelectFloat", A=negative(coast, params, "reverse"), B=0, bPickA=reversing)
    coast.ret(Speed=coast.op("FClamp", Value=sloped, Min=cap, Max=profile(coast, params, "cap")))


def keys(g, plus, minus_keys):
    owner = g.get("Controller")

    def pressed(pair):
        primary, alternate = [g.pure(CONTROLLER + ":IsInputKeyDown", owner, Key=key) for key in pair]
        active = g.op("BooleanOR", A=primary, B=alternate)
        return g.op("SelectFloat", A=1.0, B=0.0, bPickA=active)

    return minus(g, pressed(plus), pressed(minus_keys))


def bike_routing(bp, params, count_cycle):
    from build_stats import ME as STATS, lget, local, local_stats, lset

    g, p = pp.function(bp, "TryRideStep", [("Feet", pp.VEC), ("Angle", pp.REAL), ("H", pp.REAL)], [("Safe", pp.BOOL)])
    air = params.get("launch")
    ground = g.run(ME + "RideGround", Feet=p["Feet"], Up=params["maxRise"] + .5,
                   Down=air["fallCm"] if air else params["maxDrop"] + .5)
    require_safe(g, pp.out(ground, "Safe"))
    floor = pp.out(ground, "Ground")
    at = floor
    if air:
        # #3033 (Player.bikeStep, bicycleTakeoff): `H` s of travel. The ground can unload the tyres only when it falls away
        # faster than gravity after rising at minLift or more, at launchSpeed or more; then the bike flies under gravity
        # until it meets the ground again. A drop beyond maxDrop without a take-off stays a stop, as before.
        support = pp.out(g.node_of(MATH + "BreakVector", InVec=floor), "Z")
        old = pp.out(g.node_of(MATH + "BreakVector", InVec=g.get("Feet")), "Z")
        live = number(g, "Greater", p["H"], 0)
        h = g.op("FMax", A=p["H"], B=1e-4)
        gravity = params["gravity"]
        ground_vy = number(g, "Divide", minus(g, support, old), h)
        g.set("StepGroundVy", pick(g, ground_vy, 0.0, live))
        flying, last_vy = g.get("Airborne"), g.get("GroundVy")
        moved = number(g, "Greater", g.op("Vector_Distance2D", V1=p["Feet"], V2=g.get("Feet")), .01)
        # how far the ground falls below the path the tyres would follow at the last ground speed under gravity
        coast = number(g, "Add", old, number(g, "Multiply", last_vy, h))
        gap = minus(g, minus(g, coast, number(g, "Multiply", gravity, number(g, "Multiply", h, h))), support)
        takeoff = both(g, live, g.op("Not_PreBool", A=flying), moved, number(g, "GreaterEqual", g.get("Speed"), air["launchSpeedCm"]),
                       number(g, "GreaterEqual", last_vy, air["minLiftCm"]), number(g, "Greater", gap, air["contactGapCm"]),
                       number(g, "Greater", minus(g, last_vy, g.get("StepGroundVy")), number(g, "Multiply", gravity, h)))
        g.set("Launch", pick(g, g.op("FMin", A=profile(g, params, "maxLiftCm", air["maxLiftCm"]), B=last_vy), 0.0, takeoff))
        launched = number(g, "Greater", g.get("Launch"), 0)
        dropped = number(g, "Greater", minus(g, old, support), params["maxDrop"] + .5)
        aloft = g.op("BooleanOR", A=flying, B=launched)
        require_safe(g, g.op("Not_PreBool", A=both(g, live, dropped, g.op("Not_PreBool", A=aloft))))
        falling = both(g, live, g.op("BooleanOR", A=aloft, B=dropped))
        start_vy = pick(g, g.get("Launch"), g.get("Vy"), launched)
        g.set("StepVy", pick(g, minus(g, start_vy, number(g, "Multiply", gravity, h)), start_vy, falling))
        high = g.op("FMax", A=support, B=number(g, "Add", old, number(g, "Multiply", g.get("StepVy"), h)))
        g.set("StepY", pick(g, high, support, falling))
        g.set("StepAir", number(g, "Greater", g.get("StepY"), number(g, "Add", support, .01)))
        # (#3040: how far clear of the ground a flight is, Player.bikeStep r.clear: the scooter's slow motion reads it)
        g.set("StepClear", pick(g, minus(g, g.get("StepY"), support), 0.0, g.get("StepAir")))
        split = g.node_of(MATH + "BreakVector", InVec=floor)
        at = g.op("MakeVector", X=pp.out(split, "X"), Y=pp.out(split, "Y"), Z=g.get("StepY"))
        g.set("StepAt", at)
        at = g.get("StepAt")
    clear = g.run(ME + "RideHull", Ground=at, Angle=p["Angle"])
    require_safe(g, pp.out(clear, "Safe"))
    moved = g.run(ME + "RideReposition", Ground=at)
    require_safe(g, pp.out(moved, "Safe"))
    g.set("Feet", at)
    g.set("Heading", p["Angle"])
    # #2702: both wheels on the ground, the frame pitched between them (Player.bikeSupport, up to maxTilt)
    axis = g.op("GetForwardVector", InRot=rotation(g, p["Angle"]))
    heights = []
    for name, offset in (("RearGround", params["wheelRear"]), ("FrontGround", params["wheelFront"])):
        wheel = vector(g, "Add", floor, scale(g, axis, offset))
        contact = g.run(ME + "RideGround", Feet=wheel, Up=params["maxRise"] + .5, Down=params["maxDrop"] + .5)
        z = pp.out(g.node_of(MATH + "BreakVector", InVec=pp.out(contact, "Ground")), "Z")
        floor_z = pp.out(g.node_of(MATH + "BreakVector", InVec=floor), "Z")
        g.set(name, g.op("SelectFloat", A=z, B=floor_z, bPickA=pp.out(contact, "Safe")))
    rise = minus(g, g.get("FrontGround"), g.get("RearGround"))
    tilt = g.op("FClamp", Value=g.op("DegAtan2", Y=rise, X=params["wheelFront"] - params["wheelRear"]),
                Min=-params["maxTilt"], Max=params["maxTilt"])
    if air:
        # in the air the frame turns toward the flight path (atan2(vy, |speed|)) at airPitch per second
        path = g.op("DegAtan2", Y=g.get("StepVy"), X=g.op("FMax", A=10.0, B=g.op("Abs", A=g.get("Speed"))))
        aim = g.op("FClamp", Value=path, Min=-params["maxTilt"], Max=params["maxTilt"])
        rate = g.op("FMin", A=1.0, B=number(g, "Multiply", air["airPitch"], g.op("FMax", A=p["H"], B=0)))
        tilt = pick(g, g.op("Lerp", A=g.get("Pitch"), B=aim, Alpha=rate), tilt, g.get("StepAir"))
        g.set("Pitch", tilt)
        g.set("Airborne", g.get("StepAir"))
        g.set("Vy", pick(g, g.get("StepVy"), 0.0, g.get("StepAir")))
        g.set("GroundVy", pick(g, 0.0, g.get("StepGroundVy"), g.get("StepAir")))
        g.set("Clear", g.get("StepClear"))
    else:
        g.set("Pitch", tilt)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Bike"), NewLocation=at,
          NewRotation=rotation(g, p["Angle"], g.get("Pitch")), bSweep=False, bTeleport=True)
    # #2704: the controller turns with the ride, so the network component reads the heading off it (build_network.py RideState)
    g.run("Actor:K2_SetActorRotation", NewRotation=rotation(g, p["Angle"]), bTeleportPhysics=True)
    g.ret(Safe=True)

    if count_cycle:
        g, p = pp.function(bp, "RecordCycleTravel", [("Metres", pp.REAL)])
        g.branch(number(g, "Greater", p["Metres"], 0))
        g.run(STATS + "AddCycleTravel", local_stats(g), Metres=p["Metres"])

    else:
        g, p = pp.function(bp, "RecordScooterTravel", [("Centimetres", pp.REAL)])
        # src/main.js scooterFrame discards a >= 5 m frame, and records the same speed as the speedometer.
        metres = number(g, "Divide", p["Centimetres"], 100)
        measured = pick(g, metres, 0.0, number(g, "Less", metres, 5))
        kmh = g.op("Round", A=number(g, "Multiply", g.op("Abs", A=g.get("Speed")), .036))
        g.run(STATS + "AddScooterTravel", local_stats(g), Metres=measured, TopKmh=kmh)

    g, p = pp.function(bp, "RideFrame", [("Delta", pp.REAL)])
    local(g, "TravelledCm", pp.REAL, "0")
    local(g, "BeforeStep", pp.VEC)
    if not count_cycle:
        local(g, "StartOnRoute", pp.BOOL, "false")
    g.branch(valid(g, g.get("Rider")))
    g.branch(valid(g, g.get("Controller")))
    delta = p["Delta"]
    if "slowScale" in params:
        # #3040 (main.js: player.update(dt * scooterSlow.scale)): a big scooter jump's slow motion slows only this ride
        slow = number(g, "Add", 1.0, number(g, "Multiply", params["slowScale"] - 1.0, g.get("SlowK")))
        delta = number(g, "Multiply", delta, slow)
    step = g.op("FClamp", Value=delta, Min=0, Max=params["maxDt"])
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
    # #3033 (Player.bikeStep): the frame's travel and turn in BICYCLE.step substeps, each with its share of the time
    turn = g.op("NormalizeAxis", Angle=minus(g, g.get("WantedHeading"), g.get("Heading")))
    reach = (max(-params["rear"], params["front"]) + params["radius"]) * math.pi / 180
    length = number(g, "Add", g.op("Abs", A=travel), number(g, "Multiply", g.op("Abs", A=turn), reach))
    g.set("SubSteps", g.op("Max", A=1, B=g.op("FCeil", A=number(g, "Divide", length, profile(g, params, "step")))))
    count = g.op("Conv_IntToDouble", InInt=g.get("SubSteps"))
    g.set("SubTravel", number(g, "Divide", travel, count))
    g.set("SubTurn", number(g, "Divide", turn, count))
    g.set("SubH", number(g, "Divide", g.get("Step"), count))
    g.set("Blocked", False)
    _, done = g.count(1, g.get("SubSteps"))
    g.branch(g.op("Not_PreBool", A=g.get("Blocked")))
    angle = number(g, "Add", g.get("Heading"), g.get("SubTurn"))
    g.set("StepAngle", angle)
    axis = g.op("GetForwardVector", InRot=rotation(g, g.get("StepAngle")))
    point = vector(g, "Add", g.get("Feet"), scale(g, axis, g.get("SubTravel")))
    lset(g, "BeforeStep", g.get("Feet") if count_cycle else position(g))
    if not count_cycle:
        # A reset or position correction can move the capsule away from its last accepted route.
        # Only count travel from a coherent starting position (RideReposition's 2 cm tolerance).
        miss = g.op("Vector_Distance2D", V1=lget(g, "BeforeStep"), V2=g.get("Feet"))
        lset(g, "StartOnRoute", number(g, "LessEqual", miss, 2))
    tried = g.run(ME + "TryRideStep", Feet=point, Angle=g.get("StepAngle"), H=g.get("SubH"))
    blocked = g.fork(g.branch(pp.out(tried, "Safe")), 760)
    # #3486: a wall straight ahead at speed throws the rider off, which ends the ride (ride_crash.py)
    fast = blocked.op("FMax", A=blocked.get("Speed"), B=blocked.get("LastSpeed"))
    ahead = number(blocked, "Greater", blocked.get("SubTravel"), 0)
    crash = blocked.run(ME + "TryCrash", Fast=pick(blocked, fast, 0.0, ahead), Angle=blocked.get("StepAngle"))
    thrown = blocked.fork(blocked.branch(blocked.op("Not_PreBool", A=pp.out(crash, "Crashed"))), 1000)
    thrown.set("Blocked", True)
    # blocked: stop, try the turn on the spot (and go on falling in the air)
    blocked.set("Speed", 0)
    blocked.set("Blocked", True)
    blocked.run(ME + "TryRideStep", Feet=blocked.get("Feet"), Angle=blocked.get("StepAngle"), H=blocked.get("SubH"))
    # Only the successful travel path reaches this point. Turning or falling in place adds nothing.
    accepted = g.op("Vector_Distance2D", V1=lget(g, "BeforeStep"), V2=g.get("Feet") if count_cycle else position(g))
    if not count_cycle:
        intended = g.op("Abs", A=g.get("SubTravel"))
        accepted = pick(g, g.op("FMin", A=accepted, B=intended), 0.0, lget(g, "StartOnRoute"))
    lset(g, "TravelledCm", number(g, "Add", lget(g, "TravelledCm"), accepted))
    g = g.fork(done, 1100)
    if count_cycle:
        # movementstats.js bounds the frame's total by the ordinary bicycle's speed cap times dt.
        capped = g.op("FMin", A=lget(g, "TravelledCm"), B=number(g, "Multiply", params["cap"], g.get("Step")))
        g.run(ME + "RecordCycleTravel", Metres=number(g, "Divide", capped, 100))
    else:
        g.run(ME + "RecordScooterTravel", Centimetres=lget(g, "TravelledCm"))
    g.branch(g.get("Active"))  # (#3486: thrown off in this frame)
    g.run(ME + "RideView")
    g.run(ME + "TurnParts", Delta=g.get("Step"))
    g.run(ME + "TurnSteer", Delta=g.get("Step"))
    # #3045 (main.js keydown SOUNDS.bellKey -> ringBell)
    g.branch(g.pure(CONTROLLER + ":WasInputKeyJustPressed", g.get("Controller"), Key=peer_bell.spec()["key"]))
    g.run(ME + "RingBell")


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
    # #3113 (Player.bikeStanding): the web also tries the way from the rider to the spot (bikeClear every BICYCLE.step),
    # so a railing between them refuses the spot even where the ground beyond it is free. Here the standing capsule is
    # traced along that way, its bottom lifted by the stand drop so a kerb the spot may stand on does not count.
    capsule = g.get("CapsuleComponent", CHARACTER, g.get("Rider"))
    lift = params["standDrop"] / 2
    start = vector(g, "Add", position(g), xyz((0, 0, lift)))
    end = vector(g, "Add", pp.out(ground, "Ground"), vertical(g, number(g, "Add", g.get("CentreHeight"), lift)))
    way = g.run(TRACE + "CapsuleTraceSingle", Start=start, End=end,
                Radius=g.pure("CapsuleComponent:GetScaledCapsuleRadius", capsule),
                HalfHeight=minus(g, g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", capsule), lift), **options(g))
    require_safe(g, g.op("Not_PreBool", A=pp.out(way, "ReturnValue")))
    move = g.run(ME + "RideReposition", Ground=pp.out(ground, "Ground"))
    g.ret(Safe=pp.out(move, "Safe"))

    # #2357 (Player.bicycleSavePlace): with no safe side, the rider goes back to where they stood to mount
    # (riding.lastStanding = Mount's MountFrom) when that spot is still on its ground and clear of the standing capsule
    g, _ = pp.function(bp, "TrySaved", [], [("Safe", pp.BOOL)])
    lift = vertical(g, g.get("CentreHeight"))
    ground = g.run(ME + "RideGround", Feet=vector(g, "Subtract", g.get("MountFrom"), lift), Up=SAVED_GROUND_CM, Down=SAVED_GROUND_CM)
    require_safe(g, pp.out(ground, "Safe"))
    at = vector(g, "Add", pp.out(ground, "Ground"), vertical(g, g.get("CentreHeight")))
    capsule = g.get("CapsuleComponent", CHARACTER, g.get("Rider"))
    radius = g.pure("CapsuleComponent:GetScaledCapsuleRadius", capsule)
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", capsule)
    # a 1 cm upward capsule sweep from the spot: blocked only when something overlaps the standing capsule there
    hit = g.run(TRACE + "CapsuleTraceSingle", Start=at, End=vector(g, "Add", at, xyz((0, 0, 1))), Radius=radius, HalfHeight=half,
                **options(g))
    require_safe(g, g.op("Not_PreBool", A=pp.out(hit, "ReturnValue")))
    g.run("Actor:K2_SetActorLocation", g.get("Rider"), NewLocation=at, bSweep=False, bTeleport=True)
    g.ret(Safe=True)

    g, _ = pp.function(bp, "Dismount")
    # #3033: no step off in the air (Player.dismountBicycle), and the web's line when no side is safe (main.js standUp)
    flying = g.fork(g.branch(g.op("Not_PreBool", A=g.get("Airborne"))), g.y + 350)
    say_hud.notice(flying, NO_STAND)
    for distance in params["stand"]:
        for side in (1, -1):
            step = g.run(ME + "TryStand", Distance=side * distance)
            more = g.fork(g.branch(pp.out(step, "Safe")), g.y + 350)
            g.run(ME + "EndRide")
            g.ret()
            g = more
    saved = g.run(ME + "TrySaved")
    more = g.fork(g.branch(pp.out(saved, "Safe")), g.y + 350)
    g.run(ME + "EndRide")
    g.ret()
    say_hud.notice(more, NO_STAND)


def turn_graph(bp, params):
    """#3033 (bikeride.js stepBikeRide, once a frame): the wheels turn with the travel, the crank at a cadence from the
    speed through an auto-shifting gear (still when freewheeling: slow, slowing down or downhill) and the pedals stay
    level on it. Wheels / Crank / Pedals are pivots made by build_yard_bicycle.py; a vehicle without them turns nothing.
    The crank turns the way the wheels do (pedalling forward), matching the web after #3223."""
    T = params["turnParts"]
    g, p = pp.function(bp, "TurnParts", [("Delta", pp.REAL)])
    h = p["Delta"]
    g.branch(number(g, "Greater", h, 0))
    g.branch(valid(g, g.get("Crank")))
    v = g.op("FClamp", Value=number(g, "Divide", g.get("Speed"), 100.0), Min=-3.0, Max=14.0)
    accel = g.op("FClamp", Value=number(g, "Divide", number(g, "Divide", minus(g, g.get("Speed"), g.get("LastSpeed")), 100.0), h),
                 Min=-15.0, Max=15.0)
    g.set("RideAccel", number(g, "Add", g.get("RideAccel"),
                              number(g, "Multiply", minus(g, accel, g.get("RideAccel")), ease(g, number(g, "Divide", h, T["accelTau"])))))
    slope = g.op("FClamp", Value=g.op("DegreesToRadians", A=g.get("Pitch")), Min=-T["pitchMax"], Max=T["pitchMax"])
    g.set("RideSlope", number(g, "Add", g.get("RideSlope"),
                              number(g, "Multiply", minus(g, slope, g.get("RideSlope")), ease(g, number(g, "Divide", h, T["slopeTau"])))))
    radius = T["wheelRadiusCm"] / 100
    g.set("WheelAngle", wrap(g, minus(g, g.get("WheelAngle"), number(g, "Multiply", number(g, "Divide", v, radius), h))))
    free = g.op("BooleanOR", A=number(g, "Less", v, .3), B=g.op("BooleanOR",
                A=number(g, "Less", g.get("RideAccel"), -T["freewheelDecel"]), B=number(g, "Less", g.get("RideSlope"), -T["freewheelSlope"])))
    gear = T["gear"]
    ratio = g.op("FClamp", Value=number(g, "Add", gear["low"], number(g, "Multiply", g.op("Abs", A=v), gear["perSpeed"])),
                 Min=gear["low"], Max=gear["high"])
    cadence = number(g, "Divide", number(g, "Divide", g.op("Abs", A=v), radius), ratio)
    g.set("CrankWant", pick(g, 0.0, cadence, free))
    rate = number(g, "Add", g.get("CrankRate"),
                  number(g, "Multiply", minus(g, g.get("CrankWant"), g.get("CrankRate")), ease(g, number(g, "Multiply", T["crankEase"], h))))
    stopping = both(g, number(g, "Less", rate, .02), number(g, "LessEqual", g.get("CrankWant"), 0))
    g.set("CrankRate", pick(g, 0.0, rate, stopping))
    g.set("CrankAngle", wrap(g, number(g, "Add", g.get("CrankAngle"), number(g, "Multiply", g.get("CrankRate"), h))))
    crank = g.op("RadiansToDegrees", A=g.get("CrankAngle"))
    g.run("Actor:K2_SetActorRelativeRotation", g.get("Crank"), NewRelativeRotation=rotation(g, 0, number(g, "Multiply", crank, -1.0)),
          bSweep=False, bTeleport=True)
    wheel, _, done = g.loop(g.get("Wheels"))
    g.run("Actor:K2_SetActorRelativeRotation", wheel, NewRelativeRotation=rotation(g, 0, g.op("RadiansToDegrees", A=g.get("WheelAngle"))),
          bSweep=False, bTeleport=True)
    g = g.fork(done, 700)
    pedal, _, _ = g.loop(g.get("Pedals"))
    g.run("Actor:K2_SetActorRelativeRotation", pedal, NewRelativeRotation=rotation(g, 0, g.op("RadiansToDegrees", A=g.get("CrankAngle"))),
          bSweep=False, bTeleport=True)


def steer_graph(bp, params):
    """#3226 TurnSteer (bikeride.js stepBikeRide, once a frame): the heading's turn rate, eased over yawTau, steers the
    fork by atan(wheelbase * yawRate / max(1.5, |v|)) up to steerMax, eased by steerEase. Unreal's yaw turns right where
    the web's steer turns left, so the angle is kept in Unreal's sense (right positive) throughout. Steer is the pivot
    build_yard_bicycle.py hangs the steered pieces and the front wheel on; a vehicle without one steers nothing."""
    T = params["turnParts"]
    g, p = pp.function(bp, "TurnSteer", [("Delta", pp.REAL)])
    h = p["Delta"]
    g.branch(number(g, "Greater", h, 0))
    g.branch(valid(g, g.get("Steer")))
    limit = math.degrees(6)  # stepBikeRide: yawRate clamped to 6 rad/s
    rate = g.op("FClamp", Value=number(g, "Divide", g.op("NormalizeAxis", Angle=minus(g, g.get("Heading"), g.get("SteerHeading"))), h),
                Min=-limit, Max=limit)
    # (the pure rate reads SteerHeading when RideYawRate is set: the heading is kept only after that)
    g.set("RideYawRate", number(g, "Add", g.get("RideYawRate"),
                                number(g, "Multiply", minus(g, rate, g.get("RideYawRate")), ease(g, number(g, "Divide", h, T["yawTau"])))))
    g.set("SteerHeading", g.get("Heading"))
    v = g.op("Abs", A=g.op("FClamp", Value=number(g, "Divide", g.get("Speed"), 100.0), Min=-3.0, Max=14.0))
    turn = number(g, "Multiply", T["wheelbaseCm"] / 100, g.op("DegreesToRadians", A=g.get("RideYawRate")))
    most = math.degrees(T["steerMax"])
    want = g.op("FClamp", Value=g.op("DegAtan2", Y=turn, X=g.op("FMax", A=1.5, B=v)), Min=-most, Max=most)
    g.set("SteerAngle", number(g, "Add", g.get("SteerAngle"),
                               number(g, "Multiply", minus(g, want, g.get("SteerAngle")), ease(g, number(g, "Multiply", T["steerEase"], h)))))
    g.run("Actor:K2_SetActorRelativeRotation", g.get("Steer"), NewRelativeRotation=rotation(g, g.get("SteerAngle")),
          bSweep=False, bTeleport=True)


def bell_graph(bp):
    """#3045 RingBell (main.js ringBell): at most one every SOUNDS.every s, heard at once (sfx.bell(null)), sent to the room."""
    pp.variables(bp, {"BellSound": pp.BP.get_object_reference_type(u.SoundBase.static_class()),
                      "BellEvery": pp.REAL, "BellAt": pp.REAL, "BellsRung": pp.INT})
    pp.BP.set_blueprint_variable_instance_editable(bp, "BellsRung", True)  # (test_peer_rides reads it)
    g, _ = pp.function(bp, "RingBell")
    g.branch(g.get("Active"))
    now = g.pure(GAME + "GetRealTimeSeconds")
    g.branch(number(g, "GreaterEqual", minus(g, now, g.get("BellAt")), g.get("BellEvery")))
    g.set("BellAt", g.pure(GAME + "GetRealTimeSeconds"))
    g.set("BellsRung", g.op("Add_IntInt", A=g.get("BellsRung"), B=1))
    g.run(GAME + "PlaySound2D", Sound=g.get("BellSound"))
    shared_mouth.send(g, shared_mouth.BELL)


def bell_defaults(defaults, project):
    data = peer_bell.spec()
    defaults.set_editor_property("BellSound", peer_bell.build(project))
    defaults.set_editor_property("BellEvery", float(data["every"]))
    defaults.set_editor_property("BellAt", -1.0e6)


def install(bp, spec, *, count_cycle):
    params = spec["motion"]
    bell_graph(bp)
    ground_and_collision(bp, params)
    speed_graph(bp, params)
    view_and_dismount(bp, params)
    turn_graph(bp, params)
    steer_graph(bp, params)
    ride_crash.vehicle(bp, params)
    bike_routing(bp, params, count_cycle)
