"""#2704: another player on a bicycle or an e-scooter (src/ghosts.js setBike / bikeAt / poseBike / poseScooter).

The web shares only the vehicle's heading on the rider's presence (main.js `bk` / `sc`); the vehicles stay local to each
client, so a ride reserves no seat and moves no parked bike. The launcher gives the game one "v" row per figure (kind 0
none, 1 bicycle, 2 e-scooter, and the heading as an Unreal yaw; unreal/Launcher/PlayerRoom.cs PeerRide). BP_LundenPeer:

  * ShowRide(Kind, Yaw), from the receiver's ReadRide: shows the vehicle under the figure, the web's ghost models: the
    bicycle is ghostprops.js ghostBike (zone ghost-bike), the e-scooter the rental scooter model (zone scooter-model, as
    ghostScooter). The meshes come from two hidden template actors build_peer_rides.py places in the interaction level
    (tags peer-ride:bike / peer-ride:scooter), so this tracked Blueprint holds no reference to generated assets.
  * RideStep(Seconds), every tick after SwimStep: vehicle and body face the vehicle's heading (ghosts.js: `this.body =
    this.bikeYaw`); on the bicycle the figure sits (pose 1), leaned forward as a whole by bikeSeat's torso lean and placed so that
    its hips come to bikeSeat's place over the saddle (#3526, bicycle-contract.json peer.figureCm / leanDeg; the figure and the
    bicycle share the figure's size, as on the web), on the scooter it stands still (no gait) on the deck (scooters.js scooterModel). The
    name tag goes up with it.
  * Motion: a rider's legs do not walk; a cyclist sits.

#3040: the scooter rider's hands go to the grips, through the gym hands (peer_gym.py SetGym, row 9). #3045 (ghosts.js
poseBike, bikeride.js stepBikeRide, ghostprops.js ghostBike's turning parts):

  * the bicycle's wheels, crank and pedals turn: build_peer_rides.py cuts the ghost bike into its fixed frame and five
    turning parts (bicycle_parts.py; the spokes are a second material of the wheels, #3526), each on a pivot under RideBike (RidePivot* at bicycle_parts.PIVOTS, the pedals on
    the crank's pivot); RideStep turns them as the own bike's TurnParts does (yard_bicycle_ride.py): the wheels with the
    figure's speed, the crank at a cadence through the auto-shifting gear, still when freewheeling (slow or slowing down),
    the pedals level on it;
  * bike and rider lean into a curve: ShowRide measures the heading's turn rate between packets, RideStep eases it over
    yawTau and rolls both by atan(v * yawRate / g) * leanGain (up to leanMax), eased by leanEase, about the ground
    under the wheels (the lifted figure moves sideways with the roll);
  * the cyclist's hands hold the grips of the unturned bar (peer_gym.py SetGym, row 10).

*Deviations*, figures polish (#3097): the feet stay in the sitting pose instead of following the pedals (the web's leg IK),
the handlebar and front wheel do not steer and the bike does not pitch on a slope or rise
out of the saddle on a climb; the scooter rider keeps the upright standing pose (the web lowers the hips and leans).
"""

import json
import math
from pathlib import Path

import unreal as u

import bicycle_parts as cut
import player_parts as pp

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
MEASUREMENTS = PROJECT / "Import/measurements.json"
TEMPLATE_TAGS = ("peer-ride:bike", "peer-ride:scooter")
CONTRACT = Path(__file__).resolve().parents[1] / "bicycle-contract.json"
VARIABLES = {"RideKind": pp.INT, "RideYaw": pp.REAL, "RideLiftBike": pp.REAL, "RideLiftScooter": pp.REAL, "RideLift": pp.REAL, "RideSize": pp.REAL,
             # #3045: the turning parts and the lean (bikeride.js stepBikeRide's state)
             "RideWheel": pp.REAL, "RideCrank": pp.REAL, "RideCrankRate": pp.REAL, "RideAccel": pp.REAL, "RideSpeed": pp.REAL,
             "RideYawRate": pp.REAL, "RideYawRateIn": pp.REAL, "RideRoll": pp.REAL, "RidePacketT": pp.REAL}
FUNCTIONS = ("LoadRideMesh", "ShowRide", "RideStep", "RideParts")
PEER = "/Game/Lunden/Network/BP_LundenPeer"
COMPONENTS = ("RideBike", "RideScooter")
# #3045: the bicycle's turning parts: (template tag suffix, pivot, part mesh, pivot's parent)
PARTS = (("rear", "RidePivotRear", "RidePartRear", "RideBike"), ("front", "RidePivotFront", "RidePartFront", "RideBike"),
         ("crank", "RidePivotCrank", "RidePartCrank", "RideBike"),
         ("pedal-up", "RidePivotPedalUp", "RidePartPedalUp", "RidePivotCrank"),
         ("pedal-down", "RidePivotPedalDown", "RidePartPedalDown", "RidePivotCrank"))
S = "KismetStringLibrary:"
G = 9.81


def spec():
    """measurements interaction.peerRides (export-peer-rides.js), or the web's values when the export predates #2704."""
    try:
        return json.loads(MEASUREMENTS.read_text(encoding="utf-8"))["interaction"]["peerRides"]
    except (OSError, KeyError, ValueError):
        return {"bike": {"liftCm": 54.0}, "scooter": {"liftCm": 15.75}}


def turn_spec():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))["turn"]


def seat_spec():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))["peer"]


def components(component, parent_of):
    """The two vehicle meshes under the figure's root: hidden, no collision, no shadow from an empty mesh; #3045: the
    bicycle's turning parts on their pivots under RideBike (bicycle_parts.PIVOTS, cm: forward, right, up = X, Y, Z)."""
    for name in COMPONENTS:
        mesh = component(name, u.StaticMeshComponent)
        mesh.set_editor_property("visible", False)
        mesh.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        mesh.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    for kind, pivot_name, part_name, parent in PARTS:
        at = cut.PIVOTS[kind]
        base = cut.PIVOTS["crank"] if parent == "RidePivotCrank" else (0.0, 0.0, 0.0)
        pivot = component(pivot_name, u.SceneComponent, parent_of(parent))
        pivot.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        pivot.set_editor_property("relative_location", u.Vector(*(a - b for a, b in zip(at, base))))
        pivot.set_editor_property("visible", False)
        part = component(part_name, u.StaticMeshComponent, parent_of(pivot_name))
        part.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        part.set_editor_property("relative_location", u.Vector(*(-a for a in at)))
        part.set_editor_property("visible", False)
        part.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)


def defaults(cdo):
    data = spec()
    cdo.set_editor_property("RideLiftBike", float(data["bike"]["liftCm"]))
    cdo.set_editor_property("RideLiftScooter", float(data["scooter"]["liftCm"]))


def install(bp, rig, rig_path, child_actor):
    pp.variables(bp, VARIABLES)
    own = pp.class_path(PEER) + ":"
    mesh_type = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
    # the template's mesh and material, once (the level's hidden peer-ride actor, build_peer_rides.py)
    g, p = pp.function(bp, "LoadRideMesh", [("Mesh", mesh_type), ("Tag", pp.NAME)])
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("StaticMesh", "/Script/Engine.StaticMeshComponent", p["Mesh"]))))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=p["Tag"], result="OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    template = g.cast(g.item(found, 0), ["CastToStaticMeshActor", "Cast To StaticMeshActor"], u.StaticMeshActor.static_class())
    source = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", template)
    g.run("StaticMeshComponent:SetStaticMesh", p["Mesh"], NewMesh=g.get("StaticMesh", "/Script/Engine.StaticMeshComponent", source))
    for slot in range(2):  # (#3526: the bicycle's fittings and paint, and its spokes)
        g.run("PrimitiveComponent:SetMaterial", p["Mesh"], ElementIndex=slot, Material=g.pure("PrimitiveComponent:GetMaterial", source, ElementIndex=slot))

    g, p = pp.function(bp, "ShowRide", [("Kind", pp.INT), ("Yaw", pp.REAL)])
    # #3045: the heading's turn rate since the last packet (deg/s; Unreal's yaw grows turning right), for the lean
    now = g.pure("GameplayStatics:GetTimeSeconds")
    gap = g.op("Subtract_DoubleDouble", A=now, B=g.get("RidePacketT"))
    fresh = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=p["Kind"], B=g.get("RideKind")),
                 B=g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=gap, B=0.02), B=g.op("Less_DoubleDouble", A=gap, B=1.0)))
    rate = g.op("Divide_DoubleDouble", A=g.op("NormalizeAxis", Angle=g.op("Subtract_DoubleDouble", A=p["Yaw"], B=g.get("RideYaw"))),
                B=g.op("FMax", A=gap, B=0.02))
    limit = math.degrees(6.0)  # (stepBikeRide clamps the yaw rate to 6 rad/s)
    g.set("RideYawRateIn", g.op("SelectFloat", A=g.op("FClamp", Value=rate, Min=-limit, Max=limit), B=0.0, bPickA=fresh))
    g.set("RidePacketT", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("RideYaw", p["Yaw"])
    g.branch(g.op("NotEqual_IntInt", A=p["Kind"], B=g.get("RideKind")))
    g.set("RideKind", p["Kind"])
    g.set("RideRoll", 0.0)
    g.set("RideYawRate", 0.0)
    g.set("RideCrankRate", 0.0)
    for index, (name, tag) in enumerate(zip(COMPONENTS, TEMPLATE_TAGS)):
        shown = g.op("EqualEqual_IntInt", A=p["Kind"], B=index + 1)
        g.run(own + "LoadRideMesh", Mesh=g.get(name), Tag=tag)
        if index == 0:
            for kind, _, part, _ in PARTS:
                g.run(own + "LoadRideMesh", Mesh=g.get(part), Tag=tag + ":" + kind)
        # (#3045: the bike's pivots and parts come and go with it)
        g.run("SceneComponent:SetVisibility", g.get(name), bNewVisibility=shown, bPropagateToChildren=index == 0)
    g.run(own + "Motion")
    # off the vehicle: the figure faces the way the player looks again, on its feet (SwimStep resets the height every tick)
    g.branch(g.op("EqualEqual_IntInt", A=p["Kind"], B=0))
    g.set("RideLift", 0.0)
    g.run("SceneComponent:K2_SetRelativeRotation", g.get("Figure"), NewRotation=g.op("MakeRotator"), bSweep=False, bTeleport=True)

    # #3045 RideParts(Seconds): bikeride.js stepBikeRide for a bicycle under another player, from the figure's speed and
    # the heading's turn rate (no slope: the bike does not pitch)
    T = turn_spec()
    g, p = pp.function(bp, "RideParts", [("Seconds", pp.REAL)])
    g.branch(g.op("EqualEqual_IntInt", A=g.get("RideKind"), B=1))
    h = g.op("FClamp", Value=p["Seconds"], Min=0.0, Max=0.1)
    g.branch(g.op("Greater_DoubleDouble", A=h, B=0.0))

    def num(op, a, b):
        return g.op(op + "_DoubleDouble", A=a, B=b)

    def ease(x):  # 1 - exp(-x)
        return num("Subtract", 1.0, g.op("Exp", A=num("Multiply", -1.0, x)))

    def wrap(angle):
        turns = g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=num("Divide", angle, 2 * math.pi)))
        return num("Subtract", angle, num("Multiply", turns, 2 * math.pi))

    v = g.op("FClamp", Value=num("Divide", g.get("SpeedCm"), 100.0), Min=-3.0, Max=14.0)
    accel = g.op("FClamp", Value=num("Divide", num("Subtract", v, g.get("RideSpeed")), h), Min=-15.0, Max=15.0)
    g.set("RideAccel", num("Add", g.get("RideAccel"), num("Multiply", num("Subtract", accel, g.get("RideAccel")), ease(num("Divide", h, T["accelTau"])))))
    g.set("RideSpeed", v)
    g.set("RideYawRate", num("Add", g.get("RideYawRate"),
                             num("Multiply", num("Subtract", g.get("RideYawRateIn"), g.get("RideYawRate")), ease(num("Divide", h, T["yawTau"])))))
    radius = T["wheelRadiusCm"] / 100
    v = g.get("RideSpeed")
    g.set("RideWheel", wrap(num("Subtract", g.get("RideWheel"), num("Multiply", num("Divide", v, radius), h))))
    free = g.op("BooleanOR", A=num("Less", v, 0.3), B=num("Less", g.get("RideAccel"), -T["freewheelDecel"]))
    gear = T["gear"]
    ratio = g.op("FClamp", Value=num("Add", gear["low"], num("Multiply", g.op("Abs", A=v), gear["perSpeed"])), Min=gear["low"], Max=gear["high"])
    want = g.op("SelectFloat", A=0.0, B=num("Divide", num("Divide", g.op("Abs", A=v), radius), ratio), bPickA=free)
    rate = num("Add", g.get("RideCrankRate"), num("Multiply", num("Subtract", want, g.get("RideCrankRate")), ease(num("Multiply", T["crankEase"], h))))
    stopping = g.op("BooleanAND", A=num("Less", rate, 0.02), B=num("LessEqual", want, 0.0))
    g.set("RideCrankRate", g.op("SelectFloat", A=0.0, B=rate, bPickA=stopping))
    g.set("RideCrank", wrap(num("Add", g.get("RideCrank"), num("Multiply", g.get("RideCrankRate"), h))))
    # the lean: atan(v * yawRate / g) * leanGain within leanMax, positive = the top toward the right (Unreal's roll)
    lean = g.op("FClamp", Value=num("Multiply", g.op("Atan", A=num("Divide", num("Multiply", g.op("Abs", A=v),
                                                                                  g.op("DegreesToRadians", A=g.get("RideYawRate"))), G)),
                                        T["leanGain"]), Min=-T["leanMax"], Max=T["leanMax"])
    g.set("RideRoll", num("Add", g.get("RideRoll"), num("Multiply", num("Subtract", lean, g.get("RideRoll")), ease(num("Multiply", T["leanEase"], h)))))
    crank = g.op("RadiansToDegrees", A=g.get("RideCrank"))
    wheel = g.op("RadiansToDegrees", A=g.get("RideWheel"))
    for _, pivot, _, _ in PARTS:
        pitch = {"RidePivotCrank": num("Multiply", crank, -1.0)}.get(pivot, crank if "Pedal" in pivot else wheel)
        g.run("SceneComponent:K2_SetRelativeRotation", g.get(pivot), NewRotation=g.op("MakeRotator", Pitch=pitch),
              bSweep=False, bTeleport=True)


    g, p = pp.function(bp, "RideStep", [("Seconds", pp.REAL)])
    g.branch(g.op("Greater_IntInt", A=g.get("RideKind"), B=0))
    bike = g.op("EqualEqual_IntInt", A=g.get("RideKind"), B=1)
    size = g.get("HeightScale", pp.class_path(rig_path), child_actor(g, rig)) if rig else 1.0
    g.set("RideSize", g.op("SelectFloat", A=size, B=1.0, bPickA=bike))
    g.set("RideLift", g.op("SelectFloat", A=g.op("Multiply_DoubleDouble", A=g.get("RideLiftBike"), B=g.get("RideSize")), B=g.get("RideLiftScooter"), bPickA=bike))
    # #3526: a bicycle of the rider's own size, so that everybody sits on the saddle and reaches the bar (ghosts.js poseBike)
    g.run("SceneComponent:SetWorldScale3D", g.get("RideBike"), NewScale=g.op("MakeVector", X=g.get("RideSize"), Y=g.get("RideSize"), Z=g.get("RideSize")))
    g.run(own + "RideParts", Seconds=p["Seconds"])
    lift = g.get("RideLift")
    g.run("SceneComponent:K2_SetRelativeLocation", g.get("NameTag"),
          NewLocation=g.op("MakeVector", Z=g.op("Add_DoubleDouble", A=g.get("TagZ"), B=lift)), bSweep=False, bTeleport=True)
    # #3045: a cyclist and the bike lean into the curve about the ground under the wheels (a scooter rider does not)
    roll = g.op("SelectFloat", A=g.op("RadiansToDegrees", A=g.get("RideRoll")), B=0.0,
                bPickA=g.op("EqualEqual_IntInt", A=g.get("RideKind"), B=1))
    facing = g.op("MakeRotator", Roll=roll, Yaw=g.get("RideYaw"))
    seat = seat_spec()
    back, up = (g.op("Multiply_DoubleDouble", A=n, B=g.get("RideSize")) for n in seat["figureCm"])
    stand = g.op("MakeVector", X=g.op("SelectFloat", A=back, B=0.0, bPickA=bike), Z=g.op("SelectFloat", A=up, B=g.get("RideLift"), bPickA=bike))
    raised = g.op("GreaterGreater_VectorRotator", A=stand, B=facing)
    g.run("SceneComponent:K2_SetWorldLocation", g.get("Figure"),
          NewLocation=g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation"), B=raised), bSweep=False, bTeleport=True)
    leaning = g.op("ComposeRotators", A=g.op("MakeRotator", Pitch=g.op("SelectFloat", A=-seat["leanDeg"], B=0.0, bPickA=bike)), B=facing)
    for name, turn in (("Figure", leaning),) + tuple((n, facing) for n in COMPONENTS):
        g.run("SceneComponent:K2_SetWorldRotation", g.get(name), NewRotation=turn, bSweep=False, bTeleport=True)


def motion_pose(g):
    """BP_LundenPeer.Motion's pose: a cyclist sits (the web's saddle pose), a scooter rider stands."""
    return g.op("SelectInt", A=1, B=g.get("Pose"), bPickA=g.op("EqualEqual_IntInt", A=g.get("RideKind"), B=1))


def riding(g):
    return g.op("Greater_IntInt", A=g.get("RideKind"), B=0)
