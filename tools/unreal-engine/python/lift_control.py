"""#2329. The moving lifts of Hus L, A, B and C, built by build_interaction.py (not run on its own).

One BP_LundenLift per lift in the house's interaction level is the car: the exported car nodes hang on it with blocking
boxes, each door panel hangs on its own blocking box. The functions transcribe src/core.js Lift (update, rescue, place)
and the lit buttons of src/liftpanel.js; every number comes from measurements.json `interaction.lifts`. The blueprint is
an interaction listener (#2312): a press on one of its buttons (Level_lift_buttons, in another level) reaches it as the
change event, and the tick attaches the car's buttons to it once their level is loaded.

#2597: what src/liftpanel.js shows (`panel` of each lift row): an amber ring over each button while its call is pending,
a pressed look for LIFT_PANEL.pressMs (both translucent unlit discs on the button's plate, the car's riding with the
car), and the floor indicators in the car and at each landing, drawn by the lift into one render target per lift (the
nearest stop's name and a direction arrow while moving; black in a power cut). The plates and the car lamp dim in a
power cut through their exported power-cut share (export-scene.js labelPower, the unlit label master).

#2598: the sounds of src/liftpanel.js sync()/pressed() and src/core.js Lift (lift_audio.py bakes them): a click at the
pressed button, the doors' slide at the landing's doorway when they start to open or close, the quiet tick when the
moving car passes a stop that is not its goal and the two-note chime when it arrives (both under power, at the doorway at
the car's height, up or down after the last direction), and the drive's hum and whirr attached to the car while it
drives under power, faded in over 0.6 s and out over 0.5 s, their pitch and level following the speed as move() does.
Every one-shot is logged in Heard/HeardAt/HeardTime (the last 200) for test_lift_audio.

#2599: each lift's state is kept in the active player's save as src/core.js Lift saveState/loadState keeps it in the
web's home (keep.js part `lift`, lunden.playerWorld): the stop it stands at, its height, its goal and whether the doors
are open, under `lift.<house>.at|height|target|open` in the save's additive real map KitchenValues (shared with coffee,
watering and blinds; no migration). BeginPlay puts the car back as loadState does (height clamped to the shaft, an
invalid stop or goal dropped, a car between stops without a goal sent to the nearest stop, open only at a stop, the
doors fully open or shut) and a car saved on the way continues to its goal. The lift writes whenever its stop, goal or
doors change and every CHECKPOINT seconds while it moves; not at EndPlay, so "Återställ hemmet" (#2625, ResetHome:
lunden.playerWorld is not in RESET_KEEP) starts every lift at its start stop again. The web keeps no lit button over a
reload and neither does this. Each client runs its own lifts (the web shares no lift state), so nothing goes to the room.
"""
import hashlib
from pathlib import Path

import lift_audio
import room_audio

PATH = "/Game/Lunden/Generated/Interaction/BP_LundenLift"
EVENT = "OnInteractableChanged"
FUNCTIONS = ("Rescue", "Stand", "Arrive", "Drive", "Doors", "Panels", "Buttons", "InDoorway", "Lights", "Press", "Pressing",
             "Show", "StepLift", "SoundDir", "SoundDoors", "SoundPass", "SoundArrive", "SoundHum", "SoundKeep", "RestoreLift", "SaveLift", "CheckpointLift")
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
WALL = 1.5      # cm, least half thickness of a blocking box (the car's panels are 3 cm)
THIN, WIDE = 2.5, 8.0   # cm, least thickness and second dimension of a car node that blocks (not the handrail, lamp, mirror)
# #2597: the panel's look (src/liftpanel.js Plate.draw / drawIndicator); colours are linear (sRGB #ffbe4d ring, #ff7a1a digits,
# #0b0b0c display); the pressed look darkens the face #eef0f1 to about #9fa4a8 (a black disc at 0.6)
FOLDER = "/Game/Lunden/Generated/Interaction"
DISC = FOLDER + "/M_LundenLiftDisc"
RING = FOLDER + "/MI_LundenLiftRing"
PRESS = FOLDER + "/MI_LundenLiftPress"
SCREEN = FOLDER + "/M_LundenLiftDisplay"
PLANE = "/Engine/BasicShapes/Plane.Plane"  # 100 cm square in XY, facing +Z, UV 0..1
FONT = "/Engine/EngineFonts/Roboto.Roboto"
RING_COLOUR = (1.0, 0.5149, 0.0742)
DIGIT = "(R=1.0,G=0.1946,B=0.0103,A=1.0)"
BLACK = "(R=0.0,G=0.0,B=0.0,A=1.0)"
BOARD = "(R=0.0033,G=0.0033,B=0.0037,A=1.0)"
BOARD_W, BOARD_H = 256, 96          # drawIndicator's canvas
TEXT_SCALE = 5.0                    # *assumption*: the engine Roboto scaled to the height of the web's bold 75 px digits (H x 0.78)
ARROW_LINES = 12                    # the filled triangle as horizontal strokes
LIFT_TO_PLATE = 0.3                 # cm, a button's pick point lies this far in front of its plate (liftpanel.js)
DISC_SHADER = "float d = length(UV - 0.5) * 2; return Opacity * saturate((1 - d) * 25) * saturate((d - Inner) * 25);"
SIGNATURE = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + lift_audio.SPEC.encode()).hexdigest()
SOUNDS = ("ClickSound", "DoorSound", "ChimeUp", "ChimeDown", "TickUp", "TickDown", "HumSound", "WhirrSound")
EAR = 110.0  # cm above the floor: liftpanel.js posAt() (the stop's floor + 1.1 m); the hum is 1 m up in the car (core.js)
HEARD_MAX = 200
# #2599: the saved state (BFL_LundenSave / SG_LundenSave of build_save.py)
LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
SAVE = "/Game/Lunden/Save/SG_LundenSave.SG_LundenSave_C"
SAVE_MAP = "KitchenValues"
MAP = "/Script/Engine.BlueprintMapLibrary:"
KS = "KismetStringLibrary:"
CHECKPOINT = 0.5    # s between saves while the car moves (*assumption*: the web writes the home only on leaving the page)


def controller(door, listener):
    import unreal as u
    import player_parts as pp
    assets, lib = pp.ASSETS, pp.BP
    materials()  # #2597: the graph names M_LundenLiftDisplay, so it must exist before the pin is set
    if assets.does_asset_exist(PATH):
        bp = assets.load_asset(PATH)
        if assets.get_metadata_tag(bp, "Lunden.SpecHash") == SIGNATURE:
            return bp.generated_class()
        pp.events(bp)
        for name in (EVENT, *FUNCTIONS):
            if lib.find_graph(bp, name):
                lib.remove_function_graph(bp, name)
    else:
        bp = lib.create_blueprint_asset_with_parent(PATH, listener)
    actor = lib.get_object_reference_type(u.Actor)
    fields = {"House": pp.NAME, "Stops": pp.array(pp.REAL), "Speed": pp.REAL, "Accel": pp.REAL, "DoorTime": pp.REAL,
              "Wait": pp.REAL, "RescueSpeed": pp.REAL, "DoorMin": pp.VEC, "DoorMax": pp.VEC,
              "CarDoors": pp.array(actor), "CarShut": pp.array(pp.VEC), "CarTravel": pp.array(pp.VEC),
              "Landing": pp.array(actor), "LandingShut": pp.array(pp.VEC), "LandingTravel": pp.array(pp.VEC),
              "ButtonIds": pp.array(pp.STRING), "ButtonStops": pp.array(pp.INT), "ButtonInCar": pp.array(pp.BOOL),
              "CarButtons": pp.INT, "At": pp.INT, "Target": pp.INT, "Height": pp.REAL,
              "Rings": pp.array(actor), "Presses": pp.array(actor), "Shows": pp.array(lib.get_object_reference_type(u.StaticMeshActor)),
              "Floors": pp.array(pp.STRING), "PressTime": pp.REAL, "DoorSpot": pp.VEC,
              **{name: lib.get_object_reference_type(u.SoundBase) for name in SOUNDS}}
    state = {"V": pp.REAL, "DoorOpen": pp.REAL, "WaitLeft": pp.REAL, "Open": pp.BOOL, "Busy": pp.BOOL, "Powered": pp.BOOL,
             "WasPowered": pp.BOOL, "Dirty": pp.BOOL, "LitStop": pp.INT, "LitInCar": pp.BOOL, "Linked": pp.INT,
             "Distance": pp.REAL, "Heading": pp.REAL, "Below": pp.INT, "Want": pp.BOOL, "Index": pp.INT,
             "ShownHeight": pp.REAL, "ShownDoor": pp.REAL, "Rides": pp.INT,
             "Ordered": pp.BOOL, "Echo": pp.BOOL, "PressLeft": pp.REAL, "PressAt": pp.INT, "Near": pp.INT, "Arrow": pp.INT,
             "Shown": pp.INT, "Board": lib.get_object_reference_type(u.TextureRenderTarget2D),
             "Display": lib.get_object_reference_type(u.MaterialInstanceDynamic),
             "PrevOpen": pp.BOOL, "PrevAt": pp.INT, "PrevNear": pp.INT, "Dir": pp.REAL, "HumHz": pp.REAL, "WhirrGain": pp.REAL,
             "Hum": lib.get_object_reference_type(u.AudioComponent), "Whirr": lib.get_object_reference_type(u.AudioComponent),
             "Heard": pp.array(pp.STRING), "HeardAt": pp.array(pp.VEC), "HeardTime": pp.array(pp.REAL),
             "SaveKey": pp.STRING, "Profile": pp.STRING, "SavedAt": pp.INT, "SavedTarget": pp.INT, "SavedOpen": pp.BOOL,
             "NextSave": pp.REAL, "LiftLoaded": pp.BOOL}
    pp.variables(bp, {**fields, **state})
    for name in fields:
        lib.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH)
    door_path = door.get_path_name()

    def ge0(g, name):
        return g.op("GreaterEqual_IntInt", A=g.get(name), B=0)

    def lt0(g, name):
        return g.op("Less_IntInt", A=g.get(name), B=0)

    def both(g, *values):
        first = values[0]
        for other in values[1:]:
            first = g.op("BooleanAND", A=first, B=other)
        return first

    def no(g, value):
        return g.op("Not_PreBool", A=value)

    def goal(g):
        return g.item(g.get("Stops"), g.get("Target"))

    def arrived(g):
        """The doors open and wait (src/core.js update / call)."""
        g.set("Open", True)
        g.set("WaitLeft", g.get("Wait"))

    # rescue(): down to the stop below at the rescue speed, then the doors open and stay open
    g, p = pp.function(bp, "Rescue", [("Elapsed", pp.REAL)])
    g.branch(no(g, g.get("Powered")))
    stood = g.branch(lt0(g, "At"))
    g.set("Below", 0)
    index, done = g.count(0, g.op("Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Stops")), B=1))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.item(g.get("Stops"), index),
                  B=g.op("Add_DoubleDouble", A=g.get("Height"), B=0.0001)))
    g.set("Below", index)
    g = g.fork(done, 500)
    g.set("V", g.op("Multiply_DoubleDouble", A=g.get("RescueSpeed"), B=-1))
    lower = g.op("Subtract_DoubleDouble", A=g.get("Height"), B=g.op("Multiply_DoubleDouble", A=g.get("RescueSpeed"), B=p["Elapsed"]))
    g.set("Height", g.op("FMax", A=lower, B=g.item(g.get("Stops"), g.get("Below"))))
    moving = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("Height"), B=g.item(g.get("Stops"), g.get("Below"))))
    g.set("V", 0)
    g.set("At", g.get("Below"))
    g.set("Open", True)
    g.fork(moving, 900).set("Open", False)
    g.fork(stood, 1300).set("Open", True)

    # standing at a stop: the doors wait for the visitor, then shut
    g, p = pp.function(bp, "Stand", [("Elapsed", pp.REAL)])
    g.branch(both(g, g.get("Powered"), ge0(g, "At"), lt0(g, "Target")))
    part_shut = both(g, g.get("Busy"), g.op("Greater_DoubleDouble", A=g.get("DoorOpen"), B=0))
    g.set("Open", g.op("BooleanOR", A=g.get("Open"), B=part_shut))
    g.branch(g.get("Open"))
    g.set("WaitLeft", g.op("Subtract_DoubleDouble", A=g.get("WaitLeft"), B=p["Elapsed"]))
    g.set("Open", no(g, both(g, g.op("LessEqual_DoubleDouble", A=g.get("WaitLeft"), B=0), no(g, g.get("Busy")),
                             g.op("GreaterEqual_DoubleDouble", A=g.get("DoorOpen"), B=1))))
    g.branch(g.get("Busy"))
    g.set("WaitLeft", g.op("FMax", A=g.get("WaitLeft"), B=1.5))

    # already at the wanted stop
    g, p = pp.function(bp, "Arrive")
    g.branch(both(g, g.get("Powered"), ge0(g, "Target"), g.op("EqualEqual_IntInt", A=g.get("Target"), B=g.get("At"))))
    g.set("Target", -1)
    g.set("Dirty", True)
    arrived(g)

    # close, then go
    g, p = pp.function(bp, "Drive", [("Elapsed", pp.REAL)])
    g.branch(both(g, g.get("Powered"), ge0(g, "Target")))
    g.set("Open", both(g, g.get("Busy"), ge0(g, "At")))
    clear = g.op("BooleanOR", A=lt0(g, "At"), B=no(g, g.get("Busy")))
    g.branch(both(g, g.op("LessEqual_DoubleDouble", A=g.get("DoorOpen"), B=0), clear))
    g.set("At", -1)
    g.set("Distance", g.op("Subtract_DoubleDouble", A=goal(g), B=g.get("Height")))
    g.set("Heading", g.op("SignOfFloat", A=g.get("Distance")))
    size = g.op("Abs", A=g.get("Distance"))
    braking = g.op("Sqrt", A=g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("Accel"), B=2), B=size))
    top = g.op("FMin", A=g.get("Speed"), B=g.op("Add_DoubleDouble", A=braking, B=5))  # +0.05 m/s
    faster = g.op("Add_DoubleDouble", A=g.op("Abs", A=g.get("V")), B=g.op("Multiply_DoubleDouble", A=g.get("Accel"), B=p["Elapsed"]))
    g.set("V", g.op("Multiply_DoubleDouble", A=g.op("FMin", A=faster, B=top), B=g.get("Heading")))
    g.set("Height", g.op("Add_DoubleDouble", A=g.get("Height"), B=g.op("Multiply_DoubleDouble", A=g.get("V"), B=p["Elapsed"])))
    left = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=goal(g), B=g.get("Height")), B=g.get("Heading"))
    g.branch(g.op("LessEqual_DoubleDouble", A=left, B=0))
    g.set("Height", goal(g))
    g.set("V", 0)
    g.set("At", g.get("Target"))
    g.set("Target", -1)
    g.set("Dirty", True)
    g.set("Rides", g.op("Add_IntInt", A=g.get("Rides"), B=1))
    arrived(g)

    # place(): the doors' share and everything that follows it
    g, p = pp.function(bp, "Panels", [("Moving", pp.array(actor)), ("Shut", pp.array(pp.VEC)), ("Travel", pp.array(pp.VEC)),
                                      ("Relative", pp.BOOL)])
    panel, i, _ = g.loop(p["Moving"])
    stop = g.op("Divide_IntInt", A=i, B=2)
    here = g.op("BooleanOR", A=p["Relative"], B=g.op("EqualEqual_IntInt", A=stop, B=g.get("At")))
    share = g.op("SelectFloat", A=g.get("DoorOpen"), B=0, bPickA=here)
    place = g.op("Add_VectorVector", A=g.item(p["Shut"], i), B=g.op("Multiply_VectorFloat", A=g.item(p["Travel"], i), B=share))
    landing = g.branch(p["Relative"])
    g.run("Actor:K2_SetActorRelativeLocation", target=panel, NewRelativeLocation=place, bSweep=False, bTeleport=False)
    g.fork(landing, 500).run("Actor:K2_SetActorLocation", target=panel, NewLocation=place, bSweep=False, bTeleport=False)

    g, p = pp.function(bp, "Doors", [("Elapsed", pp.REAL)])
    g.set("DoorOpen", g.op("FInterpTo_Constant", Current=g.get("DoorOpen"),
                           Target=g.op("SelectFloat", A=1, B=0, bPickA=g.get("Open")), DeltaTime=p["Elapsed"],
                           InterpSpeed=g.op("Divide_DoubleDouble", A=1, B=g.get("DoorTime"))))
    moved = g.op("NotEqual_DoubleDouble", A=g.get("Height"), B=g.get("ShownHeight"))
    g.branch(g.op("BooleanOR", A=moved, B=g.op("NotEqual_DoubleDouble", A=g.get("DoorOpen"), B=g.get("ShownDoor"))))
    g.set("ShownHeight", g.get("Height"))
    g.set("ShownDoor", g.get("DoorOpen"))
    spot = g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:K2_GetActorLocation"))
    g.run("Actor:K2_SetActorLocation", NewLocation=g.op("MakeVector", X=pp.out(spot, "X"), Y=pp.out(spot, "Y"), Z=g.get("Height")),
          bSweep=False, bTeleport=False)
    g.run(me + ":Panels", Moving=g.get("CarDoors"), Shut=g.get("CarShut"), Travel=g.get("CarTravel"), Relative=True)
    g.run(me + ":Panels", Moving=g.get("Landing"), Shut=g.get("LandingShut"), Travel=g.get("LandingTravel"), Relative=False)

    # src/liftpanel.js sync(): the ring of the last pressed button until the car is there; the car's buttons ride along
    g, p = pp.function(bp, "Buttons")
    g.branch(g.op("BooleanOR", A=g.get("Dirty"), B=g.op("Less_IntInt", A=g.get("Linked"), B=g.get("CarButtons"))))
    g.set("Dirty", False)
    g.set("Linked", 0)
    g.set("Echo", True)  # #2597: the buttons' change events raised from here are not presses
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=g.get("House"))
    one, _, looped = g.loop(pp.out(found, "OutActors"))
    g.fork(looped, 1300).set("Echo", False)
    button = g.cast(one, ["CastToActor"], u.Actor, door)
    g.set("Index", find(g, g.get("ButtonIds"), g.get("Id", door_path, button)))
    g.branch(ge0(g, "Index"))
    in_car = g.item(g.get("ButtonInCar"), g.get("Index"))
    lit = both(g, g.get("Powered"), ge0(g, "Target"), g.op("EqualEqual_BoolBool", A=in_car, B=g.get("LitInCar")),
               g.op("EqualEqual_IntInt", A=g.item(g.get("ButtonStops"), g.get("Index")), B=g.get("LitStop")))
    g.set("Want", lit)
    outside = g.branch(g.item(g.get("ButtonInCar"), g.get("Index")))
    g.set("Linked", g.op("Add_IntInt", A=g.get("Linked"), B=1))
    root, mine = (g.pure("Actor:K2_GetRootComponent", target=t) if t else g.pure("Actor:K2_GetRootComponent") for t in (button, None))
    parent = g.pure("SceneComponent:GetAttachParent", target=root)
    attached = g.branch(g.op("NotEqual_ObjectObject", A=parent, B=mine))
    node = g.call("SceneComponent:K2_AttachToComponent")
    g.step(node)
    pp.link(root, pp.inp(node, "self"))
    for name, source in {"Parent": mine, "LocationRule": "KeepWorld", "RotationRule": "KeepWorld", "ScaleRule": "KeepWorld"}.items():
        pp.feed(node, name, source)
    compare = g.g.add_branch_node()
    g.step(compare)
    for exit_pin in (outside, attached):
        pp.link(exit_pin, pp.inp(compare, "execute"))
    pp.feed(compare, "Condition", g.op("NotEqual_BoolBool", A=g.get("Want"), B=g.get("TargetOpen", door_path, button)))
    off = g.branch(g.get("Want"))
    g.run(door_path + ":OpenDoor", target=button)
    g.fork(off, 900).run(door_path + ":CloseDoor", target=button)

    # inDoorway(): a standing visitor in the doorway of the landing the car is at
    g, p = pp.function(bp, "InDoorway", [("Feet", pp.VEC)], [("Inside", pp.BOOL)], pure=True)
    point = g.node_of("KismetMathLibrary:BreakVector", InVec=p["Feet"])
    low = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("DoorMin"))
    high = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("DoorMax"))
    tests = []
    for axis in "XYZ":
        at = pp.out(point, axis)
        if axis == "Z":
            at = g.op("Subtract_DoubleDouble", A=at, B=g.get("Height"))
        tests += [g.op("Greater_DoubleDouble", A=at, B=pp.out(low, axis)), g.op("Less_DoubleDouble", A=at, B=pp.out(high, axis))]
    g.ret(Inside=both(g, *tests))

    # #2597 sync(): the ring of the last pressed button until the car is there (no ring without power)
    g, p = pp.function(bp, "Lights")
    ring, i, _ = g.loop(g.get("Rings"))
    lit = both(g, g.get("Powered"), ge0(g, "Target"),
               g.op("EqualEqual_BoolBool", A=g.item(g.get("ButtonInCar"), i), B=g.get("LitInCar")),
               g.op("EqualEqual_IntInt", A=g.item(g.get("ButtonStops"), i), B=g.get("LitStop")))
    g.run("Actor:SetActorHiddenInGame", target=ring, bNewHidden=no(g, lit))

    # pressed(): the pressed look for PressTime (a player's press, not the lift's own relighting)
    g, p = pp.function(bp, "Press", [("Number", pp.INT)])
    g.branch(no(g, g.get("Echo")))
    idle = g.branch(ge0(g, "PressAt"))
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("Presses"), g.get("PressAt")), bNewHidden=True)
    pp.link(idle, pp.inp(g.set("PressAt", p["Number"]), "execute"))
    g.set("PressLeft", g.get("PressTime"))
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("Presses"), g.get("PressAt")), bNewHidden=False)
    # #2598 pressed(): the click, at the button (its pressed-look disc lies on the plate)
    play(g, "ClickSound", "click", g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("Presses"), g.get("PressAt"))))

    g, p = pp.function(bp, "Pressing", [("Elapsed", pp.REAL)])
    g.branch(both(g, ge0(g, "PressAt"), g.op("Greater_DoubleDouble", A=g.get("PressLeft"), B=0)))
    g.set("PressLeft", g.op("Subtract_DoubleDouble", A=g.get("PressLeft"), B=p["Elapsed"]))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("PressLeft"), B=0))
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("Presses"), g.get("PressAt")), bNewHidden=True)
    g.set("PressAt", -1)

    # drawIndicator(): the nearest stop and, while moving, the direction; redrawn only when that changes
    g, p = pp.function(bp, "Show")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Board")))
    g.set("Near", 0)
    index, done = g.count(0, g.op("Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Stops")), B=1))
    off = lambda k: g.op("Abs", A=g.op("Subtract_DoubleDouble", A=g.item(g.get("Stops"), k), B=g.get("Height")))
    g.branch(g.op("Less_DoubleDouble", A=off(index), B=off(g.get("Near"))))
    g.set("Near", index)
    g = g.fork(done, 600)
    g.set("Arrow", g.op("SelectInt", A=g.op("FTrunc", A=g.op("SignOfFloat", A=g.get("V"))), B=0, bPickA=lt0(g, "At")))
    key = g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=g.get("Near"), B=3), B=g.op("Add_IntInt", A=g.get("Arrow"), B=1))
    g.branch(g.op("NotEqual_IntInt", A=g.op("SelectInt", A=key, B=-1, bPickA=g.get("Powered")), B=g.get("Shown")))
    g.set("Shown", g.op("SelectInt", A=key, B=-1, bPickA=g.get("Powered")))
    dark = g.branch(g.get("Powered"))
    g.run("KismetRenderingLibrary:ClearRenderTarget2D", TextureRenderTarget=g.get("Board"), ClearColor=BOARD)
    begin = g.node_of("KismetRenderingLibrary:BeginDrawCanvasToRenderTarget", TextureRenderTarget=g.get("Board"))
    canvas, context = pp.out(begin, "Canvas"), pp.out(begin, "Context")
    # #2724: without a renderer (-nullrhi) the board has no resource and Begin gives no canvas: close the draw, nothing more
    blank = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=canvas))
    g.fork(blank, 1500).run("KismetRenderingLibrary:EndDrawCanvasToRenderTarget", Context=context)
    still = g.branch(g.op("NotEqual_IntInt", A=g.get("Arrow"), B=0))
    # the triangle: apex a = H x 0.26 from the middle (up for +1), base 0.8 a the other side, half width 0.9 a at the base
    line, drawn = g.count(0, ARROW_LINES)
    a, cx, cy = BOARD_H * 0.26, BOARD_W * 0.2, BOARD_H / 2
    heading = g.op("Conv_IntToDouble", InInt=g.get("Arrow"))
    t = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=line), B=ARROW_LINES)
    y = g.op("Lerp", A=g.op("Subtract_DoubleDouble", A=cy, B=g.op("Multiply_DoubleDouble", A=heading, B=a)),
             B=g.op("Add_DoubleDouble", A=cy, B=g.op("Multiply_DoubleDouble", A=heading, B=a * 0.8)), Alpha=t)
    half = g.op("Multiply_DoubleDouble", A=t, B=a * 0.9)
    g.run("Canvas:K2_DrawLine", target=canvas,
          ScreenPositionA=g.op("MakeVector2D", X=g.op("Subtract_DoubleDouble", A=cx, B=half), Y=y),
          ScreenPositionB=g.op("MakeVector2D", X=g.op("Add_DoubleDouble", A=cx, B=half), Y=y),
          Thickness=a * 1.8 / ARROW_LINES + 1.2, RenderColor=DIGIT)
    text = g.call("/Script/Engine.Canvas:K2_DrawText")
    for exit_pin in (drawn, still):
        pp.link(exit_pin, pp.inp(text, "execute"))
    pp.link(canvas, pp.inp(text, "self"))
    left = g.op("SelectFloat", A=BOARD_W * 0.58, B=BOARD_W * 0.5, bPickA=g.op("NotEqual_IntInt", A=g.get("Arrow"), B=0))
    for name, source in {"RenderFont": FONT, "RenderText": g.item(g.get("Floors"), g.get("Near")),
                         "ScreenPosition": g.op("MakeVector2D", X=left, Y=BOARD_H * 0.54),
                         "Scale": g.op("MakeVector2D", X=TEXT_SCALE, Y=TEXT_SCALE), "RenderColor": DIGIT, "ShadowColor": "(R=0,G=0,B=0,A=0)",
                         "ShadowOffset": "(X=0.0,Y=0.0)", "bCentreX": True, "bCentreY": True}.items():
        pp.feed(text, name, source)
    after = g.fork(pp.out(text, "then"), 900)
    after.run("KismetRenderingLibrary:EndDrawCanvasToRenderTarget", Context=context)
    g.fork(dark, 1200).run("KismetRenderingLibrary:ClearRenderTarget2D", TextureRenderTarget=g.get("Board"), ClearColor=BLACK)

    sound_functions(bp, me)  # (#2598: before StepLift, which calls them)
    save_functions(bp, me)

    g, p = pp.function(bp, "StepLift", [("Elapsed", pp.REAL), ("Visitor", pp.BOOL), ("Mains", pp.BOOL)])
    g.set("Busy", p["Visitor"])
    g.set("Powered", p["Mains"])
    same = g.branch(g.op("NotEqual_BoolBool", A=g.get("Powered"), B=g.get("WasPowered")))
    g.set("WasPowered", g.get("Powered"))
    g.set("Dirty", True)
    g.set("Target", g.op("SelectInt", A=g.get("Target"), B=-1, bPickA=g.get("Powered")))
    rescue = g.run(me + ":Rescue", Elapsed=p["Elapsed"])
    pp.link(same, pp.inp(rescue, "execute"))
    g.run(me + ":Stand", Elapsed=p["Elapsed"])
    g.run(me + ":Arrive")
    g.run(me + ":Drive", Elapsed=p["Elapsed"])
    g.run(me + ":Doors", Elapsed=p["Elapsed"])
    g.run(me + ":Lights")
    g.run(me + ":Pressing", Elapsed=p["Elapsed"])
    g.run(me + ":Show")
    for name in ("SoundDir", "SoundPass", "SoundArrive", "SoundDoors"):  # (sync(): the chimes before the slide)
        g.run(me + ":" + name)
    g.run(me + ":SoundHum", Elapsed=p["Elapsed"])
    g.run(me + ":SoundKeep")
    g.run(me + ":Buttons")

    # call(): a press on one of this lift's buttons
    editor = pp.GRAPH.get_graph_editor(lib.add_function_override(bp, EVENT))
    entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    number = find(g, g.get("ButtonIds"), pp.out(entry, "Id"))
    g.branch(g.op("GreaterEqual_IntInt", A=number, B=0))
    g.set("Dirty", True)  # a second press switches the interactable off: Buttons lights it again
    g.run(me + ":Press", Number=number)
    g.branch(pp.out(entry, "IsOpen"))
    g.set("LitStop", g.item(g.get("ButtonStops"), number))
    g.set("LitInCar", g.item(g.get("ButtonInCar"), number))
    away = g.branch(both(g, lt0(g, "Target"), g.op("EqualEqual_IntInt", A=g.get("At"), B=g.get("LitStop"))))
    arrived(g)
    g.fork(away, 600).set("Target", g.get("LitStop"))

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(me + ":RestoreLift")  # #2599
    snapshot(g)  # what is on disk now: nothing to write until it changes
    g.set("Dirty", True)
    g.set("WasPowered", True)
    g.set("ShownHeight", -1e7)  # #2599: the first tick places the car and its doors, wherever the save put them
    g.set("PressAt", -1)
    g.set("Shown", -9)
    g.set("PrevAt", g.get("At"))
    g.set("PrevOpen", g.get("Open"))
    g.set("PrevNear", -1)
    # #2597: the lift's indicator picture (drawIndicator's canvas), shared by the car's and the landings' indicators
    g.set("Board", g.pure("KismetRenderingLibrary:CreateRenderTarget2D", Width=BOARD_W, Height=BOARD_H, Format="RTF_RGBA8_SRGB",
                          ClearColor=BOARD))
    g.set("Display", g.pure("KismetMaterialLibrary:CreateDynamicMaterialInstance", Parent=SCREEN + "." + SCREEN.rsplit("/", 1)[1]))
    g.run("MaterialInstanceDynamic:SetTextureParameterValue", target=g.get("Display"), ParameterName="Display", Value=g.get("Board"))
    show, _, _ = g.loop(g.get("Shows"))
    g.run("PrimitiveComponent:SetMaterial", target=g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", target=show),
          ElementIndex=0, Material=g.get("Display"))
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    mains = g.op("Greater_DoubleDouble", B=0.01, A=g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC,
                                                          ParameterName="PowerAvailable"))
    g.set("Powered", mains)
    g.set("Busy", False)
    who = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=who))
    # the rider moves after the car in the same frame (the car's boxes are attached actors, so the engine does not know)
    ordered = g.branch(no(g, g.get("Ordered")))
    g.set("Ordered", True)
    own = g.pure("ActorComponent:GetOwner", target=g.pure("Actor:K2_GetRootComponent"))
    g.run("ActorComponent:AddTickPrerequisiteActor", target=g.get("CharacterMovement", "/Script/Engine.Character", target=who),
          PrerequisiteActor=own)
    capsule = g.get("CapsuleComponent", "/Script/Engine.Character", target=who)
    point = g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:K2_GetActorLocation", target=who))
    feet = g.op("Subtract_DoubleDouble", A=pp.out(point, "Z"), B=g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=capsule))
    busy = g.set("Busy", g.pure(me + ":InDoorway", result="Inside", Feet=g.op("MakeVector", X=pp.out(point, "X"), Y=pp.out(point, "Y"), Z=feet)))
    pp.link(ordered, pp.inp(busy, "execute"))
    step = g.run(me + ":StepLift", Elapsed=g.op("FMin", A=pp.out(tick, "DeltaSeconds"), B=0.1), Visitor=g.get("Busy"), Mains=g.get("Powered"))
    pp.link(absent, pp.inp(step, "execute"))
    g.run(me + ":CheckpointLift")  # #2599
    pp.compiled(bp)
    assets.set_metadata_tag(bp, "Lunden.SpecHash", SIGNATURE)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def snapshot(g):
    """#2599: the state SaveLift last wrote (CheckpointLift compares with it)."""
    g.set("SavedAt", g.get("At"))
    g.set("SavedTarget", g.get("Target"))
    g.set("SavedOpen", g.get("Open"))


def save_functions(bp, me):
    """#2599: src/core.js Lift loadState (RestoreLift, from BeginPlay) and saveState (SaveLift, from CheckpointLift each
    tick when the stop, the goal or the doors changed, and every CHECKPOINT seconds while the car moves)."""
    import player_parts as pp

    def key(g, name):
        return g.pure(KS + "Concat_StrStr", A=g.get("SaveKey"), B="." + name)

    def find(g, row, name):
        return g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, name))

    def stop_or_none(g, number):
        """A saved stop index: the stop when it is one of this lift's, else -1 (loadState's Number.isInteger test)."""
        k = g.op("Round", A=number)
        last = g.op("Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Stops")), B=1)
        ok = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=k, B=0), B=g.op("LessEqual_IntInt", A=k, B=last))
        return g.op("SelectInt", A=k, B=-1, bPickA=ok)

    g, _ = pp.function(bp, "RestoreLift")
    house = g.pure(KS + "Conv_NameToString", InName=g.get("House"))
    g.set("SaveKey", g.pure(KS + "Replace", SourceString=house, From="lift-house:", To="lift."))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    g.set("LiftLoaded", True)
    row = g.get(SAVE_MAP, SAVE, saved)
    height = find(g, row, "height")
    g.branch(pp.out(height, "ReturnValue"))  # nothing saved: the start stop the level was built with
    last = g.op("Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Stops")), B=1)
    g.set("Height", g.op("FClamp", Value=pp.out(height, "Value"), Min=g.item(g.get("Stops"), 0), Max=g.item(g.get("Stops"), last)))
    g.set("At", stop_or_none(g, pp.out(find(g, row, "at"), "Value")))
    g.set("Target", stop_or_none(g, pp.out(find(g, row, "target"), "Value")))
    opened = g.op("Greater_DoubleDouble", A=pp.out(find(g, row, "open"), "Value"), B=0.5)
    g.set("Open", g.op("BooleanAND", A=opened, B=g.op("GreaterEqual_IntInt", A=g.get("At"), B=0)))
    g.set("DoorOpen", g.op("SelectFloat", A=1, B=0, bPickA=g.get("Open")))
    g.set("ShownDoor", -1)
    g.set("WaitLeft", g.get("Wait"))
    g.set("V", 0)
    g.set("LitStop", -1)  # the web's panel keeps no lit button over a reload
    # between stops without a goal: the nearest stop becomes the goal (loadState)
    g.branch(g.op("BooleanAND", A=g.op("Less_IntInt", A=g.get("At"), B=0), B=g.op("Less_IntInt", A=g.get("Target"), B=0)))
    g.set("Target", 0)
    index, _ = g.count(1, last)
    off = lambda k: g.op("Abs", A=g.op("Subtract_DoubleDouble", A=g.item(g.get("Stops"), k), B=g.get("Height")))
    g.branch(g.op("Less_DoubleDouble", A=off(index), B=off(g.get("Target"))))
    g.set("Target", index)

    g, _ = pp.function(bp, "SaveLift")
    g.branch(g.get("LiftLoaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(KS + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))  # (another player's save)
    for name, number in (("height", g.get("Height")), ("at", g.op("Conv_IntToDouble", InInt=g.get("At"))),
                         ("target", g.op("Conv_IntToDouble", InInt=g.get("Target"))),
                         ("open", g.op("SelectFloat", A=1, B=0, bPickA=g.get("Open")))):
        g.run(MAP + "Map_Add", TargetMap=g.get(SAVE_MAP, SAVE, saved), Key=key(g, name), Value=number)
    g.run(LIBRARY + ":WriteSave", Save=saved)

    g, _ = pp.function(bp, "CheckpointLift")
    changed = g.op("BooleanOR", A=g.op("NotEqual_IntInt", A=g.get("At"), B=g.get("SavedAt")),
                   B=g.op("BooleanOR", A=g.op("NotEqual_IntInt", A=g.get("Target"), B=g.get("SavedTarget")),
                          B=g.op("NotEqual_BoolBool", A=g.get("Open"), B=g.get("SavedOpen"))))
    elapsed = g.pure("GameplayStatics:GetTimeSeconds")
    due = g.op("BooleanAND", A=g.op("Less_IntInt", A=g.get("At"), B=0),
               B=g.op("GreaterEqual_DoubleDouble", A=elapsed, B=g.get("NextSave")))
    g.branch(g.op("BooleanOR", A=changed, B=due))
    g.set("NextSave", g.op("Add_DoubleDouble", A=elapsed, B=CHECKPOINT))
    snapshot(g)
    g.run(me + ":SaveLift")


def play(g, sound, label, location):
    """#2598: one positional one-shot (the storage attenuation and the Effects class come with the wave), logged."""
    g.run(room_audio.PLAY, Sound=g.get(sound), Location=location)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Heard"), NewItem=label)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("HeardAt"), NewItem=location)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("HeardTime"), NewItem=g.pure("GameplayStatics:GetTimeSeconds"))


def sound_functions(bp, me):
    """#2598: src/liftpanel.js sync()'s sounds and core.js's hum, one small function per sound (run after Show, which
    finds the nearest stop `Near`)."""
    import player_parts as pp

    def doorway(g, z):
        """The landing's doorway in the plan, `z` cm high (liftpanel.js posAt: the panel's x, the shaft's front)."""
        middle = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("DoorSpot"))
        return g.op("MakeVector", X=pp.out(middle, "X"), Y=pp.out(middle, "Y"), Z=g.op("Add_DoubleDouble", A=z, B=EAR))

    def stopped(g):
        return g.op("GreaterEqual_IntInt", A=g.get("At"), B=0)

    # if (lift.v) state.dir = Math.sign(lift.v)
    g, _ = pp.function(bp, "SoundDir")
    g.branch(g.op("NotEqual_DoubleDouble", A=g.get("V"), B=0))
    g.set("Dir", g.op("SignOfFloat", A=g.get("V")))

    # the doors start to open / close (also in a power cut): at the stop's doorway (at ?? nearest)
    g, _ = pp.function(bp, "SoundDoors")
    g.branch(g.op("NotEqual_BoolBool", A=g.get("Open"), B=g.get("PrevOpen")))
    opening = g.op("BooleanAND", A=g.get("Open"), B=g.op("Less_DoubleDouble", A=g.get("DoorOpen"), B=1))
    closing = g.op("BooleanAND", A=g.op("Not_PreBool", A=g.get("Open")), B=g.op("Greater_DoubleDouble", A=g.get("DoorOpen"), B=0))
    moving = g.op("BooleanOR", A=opening, B=closing)
    g.branch(moving)
    stop = g.op("SelectInt", A=g.get("At"), B=g.get("Near"), bPickA=stopped(g))
    play(g, "DoorSound", "door", doorway(g, g.item(g.get("Stops"), stop)))

    # passing a floor: moving, the nearest stop changed and it is not the goal; the quiet tick
    g, _ = pp.function(bp, "SoundPass")
    g.branch(g.op("BooleanAND", A=g.get("Powered"), B=g.op("Less_IntInt", A=g.get("At"), B=0)))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("PrevNear"), B=0))
    g.branch(g.op("BooleanAND", A=g.op("NotEqual_IntInt", A=g.get("Near"), B=g.get("PrevNear")),
                  B=g.op("NotEqual_IntInt", A=g.get("Near"), B=g.get("Target"))))
    up = g.op("GreaterEqual_DoubleDouble", A=g.get("Dir"), B=0)
    at = doorway(g, g.get("Height"))
    down = g.branch(up)
    play(g, "TickUp", "tick-up", at)
    play(g.fork(down, 600), "TickDown", "tick-down", at)

    # arrived: the two-note chime
    g, _ = pp.function(bp, "SoundArrive")
    g.branch(g.op("BooleanAND", A=g.get("Powered"), B=g.op("BooleanAND", A=stopped(g),
                                                            B=g.op("Less_IntInt", A=g.get("PrevAt"), B=0))))
    at = doorway(g, g.get("Height"))
    down = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("Dir"), B=0))
    play(g, "ChimeUp", "chime-up", at)
    play(g.fork(down, 600), "ChimeDown", "chime-down", at)

    # the drive's hum while the car drives under power (core.js: liftHum on departure, stop() on arrival or mains off)
    g, p = pp.function(bp, "SoundHum", [("Elapsed", pp.REAL)])
    playing = lambda h: h.pure("KismetSystemLibrary:IsValid", Object=h.get("Hum"))
    idle = g.branch(g.op("BooleanAND", A=g.get("Powered"), B=g.op("Less_IntInt", A=g.get("At"), B=0)))
    started = g.branch(g.op("Not_PreBool", A=playing(g)))
    for var, sound in (("Hum", "HumSound"), ("Whirr", "WhirrSound")):
        voice = g.pure("GameplayStatics:SpawnSoundAttached", Sound=g.get(sound), AttachToComponent=g.pure("Actor:K2_GetRootComponent"),
                       Location=f"(X=0.0,Y=0.0,Z={EAR - 10:.1f})", LocationType="KeepRelativeOffset",
                       bStopWhenAttachedToDestroyed=True, bAutoDestroy=True)
        g.set(var, voice)
    # the spawn gives no component while the lift is out of earshot (or without an audio device): try again next frame
    whirring = lambda h: h.pure("KismetSystemLibrary:IsValid", Object=h.get("Whirr"))
    g.branch(g.op("BooleanAND", A=playing(g), B=whirring(g)))
    for var in ("Hum", "Whirr"):
        g.run("AudioComponent:FadeIn", target=g.get(var), FadeInDuration=lift_audio.FADE_IN, FadeVolumeLevel=1.0,
              StartTime=0.0, FadeCurve="Linear")
    g.set("HumHz", lift_audio.HUM_HZ)
    g.set("WhirrGain", lift_audio.WHIRR_GAIN)
    # move(pos, speed): speed = 2 |v| (m/s); setTargetAtTime(target, now, 0.3) each frame
    follow = g.g.add_set_member_variable_node("HumHz")
    g.step(follow)
    pp.link(started, pp.inp(follow, "execute"))
    k = g.op("Subtract_DoubleDouble", A=1, B=g.op("Exp", A=g.op("Divide_DoubleDouble", A=g.op(
        "Multiply_DoubleDouble", A=p["Elapsed"], B=-1), B=lift_audio.SMOOTH)))
    speed = g.op("Multiply_DoubleDouble", A=g.op("Abs", A=g.get("V")), B=0.02)  # cm/s -> 2 x m/s
    for var, base, slope in (("HumHz", 50, 14), ("WhirrGain", 0.008, 0.006)):
        target = g.op("Add_DoubleDouble", A=base, B=g.op("Multiply_DoubleDouble", A=speed, B=slope))
        value = g.op("Add_DoubleDouble", A=g.get(var), B=g.op("Multiply_DoubleDouble", A=k, B=g.op(
            "Subtract_DoubleDouble", A=target, B=g.get(var))))
        if var == "HumHz":
            pp.feed(follow, var, value)
        else:
            g.set(var, value)
    g.run("AudioComponent:SetPitchMultiplier", target=g.get("Hum"),
          NewPitchMultiplier=g.op("Divide_DoubleDouble", A=g.get("HumHz"), B=lift_audio.HUM_BAKED_HZ))
    g.branch(whirring(g))
    g.run("AudioComponent:SetVolumeMultiplier", target=g.get("Whirr"),
          NewVolumeMultiplier=g.op("Divide_DoubleDouble", A=g.get("WhirrGain"), B=lift_audio.WHIRR_GAIN))
    g = g.fork(idle, 900)
    g.branch(playing(g))
    for var, sounding in (("Hum", None), ("Whirr", whirring)):
        if sounding:
            g.branch(sounding(g))
        g.run("AudioComponent:FadeOut", target=g.get(var), FadeOutDuration=lift_audio.FADE_OUT, FadeVolumeLevel=0.0,
              FadeCurve="Linear")
        g.step(g.g.add_set_member_variable_node(var))  # cleared: the faded voice destroys itself

    # what the next frame compares with; the log keeps the last HEARD_MAX
    g, _ = pp.function(bp, "SoundKeep")
    g.set("PrevOpen", g.get("Open"))
    g.set("PrevAt", g.get("At"))
    g.set("PrevNear", g.get("Near"))
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Heard")), B=HEARD_MAX))
    for var in ("Heard", "HeardAt", "HeardTime"):
        g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get(var))


def materials():
    """#2597: the translucent unlit disc (ring, pressed look) and the indicator's unlit picture, at the game's display gain."""
    if _MADE:
        return _MADE
    import unreal as u
    from river_material import display_gain
    assets, mel, tools = u.EditorAssetLibrary, u.MaterialEditingLibrary, u.AssetToolsHelpers.get_asset_tools()
    import asset_reuse  # #3161
    made = {}
    for path in (DISC, SCREEN):
        if assets.does_asset_exist(path) and assets.get_metadata_tag(assets.load_asset(path), "Lunden.SpecHash") == SIGNATURE:
            made[path] = assets.load_asset(path)
            continue
        m = asset_reuse.fresh_material(path)  # (#3161: emptied in place, not deleted: the lift buttons use it)
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        gain = mel.create_material_expression(m, u.MaterialExpressionConstant, -600, -200)
        gain.set_editor_property("r", display_gain())
        glow = mel.create_material_expression(m, u.MaterialExpressionMultiply, -250, 0)
        mel.connect_material_expressions(gain, "", glow, "B")
        if path == DISC:
            m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
            colour = mel.create_material_expression(m, u.MaterialExpressionVectorParameter, -600, 0)
            colour.set_editor_property("parameter_name", "Colour")
            mel.connect_material_expressions(colour, "", glow, "A")
            custom = mel.create_material_expression(m, u.MaterialExpressionCustom, -400, 250)
            custom.set_editor_property("code", DISC_SHADER)
            custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
            inputs = []
            for n in ("UV", "Inner", "Opacity"):
                ci = u.CustomInput()
                ci.set_editor_property("input_name", n)
                inputs.append(ci)
            custom.set_editor_property("inputs", inputs)
            mel.connect_material_expressions(mel.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -800, 200), "", custom, "UV")
            for k, (n, v) in enumerate((("Inner", 0.0), ("Opacity", 1.0))):
                par = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -800, 300 + 100 * k)
                par.set_editor_property("parameter_name", n)
                par.set_editor_property("default_value", v)
                mel.connect_material_expressions(par, "", custom, n)
            mel.connect_material_property(custom, "", u.MaterialProperty.MP_OPACITY)
        else:
            tex = mel.create_material_expression(m, u.MaterialExpressionTextureSampleParameter2D, -600, 0)
            tex.set_editor_property("parameter_name", "Display")
            tex.set_editor_property("texture", u.load_asset("/Engine/EngineResources/Black.Black"))
            # the exported indicator plane's V runs bottom-up against the canvas' rows (the glTF image is flipped)
            flip = mel.create_material_expression(m, u.MaterialExpressionCustom, -850, 0)
            flip.set_editor_property("code", "return float2(UV.x, 1 - UV.y);")
            flip.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
            ci = u.CustomInput()
            ci.set_editor_property("input_name", "UV")
            flip.set_editor_property("inputs", [ci])
            mel.connect_material_expressions(mel.create_material_expression(m, u.MaterialExpressionTextureCoordinate, -1050, 0), "", flip, "UV")
            mel.connect_material_expressions(flip, "", tex, "UVs")
            mel.connect_material_expressions(tex, "RGB", glow, "A")
            # #3302: the indicator planes it is set on (spawn) are Nanite meshes; without the saved usage a packaged
            # game may draw them with the default material. The translucent disc stays off Nanite (#2871).
            mel.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_NANITE, True)
        mel.connect_material_property(glow, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        mel.recompile_material(m)
        assets.set_metadata_tag(m, "Lunden.SpecHash", SIGNATURE)
        assets.save_loaded_asset(m, only_if_is_dirty=False)
        made[path] = m
    for path, colour, inner, opacity in ((RING, RING_COLOUR, 1 / 1.32, 1.0), (PRESS, (0, 0, 0), -1.0, 0.6)):
        mi = asset_reuse.fresh_instance(path, made[DISC])  # (#3161: in place, its overrides cleared)
        mel.set_material_instance_vector_parameter_value(mi, "Colour", u.LinearColor(*colour, 1.0))
        mel.set_material_instance_scalar_parameter_value(mi, "Inner", inner)
        mel.set_material_instance_scalar_parameter_value(mi, "Opacity", opacity)
        assets.save_loaded_asset(mi, only_if_is_dirty=False)
        made[path] = mi
    _MADE.update(made)
    return made


_MADE = {}  # (made once per editor run: the four lifts share them)


def overlay(actors, label, tag, centre, normal, size, material):
    """A hidden flat disc (the engine plane) facing `normal` at `centre`, `size` cm across, that never blocks or shades."""
    import unreal as u
    a = actors.spawn_actor_from_class(u.StaticMeshActor, centre, u.MathLibrary.make_rot_from_z(normal))
    a.set_actor_label(label)
    a.tags = [u.Name(tag)]
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(u.load_asset(PLANE))
    c.set_material(0, material)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_editor_property("cast_shadow", False)
    a.set_actor_scale3d(u.Vector(size / 100, size / 100, 1))
    a.set_actor_hidden_in_game(True)
    return a


def find(g, array_pin, item):
    import player_parts as pp
    node = g.call("KismetArrayLibrary:Array_Find")
    pp.feed(node, "TargetArray", array_pin)
    pp.feed(node, "ItemToFind", item)
    return pp.out(node, "ReturnValue")


def spawn(actors, cls, row, buttons, by_id, box, movable, attach):
    """The lift's car with its nodes, the panels on their boxes, and the state it starts in."""
    import unreal as u

    def bounds(a):
        c, e = a.get_actor_bounds(False)
        return [c.x, c.y, c.z], [e.x, e.y, e.z]

    doors = row["carDoors"] + [d for stop in row["landing"] for d in stop]
    missing = [i for i in row["car"] + [d["id"] for d in doors] if i not in by_id]
    if missing:
        raise RuntimeError(f"Lift {row['house']}: imported nodes missing: {missing}")
    stops = [p["unreal"][2] for p in row["stops"]]
    start = stops[row["start"]]
    middle, _ = bounds(by_id[row["car"][0]])
    lift = actors.spawn_actor_from_class(cls, u.Vector(middle[0], middle[1], start))
    lift.set_actor_label(f"Hiss {row['house'].upper()}")
    lift.tags = [u.Name("lift-control:" + row["house"])]
    lift.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    solid = 0
    for ident in row["car"]:
        leaf = by_id[ident]
        movable(leaf)
        attach(leaf, lift)
        centre, half = bounds(leaf)
        thin, second, _ = sorted(2 * v for v in half)
        if thin >= THIN and second >= WIDE:
            b = box(actors, lift, ident + " collision", "lift-car:" + ident, centre, [max(WALL, v) for v in half])
            b.get_component_by_class(u.BoxComponent).set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_YES)
            solid += 1
    if solid < 6:
        raise RuntimeError(f"Lift {row['house']}: only {solid} blocking car parts")

    def panel(d, parent):
        leaf = by_id[d["id"]]
        centre, half = bounds(leaf)
        b = box(actors, parent or leaf, d["id"] + " collision", "lift-door:" + d["id"], centre, [max(WALL, v) for v in half])
        if parent is None:
            b.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        movable(leaf)
        attach(leaf, b)
        return b, centre, u.Vector(*d["travel"]["unreal"])

    here = lift.get_actor_location()
    car = [panel(d, lift) for d in row["carDoors"]]
    landing = [panel(d, None) for stop in row["landing"] for d in stop]
    mine = [b for b in buttons if b["house"] == row["house"]]
    values = {
        "House": u.Name("lift-house:" + row["house"]), "Stops": stops, "Speed": 100 * row["speed"], "Accel": 100 * row["accel"],
        "DoorTime": row["doorTime"], "Wait": row["wait"], "RescueSpeed": 100 * row["rescue"],
        "DoorMin": u.Vector(*[min(a, b) for a, b in zip(row["doorway"]["min"]["unreal"], row["doorway"]["max"]["unreal"])]),
        "DoorMax": u.Vector(*[max(a, b) for a, b in zip(row["doorway"]["min"]["unreal"], row["doorway"]["max"]["unreal"])]),
        "CarDoors": [b for b, _, _ in car], "CarShut": [u.Vector(c[0] - here.x, c[1] - here.y, c[2] - here.z) for _, c, _ in car],
        "CarTravel": [t for _, _, t in car], "Landing": [b for b, _, _ in landing],
        "LandingShut": [u.Vector(*c) for _, c, _ in landing], "LandingTravel": [t for _, _, t in landing],
        "ButtonIds": [b["id"] for b in mine], "ButtonStops": [b["stop"] for b in mine],
        "ButtonInCar": [b["kind"] == "car" for b in mine], "CarButtons": sum(b["kind"] == "car" for b in mine),
        "At": row["start"], "Target": -1, "Height": start}
    # #2598: the lift's sounds (lift_audio.py, baked once per editor run)
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    waves = lift_audio.build(project, [row["doorTime"]])
    lo, hi = row["doorway"]["min"]["unreal"], row["doorway"]["max"]["unreal"]
    values.update({"DoorSpot": u.Vector((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0), "ClickSound": waves["Click"], "DoorSound": waves[("Door", row["doorTime"])], "ChimeUp": waves["ChimeUp"],
                   "ChimeDown": waves["ChimeDown"], "TickUp": waves["TickUp"], "TickDown": waves["TickDown"],
                   "HumSound": waves["Hum"], "WhirrSound": waves["Whirr"]})
    panel = row.get("panel")
    if panel:  # #2597: the rings, the pressed look and the indicators (the car's ride along with the car)
        made = materials()
        rings, presses = [], []
        for b in mine:
            n = u.Vector(*b["normal"])
            n.normalize()
            at = u.Vector(*b["position"]["unreal"])
            ring = overlay(actors, b["id"] + " ring", "lift-ring:" + b["id"], at - n * (LIFT_TO_PLATE - 0.1), n,
                           2 * panel["radius"] * panel["ring"], made[RING])
            press = overlay(actors, b["id"] + " press", "lift-press:" + b["id"], at - n * (LIFT_TO_PLATE - 0.15), n,
                            2 * panel["radius"], made[PRESS])
            if b["kind"] == "car":
                for a in (ring, press):
                    a.attach_to_actor(lift, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
            rings.append(ring)
            presses.append(press)
        shows = [by_id[i["id"]] for i in panel["indicators"]]
        for s in shows:
            s.static_mesh_component.set_material(0, made[SCREEN])
        values.update({"Rings": rings, "Presses": presses, "Shows": shows, "Floors": panel["floors"],
                       "PressTime": panel["pressSeconds"]})
    for name, value in values.items():
        lift.set_editor_property(name, value)
    return lift
