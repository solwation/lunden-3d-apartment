"""Install the local yard bicycle (#2357) and the other parked bicycles with parts of their own (#2702: the yard bikes)
in the existing generated world interaction level.

    run-python.ps1 tools/unreal-engine/python/build_yard_bicycle.py [--check]

Input: measurements.json interaction.yardBicycle (the bike by Hus L and the shared handling) and interaction.bicycles
(#2702: each yard, courtyard and bike-room bike's parked parts, home, rack exit and pick; export-yard-bicycle.js; the
courtyard and bike-room bikes share merged row meshes and are skipped), with bicycle-contract.json
(bicycle-contract.mjs: the web's mount, held-item, ground-contact and dismount rules). One BP_LundenYardBicycle per
bike: E with the view on it takes it out of its rack backwards (Player.mountBicycle), a held thing leaves the hand while
riding and comes back after a safe dismount (holdable.js stowBicycleHand / restoreBicycleHand), both wheels follow the
ground and the frame pitches between them (Player.bikeSupport, up to maxTilt), and E puts the rider down beside it where
there is safe ground (Player.bikeStanding); the bike stays where it was left until the level is loaded again.
#3033: each bike's ride copy is cut into its fixed frame and the pieces that turn (bicycle_parts.py: two wheels, the
crank and two pedals, each on a pivot at its hub / axle / pedal centre; meshes under YardBicycle/Parts), which the ride
turns every frame (yard_bicycle_ride.py TurnParts); the ride takes off over crests and lands (bicycleTakeoff), and E
with no safe side, or in the air, says "Här finns ingen säker plats att kliva av.".
#3226: the pieces forward of the head tube (fork, handlebar and grips, front fender, lamp) and the front wheel hang on a
steering pivot on the model's leaning axis (#3526), which the ride turns by stepBikeRide's steer (yard_bicycle_ride.py TurnSteer);
the first-person hands hold the turned grips (hand_motion.py SetBike is given the steered frame, SteerFrame).
#2357: the storage cages' bikes (interaction.bicycles area "storage", garage.storageBicycles) are taken out only while
their cage door stands open (Player.mountBicycle: the door wanted open and at least DOOR_OPEN rad from shut), leave
through it to their measured exit, and go back into the cage, parked as before, when the rider gets off
(restoreOnDismount, bike.restore).
Ends with LUNDEN_YARD_BICYCLE_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bicycle_parts as cut
import scooter_ride
import player_parts as pp
import ride_crash
import yard_bicycle_ride as ride
from build_interaction import DOOR, LISTENER, KIND_BUTTON, attach, box, interactable, visibility_pick, yaw
from build_network_peers import string_eq

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
SOURCE = "/Game/Lunden/Generated/omgivning/Level_omgivning"
SOURCES = {"omgivning": SOURCE, "gard": "/Game/Lunden/Generated/gard/Level_gard", "kvarteret": LEVEL}  # (#2314: kvarteret's copy)
CONTRACT = PROJECT.parents[1] / "tools/unreal-engine/bicycle-contract.json"
ALL = "bicycle:controller"  # #2702: every bike's controller (OWNER stays the Hus L bike's own, #2357)
TAG = "yard-bicycle:2357"
OWNER = "yard-bicycle:controller"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
LOADER = u.EditorLoadingAndSavingUtils
STAMP = "Lunden.YardBicycle"
ME = ride.ME
PITCH = -14.3  # the view's pitch on mounting (deg)
FALL_CM = 2000  # #3033: how far below a flying bike the ground is looked for (the web's support has no limit)
DOOR_OPEN = 0.2  # rad: a cage door must stand at least this far open to take its bike out (player.js mountBicycle)
SCOOTER = None  # #3040: the e-scooters' contract (build_scooters.py): their take-off, slow motion, chase camera, speedometer, eye


def use_blueprint(path, tag, stamp, pitch, scooter=None):
    """#2703: build another vehicle family's controller (build_scooters.py) with this ride: its Blueprint, actor tag,
    metadata stamp and mounting view pitch (#3040: and the scooter contract). The graphs read these module values while
    they are built."""
    global ME, TAG, STAMP, PITCH, SCOOTER
    ride.BLUEPRINT = path
    ride.ME = ME = pp.class_path(path) + ":"
    TAG, STAMP, PITCH, SCOOTER = tag, stamp, pitch, scooter


def marked(actor, name, role):
    if not actor:
        raise RuntimeError("Could not place " + name)
    actor.set_actor_label(name)
    actor.tags = [*actor.tags, u.Name(TAG), u.Name(role)]
    return actor


def source_model(bp):
    g, _ = pp.function(bp, "ShowRideModel", outputs=[("Ready", pp.BOOL)])
    first_ride = g.fork(g.branch(g.get("LeftSource")), 450)
    g.ret(Ready=True)
    g = first_ride
    g.run(ride.ARR + "Array_Clear", TargetArray=g.get("OriginalParts"))
    name, _, done = g.loop(g.get("PartTags"))
    source = g.node_of(ride.GAME + "GetAllActorsWithTag", Tag=name)
    found = pp.out(source, "OutActors")
    count = g.pure(ride.ARR + "Array_Length", TargetArray=found)
    g.branch(g.op("EqualEqual_IntInt", A=count, B=1))
    g.run(ride.ARR + "Array_Add", TargetArray=g.get("OriginalParts"), NewItem=g.item(found, 0))
    g = g.fork(done, 850)
    total = g.pure(ride.ARR + "Array_Length", TargetArray=g.get("OriginalParts"))
    wanted = g.pure(ride.ARR + "Array_Length", TargetArray=g.get("PartTags"))
    missing = g.fork(g.branch(g.op("EqualEqual_IntInt", A=total, B=wanted)), 1200)
    missing.ret(Ready=False)
    g.ret(Ready=True)


def show_copies(bp):
    g, _ = pp.function(bp, "DetachModel")
    parts, _, done = g.loop(g.get("OriginalParts"))
    g.run("Actor:SetActorHiddenInGame", parts, bNewHidden=True)
    g = g.fork(done, 450)
    clones, _, done = g.loop(g.get("RideParts"))
    g.run("Actor:SetActorHiddenInGame", clones, bNewHidden=False)
    g.fork(done, 850).set("LeftSource", True)


def cage_door(bp):
    """#2357: Open is true for a bike without a cage door; for a storage bike only while that door (the interactable
    tagged interact:<CageDoorId>) is wanted open and stands at least DOOR_OPEN from its shut rotation."""
    door = pp.class_path(DOOR)
    g, _ = pp.function(bp, "CageDoorOpen", outputs=[("Open", pp.BOOL)])
    caged = g.fork(g.branch(string_eq(g, g.get("CageDoorId"), "")), 450)
    g.ret(Open=True)
    g = caged
    name = g.pure("KismetStringLibrary:Conv_StringToName",
                  InString=g.pure("KismetStringLibrary:Concat_StrStr", A="interact:", B=g.get("CageDoorId")))
    found = pp.out(g.node_of(ride.GAME + "GetAllActorsWithTag", Tag=name), "OutActors")
    missing = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.pure(ride.ARR + "Array_Length", TargetArray=found), B=1)), 750)
    missing.ret(Open=False)
    typed = g.cast(g.item(found, 0), ["CastToActor"], u.Actor.static_class(), u.load_class(None, door))
    quat = lambda rotator: g.op("Conv_RotatorToQuaternion", InRot=rotator)
    apart = g.op("Quat_AngularDistance", A=quat(g.pure("Actor:K2_GetActorRotation", typed)),
                 B=quat(g.get("ClosedRotation", door, typed)))
    g.ret(Open=ride.both(g, g.get("TargetOpen", door, typed), ride.number(g, "GreaterEqual", apart, DOOR_OPEN)))


def restore_graph(bp):
    """#2357: bike.restore: a storage bike goes back into its cage as it stood: the parked parts show again, the ride copy
    hides, the pose, feet, heading and pick are its home's and its parking box is off (the cage holds it)."""
    g, _ = pp.function(bp, "RestoreHome")
    g.branch(g.get("Restore"))
    g.set("LeftSource", False)
    g.set("Feet", g.get("Home"))
    g.set("Heading", g.get("HomeHeading"))
    g.set("Pitch", 0)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Bike"), NewLocation=g.get("Home"),
          NewRotation=ride.rotation(g, g.get("HomeHeading")), bSweep=False, bTeleport=True)
    clones, _, done = g.loop(g.get("RideParts"))
    g.run("Actor:SetActorHiddenInGame", clones, bNewHidden=True)
    g = g.fork(done, 450)
    parts, _, done = g.loop(g.get("OriginalParts"))
    g.run("Actor:SetActorHiddenInGame", parts, bNewHidden=False)
    g = g.fork(done, 850)
    g.run("Actor:K2_SetActorLocation", g.get("Pick"), NewLocation=g.get("HomePick"), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorEnableCollision", g.get("Parking"), bNewActorEnableCollision=False)


def mount_graph(bp, spec):
    g, _ = pp.function(bp, "Mount")
    g.set("Controller", g.pure(ride.GAME + "GetPlayerController", PlayerIndex=0))
    owner = g.get("Controller")
    g.branch(ride.valid(g, owner))
    pawn = g.pure("Controller:K2_GetPawn", owner)
    character = g.cast(pawn, ("CastToCharacter",), u.Character.static_class())
    g.set("Rider", character)
    comp = g.get("CharacterMovement", ride.CHARACTER, character)
    g.set("Movement", comp)
    g.branch(g.pure("NavMovementComponent:IsMovingOnGround", comp))
    hand_path = pp.class_path(pp.HAND)
    hand = g.pure("Actor:GetComponentByClass", character, ComponentClass=hand_path)
    holding = pp.cast_component(g, hand, pp.HAND)
    g.set("Hand", holding)
    capsule = g.get("CapsuleComponent", ride.CHARACTER, character)
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", capsule)
    g.set("CentreHeight", ride.number(g, "Add", half, 2.5))
    reach = g.op("Vector_Distance", V1=ride.position(g), V2=ride.position(g, "Pick"))
    g.branch(ride.number(g, "LessEqual", reach, spec["motion"]["mountReach"]))
    g.branch(pp.out(g.run(ME + "CageDoorOpen"), "Open"))  # #2357: a storage bike only through its open cage door
    g.run(ride.ARR + "Array_Clear", TargetArray=g.get("TraceIgnore"))
    for name in ("Rider", "Pick"):
        g.run(ride.ARR + "Array_Add", TargetArray=g.get("TraceIgnore"), NewItem=g.get(name))
    # #2702: the rider's own body and what it carries (the avatar figures attached to the player) are not obstacles
    riders = g.pure("Actor:GetAttachedActors", g.get("Rider"), result="OutActors", bResetArray=True, bRecursivelyIncludeAttachedActors=True)
    g.run(ride.ARR + "Array_Append", TargetArray=g.get("TraceIgnore"), SourceArray=riders)
    g.branch(pp.out(g.run(ME + "ShowRideModel"), "Ready"))
    start = g.op("SelectVector", A=g.get("Feet"), B=g.get("Departure"), bPickA=g.get("LeftSource"))
    # The source departure lies outside the rack. Only the player sweeps to it;
    # the rack's combined collision stays active throughout extraction.
    g.run("Actor:SetActorEnableCollision", g.get("Parking"), bNewActorEnableCollision=False)
    # #2357: a storage bike leaves its cage through the mesh front as the web's extraction does (it ignores the cage's
    # segments and door): the rider is put at the exit unswept, and back where it stood if the exit is not safe
    g.set("MountFrom", ride.position(g))
    caged = g.op("Not_PreBool", A=string_eq(g, g.get("CageDoorId"), ""))
    through = g.fork(g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=caged, B=g.op("Not_PreBool", A=g.get("LeftSource"))))), g.y + 300)
    through.run("Actor:K2_SetActorLocation", through.get("Rider"), bSweep=False, bTeleport=True,
                NewLocation=ride.vector(through, "Add", through.get("Departure"), ride.vertical(through, through.get("CentreHeight"))))
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    pp.link(through.exec, pp.inp(after, "execute"))
    placed = g.run(ME + "TryRideStep", Feet=start, Angle=g.get("Heading"), H=0)
    refused = g.fork(g.branch(pp.out(placed, "Safe")), 800)
    refused.run("Actor:SetActorEnableCollision", refused.get("Parking"), bNewActorEnableCollision=refused.get("LeftSource"))
    refused.run("Actor:K2_SetActorLocation", refused.get("Rider"), NewLocation=refused.get("MountFrom"), bSweep=False, bTeleport=True)
    g.run(ME + "DetachModel")
    # #2702: a held thing leaves the hand while riding (stowBicycleHand); EndRide gives it back
    stow = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("Held", hand_path, g.get("Hand")), B=0)), g.y + 300)
    for name, source in (("StowIndex", "Held"), ("StowThing", "HeldActor"), ("StowBox", "HeldBox")):
        g.set(name, g.get(source, hand_path, g.get("Hand")))
    g.run(hand_path + ":HideHeld", g.get("Hand"))
    g.set("Stowed", True)
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    pp.link(stow.exec, pp.inp(after, "execute"))
    g.run("MovementComponent:StopMovementImmediately", comp)
    g.run("CharacterMovementComponent:SetMovementMode", comp, NewMovementMode="MOVE_None", NewCustomMode=0)
    g.run("Controller:SetIgnoreMoveInput", owner, bNewMoveInput=True)
    g.run("Controller:SetControlRotation", owner, NewRotation=ride.rotation(g, g.get("Heading"), PITCH))
    g.set("Speed", 0)
    g.set("SteerHeading", g.get("Heading"))  # #3226: the yaw rate is measured from here (bikeride.js: r.lastYaw ??= r.yaw)
    g.set("Active", True)
    if SCOOTER:
        g.run(ME + "ScooterMount")  # #3040: the standing rider's eye
    if TAG == "yard-bicycle:2357":
        # #2823: show both hands gripping the bicycle handlebar (src/hand.js bikeArms; scooters stay hand-free)
        # #3226: on the steered frame, so the hands stay on the turned grips
        g.run(hand_path + ":SetBike", g.get("Hand"), Bike=g.get("SteerFrame"))
    g.run("Actor:SetActorTickEnabled", bEnabled=True)
    g.run(ME + "RideView")


def steer_reset_graph(bp):
    """#3226 StraightenSteer: a bike left behind stands with its handlebar straight (the web places it without `anim`)."""
    g, _ = pp.function(bp, "StraightenSteer")
    g.set("SteerAngle", 0)
    g.set("RideYawRate", 0)
    g.branch(ride.valid(g, g.get("Steer")))
    g.run("Actor:K2_SetActorRelativeRotation", g.get("Steer"), NewRelativeRotation=ride.rotation(g, 0), bSweep=False, bTeleport=True)


def end_ride(bp):
    g, _ = pp.function(bp, "EndRide")
    g.branch(g.get("Active"))
    g.set("Active", False)
    g.set("Speed", 0)
    if SCOOTER:
        g.run(ME + "ScooterEnd")  # #3040: no slow motion or chase camera, the walking eye, the speedometer hidden
    # #3033: a new ride starts on the ground with the crank at rest
    for name, value in (("Airborne", False), ("Vy", 0), ("GroundVy", 0), ("CrankRate", 0), ("RideAccel", 0), ("Clear", 0)):
        g.set(name, value)
    g.run(ME + "StraightenSteer")
    g.run("Actor:SetActorTickEnabled", bEnabled=False)
    parked = ride.vector(g, "Add", g.get("Feet"), ride.xyz((0, 0, 55)))
    g.run("Actor:K2_SetActorLocation", g.get("Pick"), NewLocation=parked, bSweep=False, bTeleport=True)
    g.run("Actor:SetActorEnableCollision", g.get("Parking"), bNewActorEnableCollision=True)
    g.run(ME + "RestoreHome")  # #2357: a storage bike goes back into its cage (restoreOnDismount)
    g.branch(ride.valid(g, g.get("Movement")))
    g.run("CharacterMovementComponent:SetMovementMode", g.get("Movement"),
          NewMovementMode="MOVE_Walking", NewCustomMode=0)
    owner = g.get("Controller")
    g.branch(ride.valid(g, owner))
    g.run("Controller:SetIgnoreMoveInput", owner, bNewMoveInput=False)
    g.run("Controller:SetControlRotation", owner, NewRotation=ride.rotation(g, g.get("Heading")))
    if TAG == "yard-bicycle:2357":
        # #2823: release the bicycle handlebar grip on dismount (even when no held item was stowed)
        no_h = g.branch(ride.valid(g, g.get("Hand")))
        g.run(pp.class_path(pp.HAND) + ":SetBike", g.get("Hand"))
        m_sb = g.at(g.g.add_branch_node())
        pp.feed(m_sb, "Condition", True)
        g.step(m_sb, exec_out="then")
        pp.link(no_h, pp.inp(m_sb, "execute"))
    # #2702: the held thing back in the hand after a safe dismount (restoreBicycleHand)
    g.branch(g.get("Stowed"))
    g.set("Stowed", False)
    hand = g.get("Hand")
    g.branch(ride.valid(g, hand))
    g.branch(ride.valid(g, g.get("StowThing")))
    g.run(pp.class_path(pp.HAND) + ":Take", hand, Index=g.get("StowIndex"), Thing=g.get("StowThing"), Box=g.get("StowBox"))


def events(bp, spec):
    BP.compile_blueprint(bp)
    event = "OnInteractableChanged"
    if event in [str(graph) for graph in BP.list_graph_names(bp)]:
        editor = pp.GRAPH.get_graph_editor_by_name(bp, event)
    else:
        editor = pp.GRAPH.get_graph_editor(BP.add_function_override(bp, event))
    entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    source = pp.out(entry, "Source")
    g.branch(string_eq(g, pp.out(entry, "Id"), g.get("UseId")))
    g.branch(ride.valid(g, source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=TAG))
    now = g.pure(ride.GAME + "GetTimeSeconds")
    g.branch(ride.number(g, "GreaterEqual", now, g.get("NextUseAt")))
    g.set("NextUseAt", ride.number(g, "Add", now, .18))
    mount = g.fork(g.branch(g.get("Active")), 750)
    g.run(ME + "Dismount")
    if SCOOTER:
        # #3040: the screwdriver aimed at the hatch tunes instead of mounting (main.js: focused = tuneTarget)
        mount.branch(mount.op("Not_PreBool", A=pp.out(mount.run(ME + "TryTune"), "Started")))
    mount.run(ME + "Mount")

    g = pp.events(bp)
    pp.event(g, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run("Actor:SetActorTickEnabled", bEnabled=False)
    tick = pp.event(g, bp, "Event Tick", "ReceiveTick", 540)
    if SCOOTER:
        g.run(ME + "TuneFrame", Delta=pp.out(tick, "DeltaSeconds"))  # #3040: the hold at the hatch (Tuner.update)
    g.branch(g.get("Active"))
    g.run(ME + "RideFrame", Delta=pp.out(tick, "DeltaSeconds"))
    if SCOOTER:
        g.branch(g.get("Active"))  # (#3486: thrown off in this frame)
        g.run(ME + "ScooterFrame", Delta=pp.out(tick, "DeltaSeconds"))  # #3040 (main.js scooterFrame, real time)
    pp.event(g, bp, "Event EndPlay", "ReceiveEndPlay", 1060)
    g.run(ME + "EndRide")


def build_class(spec, digest, check):
    bp = ASSETS.load_asset(ride.BLUEPRINT) if ASSETS.does_asset_exist(ride.BLUEPRINT) else None
    saved = ASSETS.get_metadata_tag(bp, STAMP) if bp else "missing"
    if saved == digest:
        return bp.generated_class()
    if check:
        raise RuntimeError(f"Build {ride.BLUEPRINT} before checking it: {saved[:12]} != {digest[:12]}")
    if not bp:
        listener = u.load_class(None, pp.class_path(LISTENER))
        bp = BP.create_blueprint_asset_with_parent(ride.BLUEPRINT, listener) if listener else None
        if not bp:
            raise RuntimeError("The yard bicycle needs the stock interaction listener")
    else:
        pp.events(bp)
        names = [str(graph) for graph in BP.list_graph_names(bp)]
        if "OnInteractableChanged" in names:
            editor = pp.GRAPH.get_graph_editor_by_name(bp, "OnInteractableChanged")
            editor.remove_nodes([node for node in editor.list_all_nodes() if node.get_class().get_name() != "K2Node_FunctionEntry"])
        for name in names:
            if name not in ("EventGraph", "OnInteractableChanged", "UserConstructionScript"):
                BP.remove_function_graph(bp, name)
    obj = BP.get_object_reference_type
    pp.variables(bp, {
        "Active": pp.BOOL, "LeftSource": pp.BOOL, "Speed": pp.REAL, "LastSpeed": pp.REAL, "Step": pp.REAL,
        "CentreHeight": pp.REAL, "Heading": pp.REAL, "WantedHeading": pp.REAL, "NextUseAt": pp.REAL,
        "BeforeMove": pp.VEC, "Departure": pp.VEC, "Feet": pp.VEC, "PartTags": pp.array(pp.NAME),
        "Bike": obj(u.Actor.static_class()), "Pick": obj(u.Actor.static_class()), "Parking": obj(u.Actor.static_class()),
        "Rider": obj(u.Character.static_class()), "Controller": obj(u.PlayerController.static_class()),
        "Movement": obj(u.CharacterMovementComponent.static_class()), "TraceIgnore": pp.array(obj(u.Actor.static_class())),
        "RideParts": pp.array(obj(u.Actor.static_class())), "OriginalParts": pp.array(obj(u.Actor.static_class())),
        # #3033: the flight (Player.bikeStep), the substeps and the turning parts (bikeride.js stepBikeRide)
        "Airborne": pp.BOOL, "Vy": pp.REAL, "GroundVy": pp.REAL, "StepGroundVy": pp.REAL, "Launch": pp.REAL, "StepVy": pp.REAL,
        "StepY": pp.REAL, "StepAir": pp.BOOL, "StepAt": pp.VEC, "SubSteps": pp.INT, "SubTravel": pp.REAL, "SubTurn": pp.REAL,
        "SubH": pp.REAL, "Blocked": pp.BOOL, "StepAngle": pp.REAL, "Wheels": pp.array(obj(u.Actor.static_class())),
        "Crank": obj(u.Actor.static_class()), "Pedals": pp.array(obj(u.Actor.static_class())), "WheelAngle": pp.REAL,
        "CrankAngle": pp.REAL, "CrankRate": pp.REAL, "CrankWant": pp.REAL, "RideAccel": pp.REAL, "RideSlope": pp.REAL,
        "UseId": pp.STRING, "RearGround": pp.REAL, "FrontGround": pp.REAL, "Hand": obj(u.load_class(None, pp.class_path(pp.HAND))), "Stowed": pp.BOOL, "Pitch": pp.REAL, "StowIndex": pp.INT, "StowThing": obj(u.Actor.static_class()), "StowBox": obj(u.Actor.static_class()),
        "Clear": pp.REAL, "StepClear": pp.REAL,  # #3040
        # #3226: the steering pivot, the bike's frame turned with it (the hands' grips), the eased steer and yaw rate
        "Steer": obj(u.Actor.static_class()), "SteerFrame": obj(u.Actor.static_class()), "SteerAngle": pp.REAL,
        "RideYawRate": pp.REAL, "SteerHeading": pp.REAL,
        # #2357: a storage cage's bike: its door, and its home to go back to
        "CageDoorId": pp.STRING, "Restore": pp.BOOL, "Home": pp.VEC, "HomeHeading": pp.REAL, "HomePick": pp.VEC, "MountFrom": pp.VEC,
    })
    for name in ("Bike", "Pick", "Parking", "Feet", "Heading", "Departure", "RideParts", "PartTags", "UseId", "Stowed", "Pitch", "Active",
                 "Airborne", "Wheels", "Crank", "Pedals", "WheelAngle", "CrankAngle", "Speed", "Steer", "SteerFrame", "SteerAngle", "SteerHeading",
                 "CageDoorId", "Restore", "Home", "HomeHeading", "HomePick", "MountFrom"):
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    if SCOOTER:
        scooter_ride.install(bp, SCOOTER, scooter_ride.make_widget(SCOOTER))
    cage_door(bp)
    restore_graph(bp)
    steer_reset_graph(bp)
    end_ride(bp)
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    ground, motion = contract["ground"], contract["motion"]
    extra = {"wheelRear": ground["wheelRearCm"], "wheelFront": ground["wheelFrontCm"], "maxTilt": ground["maxTiltDeg"],
             "gravity": motion["gravityCm"], "still": motion["stillCm"], "airDrag": motion["airDrag"], "step": motion["stepCm"],
             "turnParts": contract["turn"]}
    # #3033: the bicycle's take-off over a crest; #3040: a scooter's with its own launch speed and lift cap
    extra["launch"] = {**{k: motion[k] for k in ("launchSpeedCm", "minLiftCm", "maxLiftCm", "contactGapCm", "airPitch")},
                       "fallCm": FALL_CM, **(SCOOTER["launch"] if SCOOTER else {})}
    if SCOOTER:
        extra["slowScale"] = SCOOTER["jump"]["scale"]
        # #3040: a tuned scooter's own motor, cap, brake, take-off lift and travel step (yard_bicycle_ride.profile)
        T = SCOOTER["tuned"]
        extra["tuned"] = {"speed": T["speedCm"], "reverse": T["reverseCm"], "pedal": T["pedalCm"], "brake": T["brakeCm"],
                          "cap": T["capCm"], "step": T["stepCm"], "maxLiftCm": T["maxLiftCm"]}
    ride.install(bp, {**spec, "motion": {**spec["motion"], **extra}}, count_cycle=SCOOTER is None)
    source_model(bp)
    show_copies(bp)
    mount_graph(bp, spec)
    events(bp, spec)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    ride_crash.vehicle_defaults(defaults)  # #3486
    ride.bell_defaults(defaults, u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))  # #3045
    if SCOOTER:
        scooter_ride.defaults(defaults, SCOOTER)  # #3040: the tool that tunes and its click
    ASSETS.set_metadata_tag(bp, STAMP, digest)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the yard bicycle Blueprint")
    return bp.generated_class()


def original_parts(actors, bikes):
    """Each bike's imported parked parts (mesh, pose, materials), from its zone's level."""
    found = {}
    for zone in dict.fromkeys(bike["zone"] for bike in bikes):
        if not LOADER.load_map(SOURCES[zone]):
            raise RuntimeError(f"Import {zone} before binding its parked bicycles")
        by_id = {actor.get_name(): actor for actor in actors.get_all_level_actors()}
        for bike in (b for b in bikes if b["zone"] == zone):
            existing = []
            for name in bike["parts"]:
                actor = by_id.get(name)
                mesh = actor.get_component_by_class(u.StaticMeshComponent) if actor else None
                if not mesh or not mesh.static_mesh or not actor.actor_has_tag(name):
                    raise RuntimeError(f"Missing existing imported bicycle part {name} of {bike['id']}")
                existing.append((mesh.static_mesh, mesh.get_world_transform(),
                                 [mesh.get_material(i) for i in range(mesh.get_num_materials())]))
            found[bike["id"]] = existing
    return found


def tags_of(bike):
    """The Hus L bike keeps #2357's tags; the others are named by their export id."""
    first = bike["id"] == "yard-bicycle-0"
    return ((lambda role: f"yard-bicycle:{role}") if first else (lambda role: f"bicycle:{bike['id']}:{role}")), first


def place(actors, bike, motion, cls, parts, pieces, digest):
    tag, first = tags_of(bike)
    label = f"Cykel {bike['webId']}"
    pose = marked(actors.spawn_actor_from_class(u.TriggerBox, u.Vector(*bike["home"]), yaw(bike["yaw"])),
                  label + " pose", tag("pose"))
    pose.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    pose.set_actor_enable_collision(False)
    x, y, z = bike["home"]
    half_length = max(-motion["rear"], motion["front"]) + motion["radius"]
    parking = box(actors, pose, label + " collision", tag("parking"),
                  (x, y, z + 49), (half_length, motion["radius"], 47), yaw(bike["yaw"]))
    marked(parking, label + " collision", tag("body"))
    parking_shape = parking.get_component_by_class(u.BoxComponent)
    parking_shape.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    parking_shape.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN, u.CollisionResponseType.ECR_BLOCK)
    parking.set_actor_enable_collision(False)
    # #3226: the steering pivot, and the bike's frame turned with it (the grips for the hands, the front wheel). #3526: the axis
    # leans back like the head tube: TurnSteer turns the pivot about its own upright axis, so a base under it holds the lean
    steer_base = marked(actors.spawn_actor_from_class(u.TriggerBox, cut.world(bike["home"], bike["yaw"], cut.STEER_PIVOT),
                                                      u.Rotator(roll=0, pitch=cut.STEER_TILT, yaw=bike["yaw"])),
                        f"{label} steering axis", tag("pivot-steer-axis"))
    steer = marked(actors.spawn_actor_from_class(u.TriggerBox, cut.world(bike["home"], bike["yaw"], cut.STEER_PIVOT), u.Rotator(roll=0, pitch=cut.STEER_TILT, yaw=bike["yaw"])),
                   f"{label} steer", tag("pivot-steer"))
    steer_frame = marked(actors.spawn_actor_from_class(u.TriggerBox, u.Vector(*bike["home"]), yaw(bike["yaw"])),
                         f"{label} steered frame", tag("steer-frame"))
    for actor, parent in ((steer_base, pose), (steer, steer_base), (steer_frame, steer)):
        actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        actor.set_actor_enable_collision(False)
        attach(actor, parent)
    # #3033: pivots at the hubs, the crank axle and the pedal centres (bicycle_parts.PIVOTS); the pedals hang on the crank,
    # #3226: the front wheel on the steered frame (upright at rest: TurnParts gives it only its own turn)
    pivots = {"steer": steer}
    for name, at in cut.PIVOTS.items():
        pivot = marked(actors.spawn_actor_from_class(u.TriggerBox, cut.world(bike["home"], bike["yaw"], at), yaw(bike["yaw"])),
                       f"{label} {name}", tag("pivot-" + name))
        pivot.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        pivot.set_actor_enable_collision(False)
        attach(pivot, pivots["crank"] if name.startswith("pedal") else steer_frame if name == "front" else pose)
        pivots[name] = pivot
    clones = []
    for index, ((_, transform, materials), split) in enumerate(zip(parts, pieces)):
        for kind, mesh in split:
            copy = marked(actors.spawn_actor_from_class(u.StaticMeshActor, transform.translation),
                          f"{label} mesh {index + 1} {kind}", tag(f"part-{index + 1}"))
            component = copy.static_mesh_component
            component.set_mobility(u.ComponentMobility.MOVABLE)
            component.set_static_mesh(mesh)
            copy.set_actor_transform(transform, False, True)
            component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            for slot, material in enumerate(materials):
                component.set_material(slot, material)
            copy.set_actor_hidden_in_game(True)
            attach(copy, pivots.get(kind, pose))
            clones.append(copy)
    button = u.load_class(None, pp.class_path(DOOR))
    if not button:
        raise RuntimeError("Build the normal E interaction before the yard bicycle")
    use = interactable(actors, button, bike["id"], KIND_BUTTON, bike["pick"], yaw(0), TargetOpen=False, Seconds=.1)
    marked(use, "Cykla", tag("use"))
    pick = visibility_pick(actors, use, "Cykla | E", tag("pick"), bike["pick"], (7, 27, 29), yaw(0))
    marked(pick, "Cykla | E", tag("pick-surface"))
    actor = marked(actors.spawn_actor_from_class(cls, u.Vector(*bike["home"])),
                   "Cykelgård vid Hus L" if first else label, OWNER if first else ALL)
    actor.tags = [*actor.tags, u.Name(ALL), u.Name(f"bicycle:{bike['id']}"), u.Name(f"bicycle-area:{bike['area']}"), u.Name(digest)]
    actor.set_editor_properties({"Bike": pose, "Pick": pick, "Parking": parking, "RideParts": clones, "PartTags": bike["parts"],
                                 "Feet": u.Vector(*bike["home"]), "Heading": bike["yaw"], "UseId": bike["id"],
                                 "Departure": u.Vector(*bike["departure"]),
                                 "Wheels": [pivots["rear"], pivots["front"]], "Crank": pivots["crank"],
                                 "Pedals": [pivots["pedal-up"], pivots["pedal-down"]], "Steer": steer, "SteerFrame": steer_frame,
                                 "CageDoorId": bike.get("cageDoor") or "", "Restore": bool(bike.get("restore")),
                                 "Home": u.Vector(*bike["home"]), "HomeHeading": bike["yaw"], "HomePick": u.Vector(*bike["pick"])})
    return actor_count(pieces)


def actor_count(pieces):
    """pose, parking, use, pick and controller, the pivots (#3226: and the steering axis, pivot and frame) and one copy per
    piece of every part"""
    return 8 + len(cut.PIVOTS) + sum(len(split) for split in pieces)


def cut_parts(bikes, parts, check):
    """#3033: each bike's parts as [(class, mesh)]: a part that does not turn keeps its imported mesh, the others are cut
    into one mesh per class (a part shared by several yard bikes is cut once)."""
    made, out = {}, {}
    # every part is classified before any mesh is cut
    splits = {(bike["id"], mesh.get_path_name()): cut.split(mesh, transform, bike["home"], bike["yaw"])
              for bike in bikes for mesh, transform, _ in parts[bike["id"]]}
    for bike in bikes:
        rows = []
        for mesh, transform, _ in parts[bike["id"]]:
            classes = splits[(bike["id"], mesh.get_path_name())]
            if len(classes) == 1:
                rows.append([(next(iter(classes)), mesh)])
                continue
            row = []
            for kind in cut.CLASSES:
                if kind not in classes:
                    continue
                key = (mesh.get_path_name(), kind)
                if key not in made:
                    made[key] = (sorted(classes[kind]), cut.build_mesh(mesh, f"{ride.FOLDER}/Parts/SM_{mesh.get_name()}_{kind.replace('-', '_')}",
                                                                       classes[kind], check))
                elif made[key][0] != sorted(classes[kind]):
                    raise RuntimeError(f"{bike['id']}: the shared part {mesh.get_name()} cuts differently")
                row.append((kind, made[key][1]))
            rows.append(row)
        turning = {kind for row in rows for kind, _ in row}
        if not {"rear", "front", "crank", "steer"} <= turning:
            raise RuntimeError(f"{bike['id']}: no wheels, crank or handlebar found in its parts ({sorted(turning)})")
        out[bike["id"]] = rows
    u.log(f"LUNDEN_YARD_BICYCLE_STEER " + json.dumps({b: sum(1 for row in rows for kind, _ in row if kind == "steer") for b, rows in out.items()}))
    return out


def build(check=False):
    interaction = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
    spec = interaction["yardBicycle"]
    bikes = interaction.get("bicycles") or [{**{k: spec[k] for k in ("id", "webId", "rack", "parts", "home", "yaw", "pick", "departure")},
                                             "area": "yard", "zone": "omgivning"}]
    # Older exports put several bikes in the same rack-row node. Bind only bikes
    # with independent parts so a ride never drags the rest of the rack along.
    uses = {}
    for bike in bikes:
        for part in bike["parts"]:
            uses[part] = uses.get(part, 0) + 1
    shared = [b["id"] for b in bikes if any(uses[p] > 1 for p in b["parts"])]
    bikes = [b for b in bikes if b["id"] not in shared]
    if not any(b["id"] == spec["id"] for b in bikes):
        raise RuntimeError("The Hus L bicycle is missing from interaction.bicycles")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    parts = original_parts(actors, bikes)
    stamp = hashlib.sha256(json.dumps([spec, bikes], sort_keys=True).encode())
    stamp.update(CONTRACT.read_bytes().replace(b"\r\n", b"\n"))
    stamp.update(ride_crash.stamp_bytes())  # #3486
    for path in (Path(__file__), Path(ride.__file__), Path(cut.__file__), cut.CONTRACT, Path(ride.peer_bell.__file__)):
        stamp.update(path.read_bytes().replace(b"\r\n", b"\n"))
    for bike in bikes:
        for mesh, transform, materials in parts[bike["id"]]:
            position, rotation, scale = transform.translation, transform.rotation, transform.scale3d
            pose = [position.x, position.y, position.z, rotation.x, rotation.y, rotation.z, rotation.w,
                    scale.x, scale.y, scale.z]
            signature = (mesh.get_path_name(), pose, [m.get_path_name() if m else None for m in materials])
            stamp.update(json.dumps(signature).encode())
    digest = stamp.hexdigest()
    cls = build_class(spec, digest, check)
    world = LOADER.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the stock world interaction level before adding the yard bicycle")
    current = [actor for actor in actors.get_all_level_actors() if actor.actor_has_tag(TAG)]
    mounts = [actor for actor in current if actor.actor_has_tag(ALL)]
    exact = (len(mounts) == len(bikes) and all(m.actor_has_tag(digest) and m.get_class() == cls for m in mounts))
    pieces = cut_parts(bikes, parts, check or exact)
    expected = sum(actor_count(pieces[b["id"]]) for b in bikes)
    exact = (len(current) == expected and len(mounts) == len(bikes) and all(m.actor_has_tag(digest) and m.get_class() == cls for m in mounts))
    if not exact:
        if check:
            raise RuntimeError("The ordinary world interaction level must bind the exact parked bicycles")
        for actor in current:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old parked bicycles")
        placed = sum(place(actors, bike, spec["motion"], cls, parts[bike["id"]], pieces[bike["id"]], digest) for bike in bikes)
        if placed != expected:
            raise RuntimeError(f"Placed {placed} bicycle actors, expected {expected}")
        if not LOADER.save_map(world, LEVEL):
            raise RuntimeError("Could not save the generated yard bicycle placements")
    areas = {}
    for bike in bikes:
        areas[bike["area"]] = areas.get(bike["area"], 0) + 1
    u.log(f"LUNDEN_YARD_BICYCLE_OK source={spec['webId']} bikes={len(bikes)} areas={json.dumps(areas, sort_keys=True)} "
          f"waiting={len(shared)} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
