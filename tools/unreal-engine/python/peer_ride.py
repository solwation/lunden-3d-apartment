"""#2704: another player on a bicycle or an e-scooter (src/ghosts.js setBike / bikeAt / poseBike / poseScooter).

The web shares only the vehicle's heading on the rider's presence (main.js `bk` / `sc`); the vehicles stay local to each
client, so a ride reserves no seat and moves no parked bike. The launcher gives the game one "v" row per figure (kind 0
none, 1 bicycle, 2 e-scooter, and the heading as an Unreal yaw; unreal/Launcher/PlayerRoom.cs PeerRide). BP_LundenPeer:

  * ShowRide(Kind, Yaw), from the receiver's ReadRide: shows the vehicle under the figure, the web's ghost models: the
    bicycle is ghostprops.js ghostBike (zone ghost-bike), the e-scooter the rental scooter model (zone scooter-model, as
    ghostScooter). The meshes come from two hidden template actors build_peer_rides.py places in the interaction level
    (tags peer-ride:bike / peer-ride:scooter), so this tracked Blueprint holds no reference to generated assets.
  * RideStep(Seconds), every tick after SwimStep: vehicle and body face the vehicle's heading (ghosts.js: `this.body =
    this.bikeYaw`); on the bicycle the figure sits (pose 1) lifted so its hips are at bikeSeat's 0.86 m (the seated
    figure's hips are at REST.avatarSeat; scaled with the figure, as the web's avatar object is), on the scooter it stands
    still (no gait) on the deck (SCOOTER.deck). The name tag goes up with it.
  * Motion: a rider's legs do not walk; a cyclist sits.

Left for later: the web's pedalling, steering, hands on the grips, lean into curves and the turning wheels (poseBike's
IK and bikeshader.js) and the scooter rider's planted feet and lean (poseScooter); a plain sit / stand pose stands in for
them. #3040: the scooter rider's hands do go to the grips, through the gym hands (peer_gym.py SetGym, row 9).
"""

import json
from pathlib import Path

import unreal as u

import player_parts as pp

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
MEASUREMENTS = PROJECT / "Import/measurements.json"
TEMPLATE_TAGS = ("peer-ride:bike", "peer-ride:scooter")
VARIABLES = {"RideKind": pp.INT, "RideYaw": pp.REAL, "RideLiftBike": pp.REAL, "RideLiftScooter": pp.REAL, "RideLift": pp.REAL}
FUNCTIONS = ("LoadRideMesh", "ShowRide", "RideStep")
PEER = "/Game/Lunden/Network/BP_LundenPeer"
COMPONENTS = ("RideBike", "RideScooter")
S = "KismetStringLibrary:"


def spec():
    """measurements interaction.peerRides (export-peer-rides.js), or the web's values when the export predates #2704."""
    try:
        return json.loads(MEASUREMENTS.read_text(encoding="utf-8"))["interaction"]["peerRides"]
    except (OSError, KeyError, ValueError):
        return {"bike": {"liftCm": 41.0}, "scooter": {"liftCm": 14.0}}


def components(component):
    """The two vehicle meshes under the figure's root: hidden, no collision, no shadow from an empty mesh."""
    for name in COMPONENTS:
        mesh = component(name, u.StaticMeshComponent)
        mesh.set_editor_property("visible", False)
        mesh.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        mesh.set_editor_property("mobility", u.ComponentMobility.MOVABLE)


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
    g.run("PrimitiveComponent:SetMaterial", p["Mesh"], ElementIndex=0, Material=g.pure("PrimitiveComponent:GetMaterial", source, ElementIndex=0))

    g, p = pp.function(bp, "ShowRide", [("Kind", pp.INT), ("Yaw", pp.REAL)])
    g.set("RideYaw", p["Yaw"])
    g.branch(g.op("NotEqual_IntInt", A=p["Kind"], B=g.get("RideKind")))
    g.set("RideKind", p["Kind"])
    for index, (name, tag) in enumerate(zip(COMPONENTS, TEMPLATE_TAGS)):
        shown = g.op("EqualEqual_IntInt", A=p["Kind"], B=index + 1)
        g.run(own + "LoadRideMesh", Mesh=g.get(name), Tag=tag)
        g.run("SceneComponent:SetVisibility", g.get(name), bNewVisibility=shown, bPropagateToChildren=False)
    g.run(own + "Motion")
    # off the vehicle: the figure faces the way the player looks again, on its feet (SwimStep resets the height every tick)
    g.branch(g.op("EqualEqual_IntInt", A=p["Kind"], B=0))
    g.set("RideLift", 0.0)
    g.run("SceneComponent:K2_SetRelativeRotation", g.get("Figure"), NewRotation=g.op("MakeRotator"), bSweep=False, bTeleport=True)

    g, p = pp.function(bp, "RideStep", [("Seconds", pp.REAL)])
    g.branch(g.op("Greater_IntInt", A=g.get("RideKind"), B=0))
    bike = g.op("EqualEqual_IntInt", A=g.get("RideKind"), B=1)
    bike_lift = g.get("RideLiftBike")
    if rig:
        bike_lift = g.op("Multiply_DoubleDouble", A=bike_lift, B=g.get("HeightScale", pp.class_path(rig_path), child_actor(g, rig)))
    g.set("RideLift", g.op("SelectFloat", A=bike_lift, B=g.get("RideLiftScooter"), bPickA=bike))
    lift = g.get("RideLift")
    g.run("SceneComponent:K2_SetRelativeLocation", g.get("Figure"), NewLocation=g.op("MakeVector", Z=lift), bSweep=False, bTeleport=True)
    g.run("SceneComponent:K2_SetRelativeLocation", g.get("NameTag"),
          NewLocation=g.op("MakeVector", Z=g.op("Add_DoubleDouble", A=g.get("TagZ"), B=lift)), bSweep=False, bTeleport=True)
    facing = g.op("MakeRotator", Yaw=g.get("RideYaw"))
    for name in ("Figure",) + COMPONENTS:
        g.run("SceneComponent:K2_SetWorldRotation", g.get(name), NewRotation=facing, bSweep=False, bTeleport=True)


def motion_pose(g):
    """BP_LundenPeer.Motion's pose: a cyclist sits (the web's saddle pose), a scooter rider stands."""
    return g.op("SelectInt", A=1, B=g.get("Pose"), bPickA=g.op("EqualEqual_IntInt", A=g.get("RideKind"), B=1))


def riding(g):
    return g.op("Greater_IntInt", A=g.get("RideKind"), B=0)
