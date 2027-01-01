"""Our car (#3039, src/car.js): the white Renault Megane that lives in its stall in the garage, is called out to our door by
the key in the hall's key cabinet and sent back by it, with doors that open while it stands and front seats to sit in.

    run-python.ps1 tools/unreal-engine/python/build_car.py [--check]

Inputs: measurements.json interaction.car (export-car.js: the model's parts and what each hangs on, the doors' hinges,
the wheels' hubs, the seats, the four routes sampled by the web's own route/place, the speeds, the key and the garage
door's opening) and the imported model zone (import_world.py --zones car-model). Generated: BP_LundenCar
(/Game/Lunden/Generated/Car) and, in Level_kvarteret_interaction (tag car:3039), the car with its parts on the body, four
door pivots and four wheel hubs, its parked collision, an E button on each door and one on the key.

The Blueprint follows car.js:
  - Call() (the key; #3229: E opens the key cabinet's door, a storage row, and the key inside is pressable once it is
    open, keycabinet.js keyReachable): in the stall it backs out and
    drives the garage route to our door (`arrival` via the garage); parked at the door it shuts any open door first and then drives back into the stall
    (`departure`); while it drives the key does nothing.
  - Drive(): `update`'s speed rule (cruise, the stop at the end, the slow reverse out of the stall to its cusp, slow in
    the garage and by its door, the wait for the garage door, never into the visitor), the wheels turning by the travel,
    and the garage control told where it is (SetVehicleState: inOpening, wantsDoor, the open request ahead).
  - Place(): the pose at distance D, between the exported points (their yaw per segment as `at`, the axles' pitch).
  - Doors: E toggles a door while the car stands (`toggleDoor`); the doors swing eased (dt * 7).
  - Sounds (#3229, car_audio.py): sfx.evHum while it drives (the whine's pitch and the tyres' level follow the speed),
    sfx.carBeep on every press of the key, sfx.carDoor as a door opens or shuts (also the doors the key shuts).
  - Lamps (#3229, car.js updateLamps, carlights.js): the LED strips, tail lamps (brighter on braking), blinkers (twice as
    it sets off and stops) and reverse lenses through the parts' EmissiveStrength / visibility, eased as easeLamp; for the
    web's glow decal on the road real lights: two headlight spots at night while it drives, a red and a white light
    behind on braking and reversing (#2952: Unreal lights the road itself).
  - The steering wheel (#3229, #2146 driveFeel) turns to the exported wheelAngle of the route at D, eased, and centres
    when it stands.
  - Seats: the two front seats join the player's rest spots (BPC_LundenRest), offered while their door is open (the
    driver's not while Olof drives it, #599); seated, the player rides along and gets up beside the door.
Ends with LUNDEN_CAR_OK.
"""

import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import build_network as net  # noqa: E402
import build_car_radio  # noqa: E402
from build_stats import count_function  # noqa: E402  #2876
import build_olof  # noqa: E402
import car_audio  # noqa: E402
import garage_control  # noqa: E402
import river_fishing_input as inputs  # noqa: E402
from build_interaction import DOOR, KIND_BUTTON, attach, box, interactable, visibility_pick, yaw  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
PATH = "/Game/Lunden/Generated/Car/BP_LundenCar"
ME = pp.class_path(PATH) + ":"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
TAG = "car:3039"
STAMP = "Lunden.Car"
ASSETS, BP, LOADER = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.EditorLoadingAndSavingUtils
A, K, M, G = "KismetArrayLibrary:", "KismetSystemLibrary:", "KismetMathLibrary:", "GameplayStatics:"
REST = inputs.REST
NET = pp.class_path(net.COMPONENT)
DOOR_CLASS = pp.class_path(DOOR)
CONTROL = pp.class_path(garage_control.PATH)
BODY = build_olof.contract()["drive"]  # #3097: OLOF_DRIVE's `span` (m) and `bodyEase` (1/s)
GARAGE, ARRIVING, PARKED, LEAVING = 0, 1, 2, 3  # car.js state 'garage', 'arriving', 'parked', 'leaving'
FAR = "0,0,-1000000"  # an aim point out of every reach: the seat is not offered
SIT_EYE = 72.0  # cm, REST.sitEye: the seated eye over the cushion, so the sitting root is this far below it
EXIT_SIDE = 60.0  # cm beyond the car's side where a passenger gets up (*assumption*: the web's rest exit is its own)
EXITS = 3  # per seat: beside its door, else behind or in front of the car (its stall is narrow: a wall may be beside it)
KEY_FRONT = 1.0  # cm in front of the key (web +z = Unreal +Y): its E box on the fob, behind the cabinet's door (#3229)
KEY_BOX = (3.0, 2.5, 5.0)  # cm half sizes round the fob and its ring (keycabinet.js CarKey: 3.4 x 5.8 cm, *assumption*)
KEY_REACH = 0.2  # rad: the cabinet's door within this of open is keyReachable's t > 0.8 (smoothstep 0.896 of 110 degrees)
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
SAVE_EVERY = 2.0  # s: while it drives (src/main.js saveSession every ~2 s); standing, only a change is written
SAVE_KEY = "l1007.car."  # KitchenValues rows of the player's save: state, d (cm), v (cm/s), shut, door.0-3 (#3229)
CABINET = "nyckelskåpet"  # the key cabinet's storage row (export-interaction-motion.js keyCabinetTargets)
DOOR_SLAB = 6.0  # cm half thickness of a door's E box (*assumption*: the panel and its handle)
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
LAMP_KINDS = ("led", "tail", "blink", "reverse")
# #3229: the lights Unreal adds for the web's glow decal (carlights.js buildCarGlow). All *assumption*s by eye: the web has
# no light source, only the decal (beam 9 m, the red and white pools behind).
HEAD_CD, HEAD_INNER, HEAD_OUTER, HEAD_PITCH = 160.0, 14.0, 30.0, -5.0  # per headlight: candela, cone degrees, aimed down
HEAD_AT = (-12.0, 72.0)  # cm: behind the nose, over the road
BRAKE_CD, REVERSE_CD = 5.0, 8.0  # the red light behind at full braking, the white one reversing
TAIL_LIGHT_AT = (35.0, 80.0)  # cm: behind the tail, over the road
FAR_LIGHT = 2600.0  # cm attenuation radius of the headlights (the beam's 9 m on the web, the rest a fade)
NEAR_LIGHT = 450.0
CURSOR_STEPS = 32  # route points the cursor may pass in one frame (dt is capped at 0.1 s: < 1 m at cruise)
RESTORE_PLACES = 40  # calls of Place that walk the cursor to a saved D: 40 x 32 points (the longest route has 978)
ROUTE = ("Loc", "Yaw", "Pitch", "InGarage", "Dist", "Steer", "Curve")
FUNCTIONS = ("CountStat", "SetRoute", "Place", "Leave", "Call", "Blocked", "GateOpen", "Drive", "Doors", "Poll", "Inject", "Seats",
             "DoorSound", "SoundHum", "Feel", "Lamps", "Reach", "Keep", "Restore")
SOUNDS = tuple(effect + "Sound" for effect in car_audio.EFFECTS)


def obj(path):
    return BP.get_object_reference_type(u.load_class(None, path))


def variables(spec):
    door, ctl = obj(DOOR_CLASS), obj(CONTROL)
    v = {
        "State": pp.INT, "D": pp.REAL, "Speed": pp.REAL, "Cursor": pp.INT, "Length": pp.REAL, "RevEnd": pp.REAL, "Door": pp.REAL,
        "Wheel": pp.REAL, "Olof": pp.BOOL, "Aboard": pp.BOOL, "LeaveWhenShut": pp.BOOL, "LastYaw": pp.REAL,
        "SpeedMax": pp.REAL, "Brake": pp.REAL, "Slow": pp.REAL, "WheelR": pp.REAL, "HalfLength": pp.REAL, "HalfWidth": pp.REAL,
        "GateX": pp.REAL, "GateY0": pp.REAL, "GateY1": pp.REAL, "Control": ctl,
        "DoorPivots": pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())), "DoorButtons": pp.array(door),
        "DoorSeen": pp.array(pp.INT), "DoorTarget": pp.array(pp.REAL), "DoorAngle": pp.array(pp.REAL),
        "DoorOpenYaw": pp.array(pp.REAL), "WheelPivots": pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())),
        "Body": pp.BP.get_object_reference_type(u.Actor.static_class()), "KeyButton": door, "KeySeen": pp.INT,
        "Cabinet": door, "CabinetTag": pp.NAME, "KeyPick": pp.BP.get_object_reference_type(u.Actor.static_class()), "KeyReach": pp.BOOL, "CabinetAt": pp.REAL,
        "SeatEyeLocal": pp.array(pp.VEC), "SeatExitLocal": pp.array(pp.VEC), "SeatDoor": pp.array(pp.INT),
        "SeatDriver": pp.array(pp.BOOL), "SeatName": pp.array(pp.STRING), "SeatItem": pp.array(pp.STRING),
        "FirstSeat": pp.INT, "FirstExit": pp.INT, "InjectedPawn": pp.BP.get_object_reference_type(u.Pawn.static_class()),
        "Calls": pp.INT, "Arrivals": pp.INT, "Returns": pp.INT, "DoorToggles": pp.INT, "Rides": pp.REAL,
        # #3229: the sounds (Humming the state and HumHz / TyreGain the web's move() targets eased; Whine / Tyres the
        # loops, None with -nosound), and what was played for the tests
        **{name: pp.BP.get_object_reference_type(u.SoundBase) for name in SOUNDS},
        "Whine": pp.BP.get_object_reference_type(u.AudioComponent), "Tyres": pp.BP.get_object_reference_type(u.AudioComponent),
        "Humming": pp.BOOL, "HumHz": pp.REAL, "TyreGain": pp.REAL, "HumStarts": pp.INT, "Beeps": pp.INT,
        "DoorOpenSounds": pp.INT, "DoorShutSounds": pp.INT,
        # #3229: the lamps (levels 0..1 as car.js this.lamps, BlinkT its blinkT) and the steering wheel (degrees)
        "LampMeshes": pp.array(pp.BP.get_object_reference_type(u.StaticMeshComponent)), "LampKinds": pp.array(pp.INT),
        "HeadBeams": pp.array(pp.BP.get_object_reference_type(u.LightComponent)),
        "BrakeGlow": pp.BP.get_object_reference_type(u.LightComponent), "ReverseGlow": pp.BP.get_object_reference_type(u.LightComponent),
        "HeadLevel": pp.REAL, "PrevSpeed": pp.REAL, "BrakeLevel": pp.REAL, "ReverseLevel": pp.REAL, "Decel": pp.REAL, "BlinkT": pp.REAL,
        "Night": pp.BOOL, "Reversing": pp.BOOL, "LedStrength": pp.REAL, "TailStrength": pp.REAL, "BlinkStrength": pp.REAL,
        "SteerPivot": pp.BP.get_object_reference_type(u.Actor.static_class()), "SteerAxis": pp.VEC, "SteerAngle": pp.REAL,
        "SteerHere": pp.REAL,
        # #3097: what Olof feels (car.js driveFeel): m/s² along the car's front (+ starting) and of cornering (+ a left bend)
        "CurveHere": pp.REAL, "Accel": pp.REAL, "Lateral": pp.REAL,
        # #3229: the save (keep.js car): the player it was read for, and what was last written
        "Profile": pp.STRING, "Loaded": pp.BOOL, "SavedSig": pp.REAL, "NextSave": pp.REAL, "Saves": pp.INT,
    }
    for prefix in ("Out", "In", ""):
        v.update({prefix + "Loc": pp.array(pp.VEC), prefix + "Yaw": pp.array(pp.REAL), prefix + "Pitch": pp.array(pp.REAL),
                  prefix + "InGarage": pp.array(pp.BOOL), prefix + "Dist": pp.array(pp.REAL),
                  prefix + "Steer": pp.array(pp.REAL), prefix + "Curve": pp.array(pp.REAL)})
    for prefix in ("Out", "In"):
        v.update({prefix + "Length": pp.REAL, prefix + "RevEnd": pp.REAL, prefix + "Door": pp.REAL})
    return v


def fresh_blueprint():
    if ASSETS.does_asset_exist(PATH):
        bp = ASSETS.load_asset(PATH)
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for name in FUNCTIONS:
            if BP.find_graph(bp, name):
                BP.remove_function_graph(bp, name)
        BP.compile_blueprint(bp)
        return bp
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor)
    folder, name = PATH.rsplit("/", 1)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create " + PATH)
    return bp


def sel(g, a, b, pick_a):
    return g.op("SelectFloat", A=a, B=b, bPickA=pick_a)


def mn(g, a, b):
    return g.op("FMin", A=a, B=b)


def mx(g, a, b):
    return g.op("FMax", A=a, B=b)


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def lt(g, a, b):
    return g.op("Less_DoubleDouble", A=a, B=b)


def gt(g, a, b):
    return g.op("Greater_DoubleDouble", A=a, B=b)


def both(g, *c):
    out = c[0]
    for x in c[1:]:
        out = g.op("BooleanAND", A=out, B=x)
    return out


def either(g, *c):
    out = c[0]
    for x in c[1:]:
        out = g.op("BooleanOR", A=out, B=x)
    return out


def state_is(g, *states):
    return either(g, *(g.op("EqualEqual_IntInt", A=g.get("State"), B=s) for s in states))


def put(g, array, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def at(g, array, index):
    return g.item(g.get(array), index)


def merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def due(g, var, every=1.0):
    """#3318: continue at most once per `every` game seconds (sets `var`, the next allowed time); returns the skip pin."""
    now = g.pure("GameplayStatics:GetTimeSeconds")
    skip = g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get(var)))
    g.set(var, g.op("Add_DoubleDouble", A=now, B=every))
    return skip


def signature_of(g):
    """What a standing car's save depends on, as one number: the state, the asked departure and the four doors."""
    total = add(g, g.op("Conv_IntToDouble", InInt=g.get("State")), sel(g, 10.0, 0.0, g.get("LeaveWhenShut")))
    for i in range(4):
        total = add(g, total, mul(g, at(g, "DoorTarget", i), 100.0 * 2 ** i))
    return total


def save_functions(bp):
    """keep.js `car` with car.js saveState / loadState (#277): the state, the place on its route, the speed, the doors and
    whether it goes once they are shut. *Deviations:* the radio is not ported and the garage door is not saved, so a car
    saved in or just short of the door's opening waits before the door, which then opens for it as usual."""
    # Keep(): written at once when the standing car changes, and every SAVE_EVERY s while it drives
    g, _ = pp.function(bp, "Keep")
    g.branch(g.get("Loaded"))
    now = g.pure(G + "GetTimeSeconds")
    changed = g.op("NotEqual_DoubleDouble", A=signature_of(g), B=g.get("SavedSig"))
    due = both(g, state_is(g, ARRIVING, LEAVING), g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextSave")))
    g.branch(either(g, changed, due))
    g.set("SavedSig", signature_of(g))
    g.set("NextSave", add(g, now, SAVE_EVERY))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    row = g.get("KitchenValues", SAVE, saved)
    values = {"state": g.op("Conv_IntToDouble", InInt=g.get("State")), "d": g.get("D"), "v": g.get("Speed"),
              "shut": sel(g, 1.0, 0.0, g.get("LeaveWhenShut")), **{f"door.{i}": at(g, "DoorTarget", i) for i in range(4)}}
    for name, value in values.items():
        g.run(MAP + "Map_Add", TargetMap=row, Key=SAVE_KEY + name, Value=value)
    g.run(LIBRARY + ":WriteSave", Save=saved)
    g.set("Saves", g.op("Add_IntInt", A=g.get("Saves"), B=1))

    # Restore(): at BeginPlay; a save without the rows reads as 0: in its stall with the doors shut
    g, _ = pp.function(bp, "Restore")
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    row = g.get("KitchenValues", SAVE, saved)

    def value(name):
        return pp.out(g.node_of(MAP + "Map_Find", TargetMap=row, Key=SAVE_KEY + name), "Value")
    g.set("State", g.op("Clamp", Value=g.op("Round", A=value("state")), Min=GARAGE, Max=LEAVING))
    standing = state_is(g, GARAGE, PARKED)
    g.set("LeaveWhenShut", both(g, standing, gt(g, value("shut"), 0.5)))
    for i in range(4):
        put(g, "DoorTarget", i, sel(g, 1.0, 0.0, both(g, standing, gt(g, value(f"door.{i}"), 0.5))))
        put(g, "DoorAngle", i, at(g, "DoorTarget", i))
    home = g.branch(g.op("Not_PreBool", A=state_is(g, GARAGE)))
    g.set("Olof", True)
    g.run(ME + "SetRoute", Leaving=state_is(g, LEAVING))
    parked = state_is(g, PARKED)
    g.set("D", sel(g, g.get("Length"), g.op("FClamp", Value=value("d"), Min=0, Max=g.get("Length")), parked))
    g.set("Speed", sel(g, 0.0, g.op("FClamp", Value=value("v"), Min=0, Max=g.get("SpeedMax")), parked))
    before = sub(g, g.get("Door"), add(g, g.get("HalfLength"), 150.0))
    clear = g.branch(both(g, state_is(g, ARRIVING, LEAVING), g.op("GreaterEqual_DoubleDouble", A=g.get("Door"), B=0), gt(g, g.get("D"), before),
                          lt(g, g.get("D"), add(g, g.get("Door"), add(g, g.get("HalfLength"), 150.0)))))
    g.set("D", mx(g, before, 0.0))
    g.set("Speed", 0.0)
    g = merge(g, [g.exec, clear], 400)
    _, done = g.count(1, RESTORE_PLACES)  # (Place moves the cursor at most CURSOR_STEPS points a call)
    g.run(ME + "Place")
    g.exec = done
    g = merge(g, [g.exec, home], 800)
    g.set("SavedSig", signature_of(g))
    g.set("Loaded", True)


def build_functions(bp, spec):
    global LAMP, BLINK_TIME, STEER_EASE
    LAMP = spec["lamps"]
    BLINK_TIME, STEER_EASE = float(LAMP["blinkTime"]), float(spec["steering"]["ease"])
    lamp_kinds = [LAMP_KINDS.index(row["lamp"]) for row in spec["parts"] if row.get("lamp")]
    # DoorSound(Index, Opening): sfx.carDoor at the door's hinge (car.js toggleDoor)
    g, p = pp.function(bp, "DoorSound", [("Index", pp.INT), ("Opening", pp.BOOL)])
    hinge = g.pure("Actor:K2_GetActorLocation", target=at(g, "DoorPivots", p["Index"]))
    shutting = g.branch(p["Opening"])
    g.run(G + "PlaySoundAtLocation", Sound=g.get("DoorOpenSound"), Location=hinge)
    g.set("DoorOpenSounds", g.op("Add_IntInt", A=g.get("DoorOpenSounds"), B=1))
    h = g.fork(shutting, 400)
    h.run(G + "PlaySoundAtLocation", Sound=h.get("DoorShutSound"),
          Location=h.pure("Actor:K2_GetActorLocation", target=at(h, "DoorPivots", p["Index"])))
    h.set("DoorShutSounds", h.op("Add_IntInt", A=h.get("DoorShutSounds"), B=1))

    # SetRoute(Leaving): the working route is the departure (into the stall) or the arrival (out of it to our door)
    g, p = pp.function(bp, "SetRoute", [("Leaving", pp.BOOL)])
    arrive = g.branch(p["Leaving"])
    for chain, prefix in ((g, "In"), (g.fork(arrive, 600), "Out")):
        for name in ROUTE:
            chain.set(name, chain.get(prefix + name))
        for name in ("Length", "RevEnd", "Door"):
            chain.set(name, chain.get(prefix + name))
        chain.set("Cursor", 1)

    # Place(): car.js place at D (at(): the segment's yaw, here with the exported pitch and height between the points)
    g, _ = pp.function(bp, "Place")
    last = g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Dist")), B=1)
    g.branch(g.op("Greater_IntInt", A=last, B=0))
    _, done = g.count(1, CURSOR_STEPS)
    body = g
    body.branch(both(body, body.op("Less_IntInt", A=body.get("Cursor"), B=last), lt(body, at(body, "Dist", body.get("Cursor")), body.get("D"))))
    body.set("Cursor", body.op("Add_IntInt", A=body.get("Cursor"), B=1))
    g = g.fork(done, 500)
    k = g.op("Max", A=g.op("Min", A=g.get("Cursor"), B=last), B=1)
    j = g.op("Subtract_IntInt", A=k, B=1)
    a, b = at(g, "Dist", j), at(g, "Dist", k)
    t = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=sub(g, g.get("D"), a), B=mx(g, sub(g, b, a), 0.001)), Min=0, Max=1)
    where = g.op("VLerp", A=at(g, "Loc", j), B=at(g, "Loc", k), Alpha=t)
    pitch = g.op("Lerp", A=at(g, "Pitch", j), B=at(g, "Pitch", k), Alpha=t)
    g.set("SteerHere", g.op("Lerp", A=at(g, "Steer", j), B=at(g, "Steer", k), Alpha=t))  # #3229
    g.set("CurveHere", g.op("Lerp", A=at(g, "Curve", j), B=at(g, "Curve", k), Alpha=t))  # #3097
    g.run("Actor:K2_SetActorLocationAndRotation", NewLocation=where,
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=pitch, Yaw=at(g, "Yaw", k)), bSweep=False, bTeleport=True)

    # Leave(): car.js leave: from the stall out to our door, or from our door back into the stall
    g, _ = pp.function(bp, "Leave")
    home = g.branch(state_is(g, GARAGE))
    g.run(ME + "SetRoute", Leaving=False)
    g.set("State", ARRIVING)
    g.set("Olof", True)  # #599: Olof takes the wheel as it comes out (main.js olofDriver.show)
    g = merge(g, [g.exec], 300)
    h = g.fork(home, 600)
    h.branch(state_is(h, PARKED))
    h.run(ME + "SetRoute", Leaving=True)
    h.set("State", LEAVING)
    h = merge(h, [h.exec], 900)
    for chain in (g, h):
        chain.set("D", 0.0)
        chain.set("Speed", 0.0)
        chain.set("BlinkT", BLINK_TIME)  # #3229: car.js leave blinks as it sets off
        chain.run(ME + "Place")

    count_function(bp)  # #2876: CountStat(Key, Amount), the statistics' `car` (main.js: the key's press bumps 'car')
    # Call(): the key (car.js call): standing, shut any open door first (then it goes), else go; driving: nothing
    g, _ = pp.function(bp, "Call")
    g.set("Calls", g.op("Add_IntInt", A=g.get("Calls"), B=1))
    g.branch(state_is(g, GARAGE, PARKED))
    shut = g.branch(both(g, *(g.op("LessEqual_DoubleDouble", A=at(g, "DoorTarget", i), B=0) for i in range(4))))
    g.run(ME + "Leave")
    s = g.fork(shut, 400)
    for i in range(4):
        shut_already = s.branch(gt(s, at(s, "DoorTarget", i), 0))
        s.run(ME + "DoorSound", Index=i, Opening=False)  # car.js call: toggleDoor on each open door (#3229)
        put(s, "DoorTarget", i, 0.0)
        s = merge(s, [s.exec, shut_already], 400 + 300 * (i + 1))
    s.set("LeaveWhenShut", True)

    # Blocked() -> Yes: the visitor just ahead along the way it drives (car.js blocked: within the car's half length,
    # 3 m and the stopping distance at 1.5 brake, its half width and 0.6 m; one of them up on the courtyard does not count)
    g, _ = pp.function(bp, "Blocked", outputs=[("Yes", pp.BOOL)])
    who = inputs.pawn(g)
    no = g.branch(inputs.valid(g, who))
    rest = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=REST)
    g.branch(inputs.valid(g, rest))
    typed = g.cast(rest, ["CastToActorComponent"], u.ActorComponent.static_class(), u.load_class(None, REST))
    spot = g.get("Spot", REST, typed)
    mine = both(g, g.op("GreaterEqual_IntInt", A=spot, B=g.get("FirstSeat")), g.op("GreaterEqual_IntInt", A=g.get("FirstSeat"), B=0),
                g.op("Less_IntInt", A=spot, B=g.op("Add_IntInt", A=g.get("FirstSeat"), B=2)))
    offset = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=who), B=g.pure("Actor:K2_GetActorLocation"))
    back = lt(g, g.get("D"), g.get("RevEnd"))
    ahead_dir = g.op("Multiply_VectorFloat", A=g.pure("Actor:GetActorForwardVector"), B=sel(g, -1.0, 1.0, back))
    along = g.op("Dot_VectorVector", A=offset, B=ahead_dir)
    side = g.op("Abs", A=g.op("Dot_VectorVector", A=offset, B=g.pure("Actor:GetActorRightVector")))
    up = g.op("Abs", A=inputs.z(g, offset))
    stopping = g.op("Divide_DoubleDouble", A=mul(g, g.get("Speed"), g.get("Speed")), B=mul(g, g.get("Brake"), 3.0))
    reach = add(g, add(g, g.get("HalfLength"), 300.0), stopping)
    g.ret(Yes=both(g, g.op("Not_PreBool", A=mine), gt(g, along, 0), lt(g, along, reach), lt(g, side, add(g, g.get("HalfWidth"), 60.0)),
                   lt(g, up, 200.0)))
    g.fork(no, 900).ret(Yes=False)

    # GateOpen() -> Yes: the garage door is (nearly) fully up (car.js: door.t >= 0.97)
    g, _ = pp.function(bp, "GateOpen", outputs=[("Yes", pp.BOOL)])
    ctl = g.get("Control")
    no = g.branch(inputs.valid(g, ctl))
    gate = g.get("Gate", CONTROL, ctl)
    no2 = g.branch(inputs.valid(g, gate))
    now = g.op("Conv_RotatorToQuaternion", InRot=g.pure("Actor:K2_GetActorRotation", target=gate))
    open_ = g.op("Conv_RotatorToQuaternion", InRot=g.get("OpenRotation", DOOR_CLASS, gate))
    g.ret(Yes=lt(g, g.op("Quat_AngularDistance", A=now, B=open_), 0.047))  # 3 % of its 90 degrees
    merge(g, [no, no2], 900).ret(Yes=True)

    # Drive(DeltaSeconds): car.js update while arriving or leaving
    g, p = pp.function(bp, "Drive", [("DeltaSeconds", pp.REAL)])
    g.branch(state_is(g, ARRIVING, LEAVING))
    dt = mn(g, p["DeltaSeconds"], 0.1)
    left = sub(g, g.get("Length"), g.get("D"))
    want = sel(g, mn(g, g.get("SpeedMax"), mx(g, 40.0, g.op("Sqrt", A=mul(g, mul(g, 2.0, g.get("Brake")), left)))), g.get("SpeedMax"),
               state_is(g, ARRIVING))
    rev = lt(g, g.get("D"), g.get("RevEnd"))
    rev_want = mn(g, mul(g, g.get("Slow"), 0.6), mx(g, 30.0, g.op("Sqrt", A=mul(g, mul(g, 2.0, g.get("Brake")), mx(g, 0.0, sub(g, g.get("RevEnd"), g.get("D")))))))
    has_door = g.op("GreaterEqual_DoubleDouble", A=g.get("Door"), B=0)
    ahead = sub(g, g.get("Door"), g.get("D"))
    near_door = both(g, has_door, lt(g, g.op("Abs", A=ahead), 1400.0))
    slow = either(g, at(g, "InGarage", g.get("Cursor")), near_door)
    want = sel(g, rev_want, sel(g, mn(g, want, g.get("Slow")), want, slow), rev)
    request = both(g, has_door, gt(g, ahead, 0), lt(g, ahead, 9000.0))
    short = add(g, add(g, g.get("HalfLength"), 150.0), g.op("Divide_DoubleDouble", A=mul(g, g.get("Speed"), g.get("Speed")),
                                                         B=mul(g, g.get("Brake"), 3.0)))
    wait = both(g, request, lt(g, ahead, short), g.op("Not_PreBool", A=g.pure(ME + "GateOpen", result="Yes")))
    stop = either(g, wait, g.pure(ME + "Blocked", result="Yes"))
    g.set("Rides", sel(g, 0.0, want, stop))  # (the wanted speed this step, for the tests)
    want = g.get("Rides")
    g.set("PrevSpeed", g.get("Speed"))  # (a pure get is read again after the set below: keep the old speed for Decel)
    v0 = g.get("PrevSpeed")
    gap = sub(g, want, v0)
    step = mn(g, g.op("Abs", A=gap), mul(g, mul(g, g.get("Brake"), 1.5), dt))
    g.set("Speed", add(g, v0, mul(g, g.op("SignOfFloat", A=gap), step)))
    g.set("Decel", g.op("Divide_DoubleDouble", A=sub(g, v0, g.get("Speed")), B=mx(g, dt, 0.0001)))  # #3229 (car.js this.decel)
    was = g.get("D")
    g.set("D", mn(g, g.get("Length"), add(g, g.get("D"), mul(g, g.get("Speed"), dt))))
    cusp = g.branch(both(g, lt(g, was, g.get("RevEnd")), gt(g, g.get("D"), g.get("RevEnd"))))
    g.set("D", g.get("RevEnd"))
    g.set("Speed", 0.0)
    g = merge(g, [g.exec, cusp], 600)
    # the wheels: rotation.z -= speed dt / wheelR (a negative pitch here rolls them forward)
    g.set("Wheel", g.op("NormalizeAxis", Angle=sub(g, g.get("Wheel"), mul(g, g.op("Divide_DoubleDouble", A=mul(g, g.get("Speed"), dt),
                                                                                   B=g.get("WheelR")), 57.29577951308232))))
    for i in range(4):
        g.run("Actor:K2_SetActorRelativeRotation", target=at(g, "WheelPivots", i),
              NewRelativeRotation=g.op("MakeRotator", Roll=0, Pitch=g.get("Wheel"), Yaw=0), bSweep=False, bTeleport=True)
    g.run(ME + "Place")
    # the garage control (car.js inOpening / wantsDoor, the open request 0-90 m ahead)
    here = g.pure("Actor:K2_GetActorLocation")
    split = g.node_of(M + "BreakVector", InVec=here)
    x, y = pp.out(split, "X"), pp.out(split, "Y")
    in_opening = both(g, lt(g, g.op("Abs", A=sub(g, x, g.get("GateX"))), add(g, g.get("HalfLength"), 80.0)),
                      gt(g, y, sub(g, g.get("GateY0"), 100.0)), lt(g, y, add(g, g.get("GateY1"), 100.0)))
    wants = both(g, has_door, gt(g, ahead, mul(g, g.get("HalfLength"), -2.0)), lt(g, ahead, 9000.0))
    ctl = g.get("Control")
    no_ctl = g.branch(inputs.valid(g, ctl))
    g.run(CONTROL + ":" + garage_control.VEHICLE, target=ctl, InOpening=in_opening, WantsDoor=wants, RequestOpen=request)
    g = merge(g, [g.exec, no_ctl], 900)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("D"), B=sub(g, g.get("Length"), 0.01)))
    g.set("Speed", 0.0)
    ctl = g.get("Control")
    no_ctl = g.branch(inputs.valid(g, ctl))
    g.run(CONTROL + ":" + garage_control.VEHICLE, target=ctl, InOpening=False, WantsDoor=False, RequestOpen=False)
    g = merge(g, [g.exec, no_ctl], 1200)
    g.set("BlinkT", BLINK_TIME)  # #3229: blinks twice as it stops (at our door and in its stall)
    home = g.branch(state_is(g, ARRIVING))
    g.set("State", PARKED)
    g.set("Arrivals", g.op("Add_IntInt", A=g.get("Arrivals"), B=1))
    h = g.fork(home, 1500)
    h.set("State", GARAGE)  # back in its stall (#358); Olof gets out (#599)
    h.set("Olof", False)
    h.set("Returns", h.op("Add_IntInt", A=h.get("Returns"), B=1))

    # Doors(DeltaSeconds): the swing (dt * 7) and the parked body's collision; gone with the doors shut if the key asked
    g, p = pp.function(bp, "Doors", [("DeltaSeconds", pp.REAL)])
    k = mn(g, mul(g, p["DeltaSeconds"], 7.0), 1.0)
    for i in range(4):
        angle = at(g, "DoorAngle", i)
        put(g, "DoorAngle", i, add(g, angle, mul(g, sub(g, at(g, "DoorTarget", i), angle), k)))
        g.run("Actor:K2_SetActorRelativeRotation", target=at(g, "DoorPivots", i), bSweep=False, bTeleport=True,
              NewRelativeRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=mul(g, at(g, "DoorAngle", i), at(g, "DoorOpenYaw", i))))
    # (not while the player sits in it: the rest exit's path check from the seat would start inside the box)
    g.run("Actor:SetActorEnableCollision", target=g.get("Body"),
          bNewActorEnableCollision=both(g, state_is(g, GARAGE, PARKED), g.op("Not_PreBool", A=g.get("Aboard"))))
    g.branch(g.get("LeaveWhenShut"))
    g.branch(both(g, *(lt(g, at(g, "DoorAngle", i), 0.01) for i in range(4))))
    g.set("LeaveWhenShut", False)
    g.run(ME + "Leave")

    # Reach(): keycabinet.js keyReachable: the key's E box only while the cabinet's door is (nearly) open (#3229)
    g, _ = pp.function(bp, "Reach")
    # (the cabinet's door is in Level_l1007_interaction, another sublevel: found by its tag once in play)
    found = g.branch(g.op("Not_PreBool", A=inputs.valid(g, g.get("Cabinet"))))
    later = due(g, "CabinetAt")  # #3318: a level without the cabinet scanned the world twice every frame
    hits = g.pure(G + "GetAllActorsWithTag", Tag=g.get("CabinetTag"), result="OutActors")
    any_ = g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=hits), B=0))
    first = g.item(g.pure(G + "GetAllActorsWithTag", Tag=g.get("CabinetTag"), result="OutActors"), 0)
    g.set("Cabinet", g.cast(first, ["CastToActor"], u.Actor.static_class(), u.load_class(None, DOOR_CLASS)))
    g = merge(g, [g.exec, found, any_, later], 400)
    cab = g.get("Cabinet")
    none = g.branch(inputs.valid(g, cab))
    now = g.op("Conv_RotatorToQuaternion", InRot=g.pure("Actor:K2_GetActorRotation", target=cab))
    open_ = g.op("Conv_RotatorToQuaternion", InRot=g.get("OpenRotation", DOOR_CLASS, cab))
    g.set("KeyReach", lt(g, g.op("Quat_AngularDistance", A=now, B=open_), KEY_REACH))
    g = merge(g, [g.exec], 300)
    h = g.fork(none, 600)
    h.set("KeyReach", True)  # (no cabinet door in the level: the key as before)
    g = merge(g, [g.exec, h.exec], 900)
    g.branch(inputs.valid(g, g.get("KeyPick")))
    g.run("Actor:SetActorEnableCollision", target=g.get("KeyPick"), bNewActorEnableCollision=g.get("KeyReach"))

    # Poll(): E on a door (while it stands) and on the key (inside the key cabinet, once its door is open)
    g, _ = pp.function(bp, "Poll")
    for i in range(4):
        button = at(g, "DoorButtons", i)
        count = g.get("ChangeCount", DOOR_CLASS, button)
        same = g.branch(g.op("NotEqual_IntInt", A=count, B=at(g, "DoorSeen", i)))
        put(g, "DoorSeen", i, g.get("ChangeCount", DOOR_CLASS, at(g, "DoorButtons", i)))
        # (a KIND_BUTTON flips its TargetOpen on every press and stays so: every change is one press)
        moving = g.branch(state_is(g, GARAGE, PARKED))
        put(g, "DoorTarget", i, sub(g, 1.0, at(g, "DoorTarget", i)))
        g.set("DoorToggles", g.op("Add_IntInt", A=g.get("DoorToggles"), B=1))
        g.run(ME + "DoorSound", Index=i, Opening=gt(g, at(g, "DoorTarget", i), 0.5))  # car.js toggleDoor (#3229)
        g = merge(g, [g.exec, same, moving], 300 * (i + 1))
    key = g.get("KeyButton")
    no_key = g.branch(inputs.valid(g, key))
    same = g.branch(g.op("NotEqual_IntInt", A=g.get("ChangeCount", DOOR_CLASS, key), B=g.get("KeySeen")))
    g.set("KeySeen", g.get("ChangeCount", DOOR_CLASS, g.get("KeyButton")))
    g.branch(g.get("KeyReach"))
    # keycabinet.js press: the key beeps on every press, also while the car drives (#3229)
    g.run(G + "PlaySoundAtLocation", Sound=g.get("BeepSound"), Location=g.pure("Actor:K2_GetActorLocation", target=g.get("KeyButton")))
    g.set("Beeps", g.op("Add_IntInt", A=g.get("Beeps"), B=1))
    g.run(ME + "Call")
    g.run(ME + "CountStat", Key="car", Amount=1)  # #2876: main.js carkey: thing.press(); car.call(); bump('car')
    del no_key, same

    # Inject(): the front seats join the player's rest spots once per pawn (as the picnic's cushions), with an exit
    # beside each door, and the network's sitting roots when they line up
    g, _ = pp.function(bp, "Inject")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    g.branch(g.op("NotEqual_ObjectObject", A=who, B=g.get("InjectedPawn")))
    found = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=REST)
    g.branch(inputs.valid(g, found))
    rest = g.cast(found, ["CastToActorComponent"], u.ActorComponent.static_class(), u.load_class(None, REST))
    g.set("FirstSeat", g.pure(A + "Array_Length", TargetArray=g.get("SpotEye", REST, rest)))
    g.set("FirstExit", g.pure(A + "Array_Length", TargetArray=g.get("ExitCandidates", REST, rest)))
    for i in range(2):
        g.run(A + "Array_Add", TargetArray=g.get("SpotEye", REST, rest), NewItem=FAR)
        g.run(A + "Array_Add", TargetArray=g.get("SpotAim", REST, rest), NewItem=FAR)
        for name in ("SpotYaw", "SpotStartYaw", "SpotStartPitch"):
            g.run(A + "Array_Add", TargetArray=g.get(name, REST, rest), NewItem=0.0)
        g.run(A + "Array_Add", TargetArray=g.get("SpotLie", REST, rest), NewItem=False)
        g.run(A + "Array_Add", TargetArray=g.get("SpotItem", REST, rest), NewItem=at(g, "SeatItem", i))
        g.run(A + "Array_Add", TargetArray=g.get("SpotName", REST, rest), NewItem=at(g, "SeatName", i))
        g.run(A + "Array_Add", TargetArray=g.get("ExitKeepEntry", REST, rest), NewItem=False)
        for _ in range(EXITS):
            g.run(A + "Array_Add", TargetArray=g.get("ExitCandidates", REST, rest), NewItem=FAR)
            g.run(A + "Array_Add", TargetArray=g.get("ExitCandidateSpots", REST, rest),
                  NewItem=g.op("Add_IntInt", A=g.get("FirstSeat"), B=i))
    g.set("InjectedPawn", who)
    found = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=NET)
    g.branch(inputs.valid(g, found))
    network = pp.cast_component(g, found, net.COMPONENT)
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("RootBases", NET, network)), B=g.get("FirstSeat")))
    for i in range(2):
        g.run(A + "Array_Add", TargetArray=g.get("RootBases", NET, network), NewItem=FAR)
        g.run(A + "Array_Add", TargetArray=g.get("RootOffsets", NET, network), NewItem="0,0,0")

    # Seats(): the spots follow the car; offered while the seat's door is open and the car stands (car.js targets);
    # seated, the player rides along (the eye on the seat, the view turned with the car) and gets up beside the door
    g, _ = pp.function(bp, "Seats")
    g.run(ME + "Inject")
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("FirstSeat"), B=0))
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    found = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=REST)
    g.branch(inputs.valid(g, found))
    rest = g.cast(found, ["CastToActorComponent"], u.ActorComponent.static_class(), u.load_class(None, REST))
    car = g.pure("Actor:GetTransform")
    rotation = g.node_of(M + "BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation"))
    car_yaw = pp.out(rotation, "Yaw")
    standing = state_is(g, GARAGE, PARKED)
    for i in range(2):
        spot = g.op("Add_IntInt", A=g.get("FirstSeat"), B=i)
        eye = g.op("TransformLocation", T=car, Location=at(g, "SeatEyeLocal", i))
        seated = g.op("EqualEqual_IntInt", A=g.get("Spot", REST, rest), B=spot)
        free = both(g, standing, gt(g, at(g, "DoorTarget", at(g, "SeatDoor", i)), 0.5),
                    g.op("Not_PreBool", A=both(g, at(g, "SeatDriver", i), g.get("Olof"))))
        g.run(A + "Array_Set", TargetArray=g.get("SpotEye", REST, rest), Index=spot, Item=eye, bSizeToFit=False)
        g.run(A + "Array_Set", TargetArray=g.get("SpotAim", REST, rest), Index=spot, bSizeToFit=False,
              Item=g.op("SelectVector", A=eye, B=FAR, bPickA=either(g, free, seated)))
        for name in ("SpotYaw", "SpotStartYaw"):
            g.run(A + "Array_Set", TargetArray=g.get(name, REST, rest), Index=spot, Item=car_yaw, bSizeToFit=False)
        for k in range(EXITS):
            g.run(A + "Array_Set", TargetArray=g.get("ExitCandidates", REST, rest), bSizeToFit=False,
                  Index=g.op("Add_IntInt", A=g.get("FirstExit"), B=i * EXITS + k),
                  Item=g.op("TransformLocation", T=car, Location=at(g, "SeatExitLocal", i * EXITS + k)))
        found = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=NET)
        no_net = g.branch(inputs.valid(g, found))
        network = pp.cast_component(g, found, net.COMPONENT)
        g.run(A + "Array_Set", TargetArray=g.get("RootBases", NET, network), Index=spot, bSizeToFit=False,
              Item=g.op("Subtract_VectorVector", A=eye, B=f"0,0,{SIT_EYE}"))
        g = merge(g, [g.exec, no_net], 300 * (i + 1))
    # riding along: the eye stays on the seat, the view turns with the car, the exit is beside the door
    first = g.get("FirstSeat")
    spot = g.get("Spot", REST, rest)
    mine = both(g, g.op("GreaterEqual_IntInt", A=spot, B=first), g.op("Less_IntInt", A=spot, B=g.op("Add_IntInt", A=first, B=2)))
    g.set("Aboard", mine)
    away = g.branch(g.get("Aboard"))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("Alpha", REST, rest), B=1.0))
    character = g.cast(who, ["CastToCharacter"], u.Character.static_class())
    eye_height = g.get("BaseEyeHeight", "/Script/Engine.Pawn", target=character)
    seat_eye = g.item(g.get("SpotEye", REST, rest), g.get("Spot", REST, rest))
    g.run("Actor:K2_SetActorLocation", target=character, NewLocation=g.op("Subtract_VectorVector", A=seat_eye,
          B=g.op("MakeVector", X=0, Y=0, Z=eye_height)), bSweep=False, bTeleport=True)
    pc = inputs.controller(g)
    view = g.node_of(M + "BreakRotator", InRot=g.pure("Controller:GetControlRotation", target=pc))
    turn = g.op("NormalizeAxis", Angle=sub(g, car_yaw, g.get("LastYaw")))
    g.run("Controller:SetControlRotation", target=pc, NewRotation=g.op(
        "MakeRotator", Roll=0, Pitch=pp.out(view, "Pitch"), Yaw=add(g, pp.out(view, "Yaw"), turn)))
    g.run(REST + ":ApplyLimits", target=rest)
    capsule = g.get("CapsuleComponent", "/Script/Engine.Character", target=character)
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=capsule)
    exit_at = g.item(g.get("ExitCandidates", REST, rest), g.op("Add_IntInt", A=g.get("FirstExit"), B=g.op(
        "Multiply_IntInt", A=g.op("Subtract_IntInt", A=g.get("Spot", REST, rest), B=first), B=EXITS)))
    g.set("StandLocation", g.op("Add_VectorVector", A=exit_at, B=g.op("MakeVector", X=0, Y=0, Z=add(g, half, 2.15))), REST, rest)
    g = merge(g, [g.exec, away], 1500)
    g.set("LastYaw", car_yaw)

    # SoundHum(Elapsed): sfx.evHum from the moment it sets off until it stops (car.js leave / update), its move() each frame
    g, p = pp.function(bp, "SoundHum", [("Elapsed", pp.REAL)])
    idle = g.branch(state_is(g, ARRIVING, LEAVING))
    started = g.branch(g.op("Not_PreBool", A=g.get("Humming")))
    g.set("Humming", True)
    g.set("HumStarts", g.op("Add_IntInt", A=g.get("HumStarts"), B=1))
    g.set("HumHz", car_audio.WHINE_HZ)
    g.set("TyreGain", car_audio.TYRE_GAIN)
    g = merge(g, [g.exec, started], 300)
    # (the spawn gives no voice out of earshot or without an audio device: tried again next frame)
    for n, (var, sound) in enumerate((("Whine", "WhineSound"), ("Tyres", "TyresSound"))):
        heard = g.branch(g.op("Not_PreBool", A=inputs.valid(g, g.get(var))))
        voice = g.pure(G + "SpawnSoundAttached", Sound=g.get(sound), AttachToComponent=g.pure("Actor:K2_GetRootComponent"),
                       Location="(X=0.0,Y=0.0,Z=0.0)", LocationType="KeepRelativeOffset",
                       bStopWhenAttachedToDestroyed=True, bAutoDestroy=True)
        g.set(var, voice)
        silent = g.branch(inputs.valid(g, g.get(var)))
        g.run("AudioComponent:FadeIn", target=g.get(var), FadeInDuration=car_audio.FADE_IN, FadeVolumeLevel=1.0,
              StartTime=0.0, FadeCurve="Linear")
        g = merge(g, [g.exec, heard, silent], 600 + 300 * n)
    # move(pos, speed): setTargetAtTime(target, now, 0.2) each frame; speed in m/s
    k = sub(g, 1.0, g.op("Exp", A=g.op("Divide_DoubleDouble", A=mul(g, p["Elapsed"], -1.0), B=car_audio.SMOOTH)))
    speed = mul(g, g.get("Speed"), 0.01)
    for var, base, slope in (("HumHz", 220.0, 70.0), ("TyreGain", 0.01, 0.012)):
        target = add(g, base, mul(g, speed, slope))
        g.set(var, add(g, g.get(var), mul(g, k, sub(g, target, g.get(var)))))
    quiet = g.branch(inputs.valid(g, g.get("Whine")))
    g.run("AudioComponent:SetPitchMultiplier", target=g.get("Whine"),
          NewPitchMultiplier=g.op("Divide_DoubleDouble", A=g.get("HumHz"), B=car_audio.WHINE_HZ))
    g = merge(g, [g.exec, quiet], 1300)
    g.branch(inputs.valid(g, g.get("Tyres")))
    g.run("AudioComponent:SetVolumeMultiplier", target=g.get("Tyres"),
          NewVolumeMultiplier=g.op("Divide_DoubleDouble", A=g.get("TyreGain"), B=car_audio.TYRE_GAIN))
    # stopped: stop() fades it out over 0.6 s
    g = g.fork(idle, 1800)
    g.branch(g.get("Humming"))
    g.set("Humming", False)
    for n, var in enumerate(("Whine", "Tyres")):
        gone = g.branch(inputs.valid(g, g.get(var)))
        g.run("AudioComponent:FadeOut", target=g.get(var), FadeOutDuration=car_audio.FADE_OUT, FadeVolumeLevel=0.0,
              FadeCurve="Linear")
        g.step(g.g.add_set_member_variable_node(var))  # cleared: the faded voice destroys itself
        g = merge(g, [g.exec, gone], 2100 + 300 * n)

    # Feel(DeltaSeconds): car.js driveFeel: what Olof's body feels (#3097) and the steering wheel: while it drives (faster than 2 cm/s) towards the route's
    # wheelAngle at D, else held; standing, back to the centre; eased at OLOF_DRIVE.ease. The web turns it +angle about the
    # column (right-handed); Unreal's mirrored frame turns it the other way about the same axis.
    g, p = pp.function(bp, "Feel", [("DeltaSeconds", pp.REAL)])
    driving = state_is(g, ARRIVING, LEAVING)
    target = sel(g, sel(g, g.get("SteerHere"), g.get("SteerAngle"), gt(g, g.get("Speed"), 2.0)), 0.0, driving)
    k = mn(g, mul(g, p["DeltaSeconds"], STEER_EASE), 1.0)
    g.set("SteerAngle", add(g, g.get("SteerAngle"), mul(g, sub(g, target, g.get("SteerAngle")), k)))
    # #3097: the push along the car (backing out it is the other way) and in the bend, eased at OLOF_DRIVE.bodyEase; 0 standing
    push = mul(g, g.op("Divide_DoubleDouble", A=sub(g, g.get("Speed"), g.get("PrevSpeed")), B=mx(g, p["DeltaSeconds"], 0.0001)), 0.01)
    backing = both(g, gt(g, g.get("RevEnd"), 0.0), g.op("LessEqual_DoubleDouble", A=g.get("D"), B=g.get("RevEnd")))
    push = sel(g, mul(g, push, -1.0), push, backing)
    pace = mul(g, g.get("Speed"), 0.01)
    bend = mul(g, mul(g, pace, pace), g.get("CurveHere"))
    k = mn(g, mul(g, p["DeltaSeconds"], BODY["bodyEase"]), 1.0)
    for var, want in (("Accel", push), ("Lateral", bend)):
        g.set(var, add(g, g.get(var), mul(g, sub(g, sel(g, want, 0.0, driving), g.get(var)), k)))
    g.branch(inputs.valid(g, g.get("SteerPivot")))
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("SteerPivot"), bSweep=False, bTeleport=True,
          NewRelativeRotation=g.op("RotatorFromAxisAndAngle", Axis=g.get("SteerAxis"), Angle=mul(g, g.get("SteerAngle"), -1.0)))

    # Lamps(DeltaSeconds): car.js updateLamps with carlights.js lampTargets / easeLamp; night is the web's daylight < 0.35
    g, p = pp.function(bp, "Lamps", [("DeltaSeconds", pp.REAL)])
    dt = p["DeltaSeconds"]
    g.set("Night", lt(g, g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="Daylight"), LAMP["night"]))
    driving = state_is(g, ARRIVING, LEAVING)
    moving = both(g, driving, gt(g, g.get("Speed"), LAMP["movingSpeed"]))
    braking = both(g, driving, either(g, gt(g, g.get("Decel"), LAMP["brakeDecel"]), g.op("Not_PreBool", A=moving)))
    g.set("Reversing", both(g, driving, lt(g, g.get("D"), g.get("RevEnd")), gt(g, g.get("Speed"), 2.0)))
    for var, want in (("HeadLevel", both(g, g.get("Night"), driving)), ("BrakeLevel", braking), ("ReverseLevel", g.get("Reversing"))):
        target = sel(g, 1.0, 0.0, want)
        level = g.get(var)
        gap = sub(g, target, level)
        rate = g.op("Divide_DoubleDouble", A=dt, B=sel(g, LAMP["fadeOn"], LAMP["fadeOff"], gt(g, target, level)))
        g.set(var, g.op("FClamp", Value=add(g, level, mul(g, g.op("SignOfFloat", A=gap), mn(g, g.op("Abs", A=gap), rate))), Min=0, Max=1))
    g.set("BlinkT", mx(g, sub(g, g.get("BlinkT"), dt), 0.0))
    lit = both(g, gt(g, g.get("BlinkT"), 0.0), g.op("EqualEqual_IntInt", A=g.op("Percent_IntInt", A=g.op(
        "FFloor", A=mul(g, g.get("BlinkT"), 3.0)), B=2), B=0))
    g.set("BlinkStrength", sel(g, LAMP["blink"], 0.0, lit))
    g.set("LedStrength", sel(g, LAMP["ledNight"], LAMP["ledDay"], g.get("Night")))
    tail = sel(g, LAMP["tailNight"], LAMP["tailDay"], g.get("Night"))
    g.set("TailStrength", add(g, tail, mul(g, sub(g, LAMP["tailBrake"], tail), g.get("BrakeLevel"))))
    strength = {0: "LedStrength", 1: "TailStrength", 2: "BlinkStrength"}
    for j, kind in enumerate(lamp_kinds):
        mesh = at(g, "LampMeshes", j)
        if kind == 3:
            g.run("SceneComponent:SetVisibility", target=mesh, bNewVisibility=gt(g, g.get("ReverseLevel"), 0.01), bPropagateToChildren=False)
        else:
            g.run("MeshComponent:SetScalarParameterValueOnMaterials", target=mesh, ParameterName="EmissiveStrength",
                  ParameterValue=g.get(strength[kind]))
    for i in range(2):
        beam = at(g, "HeadBeams", i)
        g.run("LightComponent:SetIntensity", target=beam, NewIntensity=mul(g, g.get("HeadLevel"), HEAD_CD))
        g.run("SceneComponent:SetVisibility", target=at(g, "HeadBeams", i), bNewVisibility=gt(g, g.get("HeadLevel"), 0.002),
              bPropagateToChildren=False)
    for var, light, cd in (("BrakeLevel", "BrakeGlow", BRAKE_CD), ("ReverseLevel", "ReverseGlow", REVERSE_CD)):
        g.run("LightComponent:SetIntensity", target=g.get(light), NewIntensity=mul(g, g.get(var), cd))
        g.run("SceneComponent:SetVisibility", target=g.get(light), bNewVisibility=gt(g, g.get(var), 0.002), bPropagateToChildren=False)

    save_functions(bp)

    # Tick: the buttons, the doors, the drive, the sounds, the seats
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(ME + "Place")
    g.run(ME + "Restore")  # #3229
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    dt = pp.out(tick, "DeltaSeconds")
    g.run(ME + "Reach")
    g.run(ME + "Poll")
    g.run(ME + "Doors", DeltaSeconds=dt)
    g.run(ME + "Drive", DeltaSeconds=dt)
    g.run(ME + "SoundHum", Elapsed=dt)
    g.run(ME + "Feel", DeltaSeconds=dt)
    g.run(ME + "Lamps", DeltaSeconds=dt)
    g.run(ME + "Seats")
    g.run(ME + "Keep")


def build_blueprint(spec):
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(
        [spec["lamps"], spec["steering"], [r.get("lamp") for r in spec["parts"]], BODY], sort_keys=True).encode()).hexdigest()
    if ASSETS.does_asset_exist(PATH):
        bp = ASSETS.load_asset(PATH)
        if ASSETS.get_metadata_tag(bp, STAMP) == signature:
            return bp.generated_class(), signature
    bp = fresh_blueprint()
    pp.variables(bp, variables(spec))
    for name in variables(spec):
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    build_functions(bp, spec)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    for name, value in {"FirstSeat": -1, "FirstExit": -1, "Door": -1.0, "Cursor": 1}.items():
        defaults.set_editor_property(name, value)
    ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class(), signature


def model_parts(spec):
    level = f"/Game/Lunden/Generated/{spec['zone']}/Level_{spec['zone']}"
    if not LOADER.load_map(level):
        raise RuntimeError("Import the car model zone first (import_world.py --zones car-model)")
    found = {a.get_name(): a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
             if isinstance(a, u.StaticMeshActor)}
    parts = []
    for row in spec["parts"]:
        a = found.get(row["node"])
        c = a.static_mesh_component if a else None
        if not c or not c.static_mesh:
            raise RuntimeError(f"No imported {row['node']} in {level}")
        parts.append((row, c.static_mesh, [c.get_material(i) for i in range(c.get_num_materials())], a.get_actor_transform()))
    return parts


def exits(seat, length, width):
    """The floor points (car frame) a seat's passenger may get up at, the door's side first."""
    side = seat["side"]
    return [(seat["eye"][0], side * (width / 2 + EXIT_SIDE), 0), (-length / 2 - EXIT_SIDE, side * 40, 0),
            (length / 2 + EXIT_SIDE, side * 40, 0)]


def bends(route):
    """#3097: the path's curvature at each route point, 1/m, + = the car turning left (src/olofdrive.js curvature over its
    curveWindow, car.js `rev ? -k : k`). Yaw is the segment's that ends at the point, as car.js at() has it;
    the point where it turns from backing to driving already has the forward heading, half a turn round."""
    pts, total, cusp = route["points"], float(route["length"]), float(route["revEnd"])

    def yaw(d):
        end = next((p for p in pts[1:] if p[6] >= d), pts[-1])
        return -end[3] + (180.0 if d < cusp <= end[6] else 0.0)
    out, span = [], BODY["span"] * 100.0
    for p in pts:
        d, backing = float(p[6]), 0.0 < cusp >= float(p[6])
        low, high = (0.0, cusp - 0.1) if backing else (cusp + 0.1, total)
        d0, d1 = (min(high, max(low, d + s * span / 2)) for s in (-1, 1))
        turned = math.radians((yaw(d1) - yaw(d0) + 180.0) % 360.0 - 180.0)
        out.append((turned / (d1 - d0) * 100.0 if d1 - d0 > 1e-4 else 0.0) * (-1 if backing else 1))
    return out


def route_values(route):
    pts = route["points"]
    return {"Loc": [u.Vector(p[0], p[1], p[2]) for p in pts], "Yaw": [float(p[3]) for p in pts],
            "Pitch": [float(p[4]) for p in pts], "InGarage": [bool(p[5]) for p in pts], "Dist": [float(p[6]) for p in pts],
            "Steer": [float(p[7]) for p in pts], "Curve": bends(route),
            "Length": float(route["length"]), "RevEnd": float(route["revEnd"]), "Door": float(route["door"])}


def srgb(color):
    """'#rrggbb' as the light's (sRGB) colour."""
    return u.Color(r=int(color[1:3], 16), g=int(color[3:5], 16), b=int(color[5:7], 16), a=255)


def marked(actor, label, role):
    if not actor:
        raise RuntimeError("Could not place " + label)
    actor.set_actor_label(label)
    actor.tags = [*actor.tags, u.Name(TAG), u.Name(role)]
    return actor


def place(actors, cls, spec, parts, digest, storage, olof, radio):
    origin, still = u.Vector(0, 0, 0), u.Rotator(0, 0, 0)
    car = marked(actors.spawn_actor_from_class(cls, origin, still), "Bilen (Megane)", "car:controller")
    car.tags = [*car.tags, u.Name(digest)]
    car.root_component.set_mobility(u.ComponentMobility.MOVABLE)

    def empty(label, at, role):
        a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*at), still)
        a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        a.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        marked(a, label, role)
        attach(a, car)
        return a

    doors = [empty(f"Bilen dörr {d['name']}", d["hinge"], f"car:door{i}") for i, d in enumerate(spec["doors"])]
    wheels = [empty(f"Bilen hjul {i + 1}", w["hub"], f"car:wheel{i}") for i, w in enumerate(spec["wheels"])]
    steer = empty("Bilen ratt", spec["steering"]["pivot"], "car:steering")  # #3229
    hang = {"body": car, "steering": steer, **{f"door{i}": a for i, a in enumerate(doors)}, **{f"wheel{i}": a for i, a in enumerate(wheels)}}
    lamp_meshes, placed = [], []
    for row, mesh, materials, transform in parts:
        a = actors.spawn_actor_from_class(u.StaticMeshActor, transform.translation, transform.rotation.rotator())
        a.set_actor_scale3d(transform.scale3d)
        c = a.static_mesh_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_static_mesh(mesh)
        for slot, material in enumerate(materials):
            c.set_material(slot, material)
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        marked(a, f"Bilen {row['node']}", "car:part")
        attach(a, hang[row["on"]])
        placed.append((c, transform.translation))
        if row.get("lamp"):
            lamp_meshes.append(c)
            if row["lamp"] == "reverse":
                c.set_visibility(False)
    length, width, height = spec["size"]
    # #3229: the lights for the web's glow decal, in the car's frame (+X forward), dark until Lamps() lights them

    def lamp_light(cls, label, at, rotation, color, radius):
        a = actors.spawn_actor_from_class(cls, u.Vector(*at), rotation)
        light = a.get_component_by_class(u.LocalLightComponent)
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_editor_properties({"intensity_units": u.LightUnits.CANDELAS, "intensity": 0.0, "attenuation_radius": radius,
                                     "cast_shadows": False, "light_color": srgb(color)})
        light.set_visibility(False)
        marked(a, label, "car:light")
        attach(a, car)
        return light
    beams = []
    for i, side in enumerate((-1, 1)):
        beam = lamp_light(u.SpotLight, f"Bilen strålkastare {i + 1}", (length / 2 + HEAD_AT[0], side * spec["lamps"]["beam"]["side"], HEAD_AT[1]),
                          u.Rotator(roll=0, pitch=HEAD_PITCH, yaw=0), spec["lamps"]["beam"]["color"], FAR_LIGHT)
        beam.set_editor_properties({"inner_cone_angle": HEAD_INNER, "outer_cone_angle": HEAD_OUTER})
        beams.append(beam)
    brake = lamp_light(u.PointLight, "Bilen bromsljus", (-length / 2 - TAIL_LIGHT_AT[0], 0, TAIL_LIGHT_AT[1]), still,
                       spec["lamps"]["red"]["color"], NEAR_LIGHT)
    reverse = lamp_light(u.PointLight, "Bilen backljus", (-length / 2 - TAIL_LIGHT_AT[0], 0, TAIL_LIGHT_AT[1]), still,
                         spec["lamps"]["white"]["color"], NEAR_LIGHT)
    body = box(actors, car, "Bilen kaross", "car:body", (0, 0, height / 2), (length / 2, width / 2, height / 2), still)
    marked(body, "Bilen kaross", "car:body")
    shape = body.get_component_by_class(u.BoxComponent)
    shape.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    shape.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN, u.CollisionResponseType.ECR_BLOCK)
    button = u.load_class(None, DOOR_CLASS)
    buttons = []
    for i, d in enumerate(spec["doors"]):
        # a slab along the door's outer face, not its whole box (the mirror and the leaning window frame make that 35 cm
        # thick): an open door then stays out of the way of the seat behind it
        cx, _, cz = d["pick"]["centre"]
        centre, half = (cx, d["hinge"][1], cz), (max(4.0, d["pick"]["half"][0]), DOOR_SLAB, max(4.0, d["pick"]["half"][2]))
        use = interactable(actors, button, f"car-door-{i}", KIND_BUTTON, centre, still, TargetOpen=False, Seconds=.1)
        marked(use, f"Öppna {d['name']}", f"car:door-use{i}")
        pick = visibility_pick(actors, use, f"Öppna {d['name']} | E", f"car:door-pick{i}", centre, half, still)
        marked(pick, f"Öppna {d['name']} | E", f"car:door-pick{i}")
        attach(use, doors[i])
        build_olof.keep_still(use)
        buttons.append(use)
    build_olof.place(actors, olof, car, marked, attach)  # #3229
    # #3229: the screens' sheet is the part standing at the radio contract's place
    sheet_at = u.Vector(*build_car_radio.contract()["sheet"]["at"])
    sheet = [c for c, at_ in placed if (at_ - sheet_at).length() < 1]
    if len(sheet) != 1:
        raise RuntimeError(f"The car's screens were not found at {sheet_at}: {len(sheet)} parts")
    attach(build_car_radio.place(actors, radio, car, sheet[0], marked, attach, build_olof.keep_still), car)
    # move the whole car into its stall: the end of the way in (car.js toGarage)
    stall = spec["routes"]["garageIn"]["points"][-1]
    car.set_actor_location_and_rotation(u.Vector(stall[0], stall[1], stall[2]), u.Rotator(roll=0, pitch=stall[4], yaw=stall[3]), False, True)
    # the key on its hook in the hall (not on the car)
    # the key in the hall: its E box on the fob inside the key cabinet, behind the cabinet's door (#3229: the door is a
    # storage row; Reach() enables the box while it is open)
    kx, ky, kz = spec["key"]["at"]
    front = (kx, ky + KEY_FRONT, kz)
    key = interactable(actors, button, "car-key", KIND_BUTTON, front, still, TargetOpen=False, Seconds=.1)
    marked(key, "Trycka på bilnyckeln", "car:key")
    build_olof.keep_still(key)
    key_pick = marked(visibility_pick(actors, key, "Trycka på bilnyckeln | E", "car:key-pick", front, KEY_BOX, still),
                      "Trycka på bilnyckeln | E", "car:key-pick")
    level_actors = actors.get_all_level_actors()
    row = next((r for r in storage if r["name"] == CABINET), None)
    if not row:
        u.log_warning("No key cabinet door in the export (keyCabinetTargets): the key is pressed without opening it")
    control = next((a for a in level_actors if a.actor_has_tag("garage-control")), None)
    if not control:
        u.log_warning("No garage control in the level: the car will not open the garage door")
    out, back = route_values(spec["routes"]["garageOut"]), route_values(spec["routes"]["garageIn"])
    seats = spec["seats"]
    values = {
        "DoorPivots": doors, "WheelPivots": wheels, "DoorButtons": buttons, "Body": body, "KeyButton": key,
        "LampMeshes": lamp_meshes, "LampKinds": [LAMP_KINDS.index(r["lamp"]) for r in spec["parts"] if r.get("lamp")],
        "KeyPick": key_pick, **({"CabinetTag": u.Name("interact:" + row["id"])} if row else {}),
        "HeadBeams": beams, "BrakeGlow": brake, "ReverseGlow": reverse, "SteerPivot": steer,
        "SteerAxis": u.Vector(*spec["steering"]["axis"]),
        "DoorSeen": [0] * 4, "DoorTarget": [0.0] * 4, "DoorAngle": [0.0] * 4, "DoorOpenYaw": [float(d["openYaw"]) for d in spec["doors"]],
        "SpeedMax": float(spec["speed"]), "Brake": float(spec["brake"]), "Slow": float(spec["slow"]),
        "WheelR": float(spec["wheelR"]), "HalfLength": length / 2, "HalfWidth": width / 2,
        "GateX": float(spec["garageDoor"]["x"]), "GateY0": float(spec["garageDoor"]["y0"]), "GateY1": float(spec["garageDoor"]["y1"]),
        "SeatEyeLocal": [u.Vector(*s["eye"]) for s in seats],
        "SeatExitLocal": [u.Vector(*p) for s in seats for p in exits(s, length, width)],
        "SeatDoor": [int(s["door"]) for s in seats], "SeatDriver": [bool(s["driver"]) for s in seats],
        "SeatName": [s["name"] for s in seats], "SeatItem": [f"car:{s['name']}" for s in seats],
        **{effect + "Sound": sound for effect, sound in car_audio.build(PROJECT).items()},  # #3229
        "State": GARAGE, "D": back["Length"], "Cursor": max(1, len(back["Dist"]) - 1),
        **({"Control": control} if control else {}),
        **{"Out" + k: v for k, v in out.items()}, **{"In" + k: v for k, v in back.items()},
        **{k: v for k, v in back.items()},
    }
    for name, value in values.items():
        car.set_editor_property(name, value)
    return car


def build(check=False):
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["interaction"].get("car")
    if not spec:
        raise RuntimeError("measurements.json has no interaction.car: export again (export-car.js, #3039)")
    parts = model_parts(spec)
    stamp = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    stamp.update(Path(__file__).read_bytes().replace(b"\r\n", b"\n"))
    stamp.update(car_audio.SPEC.encode())  # (the sounds are set on the placed car)
    stamp.update(json.dumps([r for r in measurements["interaction"].get("storage", []) if r["name"] == CABINET]).encode())
    stamp.update(json.dumps([m.get_path_name() for _, m, _, _ in parts]).encode())
    stamp.update(build_olof.signature().encode())
    stamp.update(build_car_radio.signature().encode())
    digest = stamp.hexdigest()
    cls, _ = build_blueprint(spec)
    olof = build_olof.assets(cls)  # #3229: Olof at the wheel
    radio = build_car_radio.assets(cls)  # #3229: the music
    world = LOADER.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the world interaction level before adding the car")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    current = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    owners = [a for a in current if a.actor_has_tag("car:controller")]
    exact = len(owners) == 1 and owners[0].actor_has_tag(digest) and owners[0].get_class() == cls
    if not exact:
        if check:
            raise RuntimeError("The world interaction level must hold the current car: run build_car.py")
        for actor in current:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old car")
        place(actors, cls, spec, parts, digest, measurements["interaction"].get("storage", []), olof, radio)
        if not LOADER.save_map(world, LEVEL):
            raise RuntimeError("Could not save the car")
    u.log(f"LUNDEN_CAR_OK parts={len(parts)} digest={digest[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
