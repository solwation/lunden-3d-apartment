"""Build the playable local boule court next to the imported courtyard geometry (#2350)."""

import json
import math
from pathlib import Path

import unreal as u

import boule_physics as physics
import boule_rules as rules
import pad_input
import player_parts as pp

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "boule-contract.json"
CONTRACT = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
CONF, COURT = CONTRACT["constants"], CONTRACT["court"]
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
TEXT = BP.get_object_reference_type(u.TextRenderComponent.static_class())
MATERIAL = BP.get_object_reference_type(u.MaterialInterface.static_class())
NANITE = u.MaterialUsage.MATUSAGE_NANITE
VARS = {
    "BallActors": pp.array(ACTOR), "Scoreboard": TEXT, "BoardFaceTag": pp.NAME, "BoardFaceMaterial": MATERIAL,
    "Circle": pp.VEC,
    "Positions": pp.array(pp.VEC), "Velocities": pp.array(pp.VEC), "Active": pp.array(pp.BOOL),
    "Radii": pp.array(pp.REAL), "InverseMasses": pp.array(pp.REAL), "Score": pp.array(pp.INT), "Left": pp.array(pp.INT),
    "Closest": pp.array(pp.REAL), "Turn": pp.INT, "Phase": pp.INT, "EndNumber": pp.INT, "JackTeam": pp.INT,
    "NearestTeam": pp.INT, "RoundPoints": pp.INT, "InvalidJack": pp.BOOL, "ShownPad": pp.BOOL,
    "Busy": pp.BOOL, "Flying": pp.BOOL, "Rolling": pp.BOOL, "FlightIndex": pp.INT,
    "FlightFrom": pp.VEC, "FlightTo": pp.VEC, "FlightVelocity": pp.VEC, "FlightPosition": pp.VEC,
    "FlightDuration": pp.REAL, "FlightArc": pp.REAL, "Elapsed": pp.REAL, "Accumulator": pp.REAL,
}
S = "KismetStringLibrary:"


def all_of(g, *bits):
    value = bits[0]
    for bit in bits[1:]:
        value = g.op("BooleanAND", A=value, B=bit)
    return value


def join(g, *parts):
    value = parts[0]
    for part in parts[1:]:
        value = g.pure(S + "Concat_StrStr", A=value, B=part)
    return value


def digits(g, value):
    return g.pure(S + "Conv_IntToString", InInt=value)


def pick(g, a, b, condition):
    return g.op("SelectString", A=a, B=b, bPickA=condition)


def read_z(g, vector):
    return g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=vector)


def flat(g, vector):
    return physics.point(g, *physics.axis(g, vector))


def is_phase(g, phase):
    return g.op("EqualEqual_IntInt", A=g.get("Phase"), B=phase)


def board_graph(bp, base):
    g, _ = pp.function(bp, "UpdateBoard")
    use = pad_input.words(g, base, "E", "X")  # #2818: the pad's X while the pad was used last
    g.set("ShownPad", pad_input.pad_active(g, base))
    score, left = g.get("Score"), g.get("Left")
    turn = digits(g, g.op("Add_IntInt", A=g.get("Turn"), B=1))
    headline = join(g, "BOULE · ", digits(g, g.get("EndNumber")), " · till ", digits(g, CONF["target"]))
    scores = join(g, "\nLag 1  ", digits(g, g.item(score, 0)), " : ", digits(g, g.item(score, 1)), "  Lag 2")
    supply = join(g, "\nKlot kvar  ", digits(g, g.item(left, 0)), " : ", digits(g, g.item(left, 1)))
    playing = join(g, "\nLag ", turn, " · ", join(g, use, pick(g, " kasta lillen", " kasta klot", is_phase(g, rules.JACK))))
    retry = join(g, "\nLillen fel · Lag ", turn, " kastar om")
    status = pick(g, retry, playing, g.get("InvalidJack"))
    tally = join(g, "\n", digits(g, g.get("RoundPoints")), " poäng · ", use, " samla")
    complete = join(g, "\nLag ", digits(g, g.op("Add_IntInt", A=g.get("JackTeam"), B=1)), " vinner · ", use, " nytt parti")
    status = pick(g, tally, status, is_phase(g, rules.DONE))
    status = pick(g, complete, status, is_phase(g, rules.OVER))
    status = pick(g, "\nKlot i rörelse", status, g.get("Busy"))
    text = g.pure("KismetTextLibrary:Conv_StringToText", InString=join(g, headline, scores, supply, status))
    g.run("TextRenderComponent:K2_SetText", g.get("Scoreboard"), Value=text)


def follow_device(bp, base):
    """#2818: redraw the board when the player switches between the pad and the keyboard (it names the use key)."""
    g, _ = pp.function(bp, "FollowDevice")
    g.branch(g.op("NotEqual_BoolBool", A=pad_input.pad_active(g, base), B=g.get("ShownPad")))
    g.run(base + "UpdateBoard")


def board_face_graph(bp):
    g, _ = pp.function(bp, "ApplyBoardFace")
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=g.get("BoardFaceTag"))
    face, _, _ = g.loop(pp.out(found, "OutActors"))
    mesh = g.pure("Actor:GetComponentByClass", target=face, ComponentClass="/Script/Engine.StaticMeshComponent")
    g.run("PrimitiveComponent:SetMaterial", target=mesh, ElementIndex=0, Material=g.get("BoardFaceMaterial"))
    g.run("KismetSystemLibrary:K2_ClearTimer", FunctionName="ApplyBoardFace")


def render_graph(bp):
    g, _ = pp.function(bp, "DrawBalls")
    actor, i, _ = g.loop(g.get("BallActors"))
    flying = all_of(g, g.get("Flying"), g.op("EqualEqual_IntInt", A=i, B=g.get("FlightIndex")))
    active = g.op("BooleanOR", A=flying, B=g.item(g.get("Active"), i))
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=g.op("Not_PreBool", A=active))
    g.branch(active)
    height = g.op("Add_DoubleDouble", A=CONTRACT["circle"][2], B=g.item(g.get("Radii"), i))
    on_ground = physics.add(g, g.item(g.get("Positions"), i), g.op("MakeVector", X=0, Y=0, Z=height))
    draw = g.op("SelectVector", A=g.get("FlightPosition"), B=on_ground, bPickA=flying)
    g.run("Actor:K2_SetActorLocation", actor, NewLocation=draw, bSweep=False, bTeleport=True)


def scatter_graph(bp):
    g, _ = pp.function(bp, "RandomOffset", outputs=[("Offset", pp.REAL)])
    a = g.op("RandomFloat")
    b = g.op("RandomFloat")
    safe = g.op("Subtract_DoubleDouble", A=1, B=g.op("Multiply_DoubleDouble", A=a, B=.999))
    radial = g.op("Sqrt", A=g.op("Multiply_DoubleDouble", A=-2, B=g.op("Loge", A=safe)))
    angle = g.op("DegCos", A=g.op("Multiply_DoubleDouble", A=b, B=360))
    g.ret(Offset=g.op("Multiply_DoubleDouble", A=radial, B=angle))


def throw_graph(bp, base):
    g, p = pp.function(bp, "ThrowAt", [("Aim", pp.VEC), ("From", pp.VEC)])
    g.branch(g.op("Not_PreBool", A=g.get("Busy")))
    side, left = g.get("Turn"), g.get("Left")
    used = g.op("Subtract_IntInt", A=CONF["balls"], B=g.item(left, side))
    ball = g.op("Add_IntInt", A=g.op("Add_IntInt", A=1, B=side), B=g.op("Multiply_IntInt", A=2, B=used))
    jack = is_phase(g, rules.JACK)
    g.set("FlightIndex", g.op("SelectInt", A=0, B=ball, bPickA=jack))
    physics.array_set(g, "Active", g.get("FlightIndex"), False)
    radius = g.item(g.get("Radii"), g.get("FlightIndex"))
    target = physics.allowed(g, p["Aim"], g.op("Add_DoubleDouble", A=CONF["edge"], B=radius), COURT)
    delta = physics.sub(g, target, g.get("Circle"))
    distance = g.op("VSize", A=delta)
    norm = physics.scale(g, delta, g.op("Divide_DoubleDouble", A=1, B=g.op("FMax", A=distance, B=.1)))
    direction = g.op("SelectVector", A="0,1,0", B=norm, bPickA=g.op("Less_DoubleDouble", A=distance, B=.1))
    land = g.op("FMax", A=CONF["minLand"], B=g.op("Subtract_DoubleDouble", A=distance, B=CONF["roll"]))
    roll = g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=distance, B=land))
    speed = g.op("Sqrt", A=g.op("Multiply_DoubleDouble", A=2 * CONF["friction"], B=roll))
    offset_x = g.pure(base + "RandomOffset", result="Offset")
    offset_y = g.pure(base + "RandomOffset", result="Offset")
    scatter = physics.scale(g, physics.point(g, offset_x, offset_y), g.op("Multiply_DoubleDouble", A=CONF["scatter"], B=distance))
    aim = physics.add(g, g.get("Circle"), physics.add(g, physics.scale(g, direction, land), scatter))
    end_z = g.op("Add_DoubleDouble", A=CONTRACT["circle"][2], B=radius)
    g.set("FlightTo", physics.add(g, aim, g.op("MakeVector", X=0, Y=0, Z=end_z)))
    g.set("FlightFrom", p["From"])
    g.set("FlightPosition", p["From"])
    g.set("FlightVelocity", physics.scale(g, direction, speed))
    g.set("FlightDuration", g.op("Add_DoubleDouble", A=CONF["flight"],
                                 B=g.op("Multiply_DoubleDouble", A=CONF["flightPerCm"], B=distance)))
    g.set("FlightArc", g.op("Multiply_DoubleDouble", A=CONF["arc"], B=distance))
    g.set("Elapsed", 0)
    g.set("Accumulator", 0)
    g.set("Busy", True)
    g.set("Flying", True)
    g.run(base + "UpdateBoard")
    g.run(base + "DrawBalls")


def flight_graph(bp, base):
    g, _ = pp.function(bp, "AdvanceFlight")
    elapsed, duration = g.get("Elapsed"), g.get("FlightDuration")
    air = g.branch(g.op("GreaterEqual_DoubleDouble", A=elapsed, B=duration))
    g.set("Flying", False)
    g.run(base + "Land", Index=g.get("FlightIndex"), Position=g.get("FlightTo"), Velocity=g.get("FlightVelocity"))
    s = g.fork(air, 500)
    t = s.op("Divide_DoubleDouble", A=elapsed, B=duration)
    arch = s.op("Multiply_DoubleDouble", A=t, B=s.op("Subtract_DoubleDouble", A=1, B=t))
    height = s.op("Multiply_DoubleDouble", A=s.op("Multiply_DoubleDouble", A=4, B=s.get("FlightArc")), B=arch)
    travel = s.op("VLerp", A=s.get("FlightFrom"), B=s.get("FlightTo"), Alpha=t)
    s.set("FlightPosition", physics.add(s, travel, s.op("MakeVector", X=0, Y=0, Z=height)))


def simulate_graph(bp, base):
    g, _ = pp.function(bp, "Simulate")
    g.branch(g.get("Busy"))
    g.set("Elapsed", g.op("Add_DoubleDouble", A=g.get("Elapsed"), B=CONF["step"]))
    no_flight = g.branch(g.get("Flying"))
    g.run(base + "AdvanceFlight")
    still_g = g.fork(g.exec, 500)
    solver = still_g.run(base + "PhysicsStep")
    pp.link(no_flight, pp.inp(solver, "execute"))
    still_g.branch(still_g.op("Not_PreBool", A=still_g.get("Flying")))
    still_g.set("Rolling", False)
    velocity, _, tested = still_g.loop(still_g.get("Velocities"))
    still_g.branch(physics.between(still_g, still_g.op("VSize", A=velocity), CONF["stopSpeed"], 1e30, False))
    still_g.set("Rolling", True)
    at_rest = g.fork(tested, 1000)
    settled = at_rest.op("Not_PreBool", A=at_rest.get("Rolling"))
    expiry = at_rest.op("GreaterEqual_DoubleDouble", A=at_rest.get("Elapsed"), B=CONF["maxSeconds"])
    at_rest.branch(at_rest.op("BooleanOR", A=settled, B=expiry))
    at_rest.run(base + "FinishThrow")
    at_rest.run(base + "UpdateBoard")


def advance_graph(bp, base):
    g, p = pp.function(bp, "Advance", [("Delta", pp.REAL)])
    g.branch(g.get("Busy"))
    total = g.op("Add_DoubleDouble", A=g.get("Accumulator"), B=p["Delta"])
    g.set("Accumulator", g.op("FMin", A=total, B=CONF["maxFrame"]))
    steps = g.op("FFloor", A=g.op("Divide_DoubleDouble", A=g.get("Accumulator"), B=CONF["step"]))
    i, drawn = g.count(1, steps)
    g.run(base + "Simulate")
    end = g.fork(drawn, 500)
    used = end.op("Multiply_DoubleDouble", A=end.op("Conv_IntToDouble", InInt=steps), B=CONF["step"])
    end.set("Accumulator", end.op("Subtract_DoubleDouble", A=end.get("Accumulator"), B=used))
    end.run(base + "DrawBalls")


def collect_graph(bp, base):
    g, p = pp.function(bp, "ResetCourt", [("NewGame", pp.BOOL)])
    g.run(base + "BeginEnd", ClearScore=p["NewGame"])
    g.run(base + "UpdateBoard")
    g.run(base + "DrawBalls")


def check_player_use(bp):
    """The local court input yields to the normal player menus, hand, rest and furniture preview."""
    g, _ = pp.function(bp, "CanPlay", outputs=[("Allowed", pp.BOOL)])

    def require(condition):
        g.fork(g.branch(condition), g.y + 350).ret(Allowed=False)

    def not_(value):
        return g.op("Not_PreBool", A=value)

    def component(actor, path):
        ref = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass=pp.class_path(path))
        return pp.cast_component(g, ref, path)

    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    require(not_(g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc)))
    require(not_(g.pure("Controller:IsMoveInputIgnored", target=pc)))
    hand_path = "/Game/Lunden/Player/BPC_LundenHand"
    hand = component(pawn, hand_path)
    require(g.op("Less_IntInt", A=g.get("Held", pp.class_path(hand_path), hand), B=0))
    since_use = g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"),
                     B=g.get("LastUse", pp.class_path(hand_path), hand))
    require(not_(physics.between(g, since_use, 0, .0001)))
    rest_path = "/Game/Lunden/Player/BPC_LundenRest"
    rest = component(pawn, rest_path)
    require(g.op("Less_IntInt", A=g.get("Spot", pp.class_path(rest_path), rest), B=0))
    ui_path = "/Game/Lunden/UI/BPC_LundenUI"
    ui = component(pc, ui_path)
    hud = g.get("Hud", pp.class_path(ui_path), ui)
    require(g.pure("KismetSystemLibrary:IsValid", Object=hud))
    require(not_(g.get("MeasureActive", pp.class_path("/Game/Lunden/UI/WBP_LundenHud"), hud)))
    layout = pp.class_path("/Game/Lunden/Furniture/BP_LundenFurnitureLayout")
    actor = g.pure("GameplayStatics:GetActorOfClass", ActorClass=layout)
    present = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=actor))
    typed = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, layout))
    g.ret(Allowed=not_(g.get("Editing", layout, typed)))
    g.fork(present, 450).ret(Allowed=True)


def input_graph(bp, base):
    g, _ = pp.function(bp, "UseCourt")
    g.branch(g.op("Not_PreBool", A=g.get("Busy")))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    forward = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    down = read_z(g, forward)
    g.branch(g.op("Less_DoubleDouble", A=down, B=-.05))
    above = g.op("Subtract_DoubleDouble", A=CONTRACT["circle"][2], B=read_z(g, eye))
    travel = g.op("Divide_DoubleDouble", A=above, B=down)
    g.branch(physics.between(g, travel, 0, CONF["reach"], False))
    aim = physics.add(g, eye, physics.scale(g, forward, travel))
    x, y = physics.axis(g, aim)
    g.branch(all_of(g, physics.between(g, x, COURT["x0"], COURT["x1"]), physics.between(g, y, COURT["y0"], COURT["y1"])))
    circle_gap = g.op("VSize", A=physics.sub(g, flat(g, eye), g.get("Circle")))
    g.branch(g.op("LessEqual_DoubleDouble", A=circle_gap, B=CONF["circleReach"]))
    g.branch(pp.out(g.run(base + "CanPlay"), "Allowed"))
    play = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Phase"), B=rules.DONE))
    g.run(base + "ResetCourt", NewGame=is_phase(g, rules.OVER))
    go = g.fork(play, 700)
    hand = physics.sub(go, physics.add(go, eye, physics.scale(go, forward, 30)), "0,0,45")
    go.run(base + "ThrowAt", Aim=aim, From=hand)


def control_class(folder):
    name = "BP_LundenBoule"
    base = pp.class_path(folder + "/" + name) + ":"
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor.static_class())
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not build the courtyard boule controller")
    pp.variables(bp, VARS)
    for prop in VARS:
        BP.set_blueprint_variable_instance_editable(bp, prop, True)
    physics.install(bp, base, CONTRACT)
    rules.install(bp, base, CONF)
    pad_input.add_pad_active(bp)
    board_graph(bp, base)
    follow_device(bp, base)
    board_face_graph(bp)
    render_graph(bp)
    scatter_graph(bp)
    throw_graph(bp, base)
    flight_graph(bp, base)
    simulate_graph(bp, base)
    advance_graph(bp, base)
    collect_graph(bp, base)
    check_player_use(bp)
    input_graph(bp, base)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(base + "ResetCourt", NewGame=True)
    # The exact imported face may stream in after the SiteWorld controller starts.
    g.run("KismetSystemLibrary:K2_SetTimer", FunctionName="ApplyBoardFace", Time=.25, bLooping=True)
    g.run(base + "ApplyBoardFace")
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    controller = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    no_controller = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=controller))
    g.run(base + "FollowDevice")
    pressing = pad_input.key(g, controller, "E")  # #2818: or the pad's X
    no_e = g.branch(pressing)
    g.run(base + "UseCourt")
    advance = g.run(base + "Advance", Delta=pp.out(tick, "DeltaSeconds"))
    pp.link(no_e, pp.inp(advance, "execute"))
    pp.link(no_controller, pp.inp(advance, "execute"))
    pp.compiled(bp)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the courtyard boule controller")
    return bp.generated_class()


def solid_material(folder, name, srgb, metallic=None):
    tools, edit = u.AssetToolsHelpers.get_asset_tools(), u.MaterialEditingLibrary
    material = tools.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    color = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -320, 0)
    channels = [v / 255 for v in srgb]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    color.set_editor_property("constant", u.LinearColor(*linear, 1))
    if metallic is None:
        material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        edit.connect_material_property(color, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        # The imported scoreboard mesh uses Nanite. Save the usage before the first runtime assignment.
        edit.set_base_material_usage(material, NANITE, True)
    else:
        edit.connect_material_property(color, "", u.MaterialProperty.MP_BASE_COLOR)
        for value, prop in ((metallic, u.MaterialProperty.MP_METALLIC), (.35, u.MaterialProperty.MP_ROUGHNESS)):
            scalar = edit.create_material_expression(material, u.MaterialExpressionConstant, -320, 150)
            scalar.set_editor_property("r", value)
            edit.connect_material_property(scalar, "", prop)
    edit.recompile_material(material)
    if not ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + name)
    return material


def check_board_material(folder):
    material = ASSETS.load_asset(folder + "/M_BouleScoreboard")
    if not material or not u.MaterialEditingLibrary.has_material_usage(material, NANITE):
        raise RuntimeError("The saved boule scoreboard material is missing Nanite usage")
    u.log("LUNDEN_BOULE_BOARD_MATERIAL_OK persisted Nanite usage")


def build(folder, spawner, scoreboard):
    circle = u.Vector(*CONTRACT["circle"])
    cls = control_class(folder)
    control = spawner.spawn_actor_from_class(cls, circle)
    control.set_actor_label("Boule court")
    control.tags = [u.Name("boule:court")]
    circle.z = 0
    count = 2 * CONF["balls"] + 1
    radii = [CONF["jackRadius"]] + [CONF["ballRadius"]] * (count - 1)
    masses = [CONF["jackMass"]] + [CONF["ballMass"]] * (count - 1)
    mesh = ASSETS.load_asset("/Engine/BasicShapes/Sphere.Sphere")
    materials = [solid_material(folder, name, color, metallic) for name, color, metallic in (
        ("M_BouleJack", (240, 173, 44), 0), ("M_BouleSteel", (196, 201, 207), .6), ("M_BouleBronze", (168, 112, 63), .6))]
    balls = []
    for index, radius in enumerate(radii):
        ball = spawner.spawn_actor_from_class(u.StaticMeshActor, circle)
        ball.set_actor_label("Lillen" if index == 0 else f"Boule {index}")
        ball.tags = [u.Name(f"boule:ball:{index}")]
        ball.static_mesh_component.set_static_mesh(mesh)
        ball.static_mesh_component.set_material(0, materials[0 if index == 0 else 1 + (index - 1) % 2])
        ball.static_mesh_component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        ball.static_mesh_component.set_collision_profile_name("NoCollision")
        ball.set_actor_scale3d(u.Vector(radius / 50, radius / 50, radius / 50))
        ball.set_actor_hidden_in_game(True)
        balls.append(ball)

    # Text hovers just over the real imported canvas at the lectern. Its normal follows the slanted board.
    x, y, z = CONTRACT["desk"]
    tilt = CONTRACT["deskTiltDeg"]
    tilt_rad = math.radians(tilt)
    board = spawner.spawn_actor_from_class(u.TextRenderActor,
        u.Vector(x - 3.2 * math.sin(tilt_rad), y, z + 3.2 * math.cos(tilt_rad)), u.Rotator(yaw=180, pitch=90 - tilt))
    board.set_actor_label("Boule score")
    board.tags = [u.Name("boule:score")]
    text = board.get_component_by_class(u.TextRenderComponent)
    text.set_editor_properties({"world_size": 4.5, "text_render_color": u.Color(250, 245, 220, 255),
                                "horizontal_alignment": u.HorizTextAligment.EHTA_CENTER,
                                "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_CENTER})
    surface = solid_material(folder, "M_BouleScoreboard", (21, 49, 35))
    control.set_editor_properties({"BallActors": balls, "Scoreboard": text, "BoardFaceTag": u.Name(scoreboard),
        "BoardFaceMaterial": surface, "Circle": circle, "Positions": [u.Vector()] * count,
        "Velocities": [u.Vector()] * count, "Active": [False] * count, "Radii": radii,
        "InverseMasses": [1 / mass for mass in masses], "Score": [0, 0], "Left": [CONF["balls"]] * 2, "Closest": [0, 0]})
