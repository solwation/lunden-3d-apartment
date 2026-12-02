"""#2329. The moving lifts of Hus L, A, B and C, built by build_interaction.py (not run on its own).

One BP_LundenLift per lift in the house's interaction level is the car: the exported car nodes hang on it with blocking
boxes, each door panel hangs on its own blocking box. The functions transcribe src/core.js Lift (update, rescue, place)
and the lit buttons of src/liftpanel.js; every number comes from measurements.json `interaction.lifts`. The blueprint is
an interaction listener (#2312): a press on one of its buttons (Level_lift_buttons, in another level) reaches it as the
change event, and the tick attaches the car's buttons to it once their level is loaded.
"""
import hashlib
from pathlib import Path

PATH = "/Game/Lunden/Generated/Interaction/BP_LundenLift"
EVENT = "OnInteractableChanged"
FUNCTIONS = ("Rescue", "Stand", "Arrive", "Drive", "Doors", "Panels", "Buttons", "InDoorway", "StepLift")
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
WALL = 1.5      # cm, least half thickness of a blocking box (the car's panels are 3 cm)
THIN, WIDE = 2.5, 8.0   # cm, least thickness and second dimension of a car node that blocks (not the handrail, lamp, mirror)
SIGNATURE = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def controller(door, listener):
    import unreal as u
    import player_parts as pp
    assets, lib = pp.ASSETS, pp.BP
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
              "CarButtons": pp.INT, "At": pp.INT, "Target": pp.INT, "Height": pp.REAL}
    state = {"V": pp.REAL, "DoorOpen": pp.REAL, "WaitLeft": pp.REAL, "Open": pp.BOOL, "Busy": pp.BOOL, "Powered": pp.BOOL,
             "WasPowered": pp.BOOL, "Dirty": pp.BOOL, "LitStop": pp.INT, "LitInCar": pp.BOOL, "Linked": pp.INT,
             "Distance": pp.REAL, "Heading": pp.REAL, "Below": pp.INT, "Want": pp.BOOL, "Index": pp.INT,
             "ShownHeight": pp.REAL, "ShownDoor": pp.REAL, "Rides": pp.INT,
             "Ordered": pp.BOOL}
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
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=g.get("House"))
    one, _, _ = g.loop(pp.out(found, "OutActors"))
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
    g.run(me + ":Buttons")

    # call(): a press on one of this lift's buttons
    editor = pp.GRAPH.get_graph_editor(lib.add_function_override(bp, EVENT))
    entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    number = find(g, g.get("ButtonIds"), pp.out(entry, "Id"))
    g.branch(g.op("GreaterEqual_IntInt", A=number, B=0))
    g.set("Dirty", True)  # a second press switches the interactable off: Buttons lights it again
    g.branch(pp.out(entry, "IsOpen"))
    g.set("LitStop", g.item(g.get("ButtonStops"), number))
    g.set("LitInCar", g.item(g.get("ButtonInCar"), number))
    away = g.branch(both(g, lt0(g, "Target"), g.op("EqualEqual_IntInt", A=g.get("At"), B=g.get("LitStop"))))
    arrived(g)
    g.fork(away, 600).set("Target", g.get("LitStop"))

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.set("Dirty", True)
    g.set("WasPowered", True)
    g.set("ShownHeight", g.get("Height"))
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
    pp.compiled(bp)
    assets.set_metadata_tag(bp, "Lunden.SpecHash", SIGNATURE)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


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
    for name, value in values.items():
        lift.set_editor_property(name, value)
    return lift
