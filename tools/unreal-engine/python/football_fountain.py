"""#2351: the drinking fountain beside the campus pitch (src/footballlife.js footballDrinking), in BPC_LundenFootball.

E (pad X) with the view on the fountain within the hand's reach takes one sip: the stream shows for 1.2 s, then the
`water` statistic goes up by one and the gulp sounds; the next sip waits 5 s after that. A full hand is refused with the
web's line, and walking out of reach, a menu or sitting down stops the sip with nothing counted. The spot, the pick box,
the stream's curve and the times come from football-contract.json (`fountain`); the static fountain is part of the campus
level. The hint is shown on the football board.
"""

import unreal as u

import build_stats as stats
import football_input as inputs
import football_roll as roll
import pad_input
import player_parts as pp
from build_drawings import save
from build_pilot_doors import blueprint
from drinks_motion import GULP_WAVE
from river_material import display_gain

F = roll.CONTRACT["fountain"]
ME = roll.ME
FOLDER = "/Game/Lunden/Football"
WATER = FOLDER + "/BP_LundenFountainWater"
MATERIAL = FOLDER + "/M_LundenFountainWater"
CYLINDER = "/Engine/BasicShapes/Cylinder.Cylinder"
FUNCTIONS = ("CountStat", "EnsureFountain", "ShowStream", "FountainAimed", "StopSip", "TickFountain")
ASSETS = (WATER, MATERIAL)


def variables():
    return {"Stream": pp.array(pp.BP.get_object_reference_type(u.StaticMeshActor.static_class())), "FountainAt": pp.VEC,
            "SipEnds": pp.REAL, "SipReadyAt": pp.REAL, "Sips": pp.INT, "FountainHint": pp.STRING,
            "Gulp": pp.BP.get_object_reference_type(u.SoundWave.static_class())}


def water_material():
    """The web's MeshBasicMaterial: the stream's colour, unlit, translucent at its opacity (a lit 6 mm stream reads dark)."""
    mel, library = u.MaterialEditingLibrary, u.EditorAssetLibrary
    if library.does_asset_exist(MATERIAL):
        mat = library.load_asset(MATERIAL)
        mel.delete_all_material_expressions(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset("M_LundenFountainWater", FOLDER, u.Material,
                                                                 u.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    srgb = [((F["colour"] >> shift) & 255) / 255 for shift in (16, 8, 0)]
    gain = display_gain()  # the web's unlit colour at the game's locked exposure
    linear = [(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) * gain for c in srgb]
    tint = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -400, 0)
    tint.set_editor_property("constant", u.LinearColor(*linear, 1))
    mel.connect_material_property(tint, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    alpha = mel.create_material_expression(mat, u.MaterialExpressionConstant, -400, 200)
    alpha.set_editor_property("r", F["opacity"])
    mel.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY)
    if errors := list(mel.recompile_material(mat)):
        raise RuntimeError(f"{MATERIAL} failed material compilation: {errors}")
    save(mat)
    return mat


def water_asset():
    material = water_material()
    asset, _ = blueprint(WATER, u.StaticMeshActor)
    pp.compiled(asset)
    mesh = u.get_default_object(asset.generated_class()).static_mesh_component
    mesh.set_static_mesh(u.load_asset(CYLINDER))
    mesh.set_material(0, material)
    mesh.set_mobility(u.ComponentMobility.MOVABLE)
    mesh.set_editor_property("cast_shadow", False)
    mesh.set_collision_profile_name("NoCollision")
    save(asset)


def pieces(pitch):
    """Each stream segment as (offset from the fountain's foot, rotation, scale) in world terms."""
    side, forward = u.Vector(*pitch["side"]), u.Vector(*pitch["forward"])
    at = lambda p: side * (p[0] - F["at"][0]) + forward * (p[1] - F["at"][1]) + u.Vector(0, 0, p[2])  # noqa: E731
    out = []
    for a, b in zip(F["stream"], F["stream"][1:]):
        start, end = at(a), at(b)
        run = end - start
        length = run.length()
        out.append(((start + end) * .5, u.MathLibrary.make_rot_from_z(run),
                    (F["streamRadius"] / 50, F["streamRadius"] / 50, length / 100)))
    return out


def show_stream(bp):
    g, p = pp.function(bp, "ShowStream", [("Show", pp.BOOL)])
    piece, _, _ = g.loop(g.get("Stream"))
    g.run("Actor:SetActorHiddenInGame", piece, bNewHidden=inputs.not_(g, p["Show"]))


def ensure_fountain(bp, spec):
    """EnsureFountain(): once, the foot traced on the ground beside the fountain (its own collision is above the spot), and
    the hidden stream spawned on it."""
    pitch = spec["pitch"]
    g, _ = pp.function(bp, "EnsureFountain")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Stream")), B=0))
    spot = [pitch["centreCm"][k] + pitch["side"][k] * F["at"][0] + pitch["forward"][k] * F["at"][1] for k in range(3)]
    beside = [spot[k] - pitch["side"][k] * (F["base"] + 30) for k in range(3)]
    ray = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=roll.vector((beside[0], beside[1], spot[2] + 115)),
                    End=roll.vector((beside[0], beside[1], spot[2] - 150)), TraceChannel="TraceTypeQuery1",
                    bTraceComplex=True, DrawDebugType="None", bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(ray, "OutHit"))
    ground = g.op("SelectFloat", A=pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=pp.out(hit, "ImpactPoint")), "Z"),
                  B=spot[2], bPickA=pp.out(ray, "ReturnValue"))
    g.set("FountainAt", g.op("MakeVector", X=spot[0], Y=spot[1], Z=ground))
    action = next(str(node) for node in g.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    for offset, turn, scale in pieces(pitch):
        spawn = g.named(action)
        pp.feed(spawn, "Class", pp.class_path(WATER))
        place = roll.add(g, g.get("FountainAt"), roll.vector((offset.x, offset.y, offset.z)))
        pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Location=place,
                                              Rotation=g.op("MakeRotator", Roll=turn.roll, Pitch=turn.pitch, Yaw=turn.yaw),
                                              Scale=roll.vector(scale)))
        pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
        g.step(spawn)
        g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Stream"), NewItem=pp.out(spawn, "ReturnValue"))
    g.run(ME + "ShowStream", Show=False)


def aimed(bp, spec):
    """FountainAimed() -> Aimed, Near: the view ray enters the pick box within reach (main.js's raycast), and the eye is
    within reach of the tap (footballlife.js check)."""
    pitch = spec["pitch"]
    g, _ = pp.function(bp, "FountainAimed", [], [("Aimed", pp.BOOL), ("Near", pp.BOOL)])
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", camera)
    ahead = inputs.look(g)
    half = (F["base"] / 2, F["base"] / 2, F["height"] / 2)
    rel = roll.sub(g, eye, roll.add(g, g.get("FountainAt"), roll.vector((0, 0, half[2]))))
    enter, leave = None, None
    for axis, size in zip((pitch["side"], pitch["forward"], (0, 0, 1)), half):
        o = g.op("Dot_VectorVector", A=rel, B=roll.vector(axis))
        d = g.op("Dot_VectorVector", A=ahead, B=roll.vector(axis))
        safe = g.op("SelectFloat", A=d, B=1e-6, bPickA=g.op("Greater_DoubleDouble", A=g.op("Abs", A=d), B=1e-6))
        t1 = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=-size, B=o), B=safe)
        t2 = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=size, B=o), B=safe)
        lo, hi = g.op("FMin", A=t1, B=t2), g.op("FMax", A=t1, B=t2)
        enter = lo if enter is None else g.op("FMax", A=enter, B=lo)
        leave = hi if leave is None else g.op("FMin", A=leave, B=hi)
    hit = roll.both(g, g.op("LessEqual_DoubleDouble", A=enter, B=leave),
                    roll.both(g, g.op("GreaterEqual_DoubleDouble", A=leave, B=0),
                              g.op("LessEqual_DoubleDouble", A=g.op("FMax", A=enter, B=0), B=F["reach"])))
    tap = roll.add(g, g.get("FountainAt"), roll.vector((0, 0, F["height"])))
    near = g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance", V1=eye, V2=tap), B=F["reach"])
    g.ret(Aimed=hit, Near=near)


def stop_sip(bp):
    g, _ = pp.function(bp, "StopSip")
    g.set("SipEnds", 0)
    g.run(ME + "ShowStream", Show=False)


def tick(bp):
    """TickFountain(): the running sip (ends with the count, or stops), else the hint and E on the aimed fountain."""
    g, _ = pp.function(bp, "TickFountain")
    g.run(ME + "EnsureFountain")
    g.set("FountainHint", "")
    now = g.pure("GameplayStatics:GetTimeSeconds")
    sipping = g.op("Greater_DoubleDouble", A=g.get("SipEnds"), B=0)

    def require(graph, condition):
        """Else: stop a running sip and leave."""
        other = graph.fork(graph.branch(condition), graph.y + 500)
        other.run(ME + "StopSip")

    pc = inputs.controller(g)
    require(g, inputs.not_(g, g.get("bShowMouseCursor", inputs.ENGINE + "PlayerController", pc)))
    require(g, inputs.not_(g, g.pure("Controller:IsMoveInputIgnored", pc)))
    rest = inputs.typed_component(g, inputs.pawn(g), inputs.REST)
    require(g, g.op("Less_IntInt", A=g.get("Spot", inputs.REST, rest), B=0))
    ui = inputs.typed_component(g, pc, inputs.UI)
    hud = g.get("Hud", inputs.UI, ui)
    require(g, inputs.valid(g, hud))
    require(g, inputs.not_(g, g.get("MeasureActive", inputs.HUD, hud)))
    hand = inputs.typed_component(g, inputs.pawn(g), inputs.HAND)
    free = g.op("Less_IntInt", A=g.get("Held", inputs.HAND, hand), B=0)
    look = g.node_of(ME + "FountainAimed")
    near = pp.out(look, "Near")

    idle = g.fork(g.branch(sipping), 900)
    # a sip running: stop it when the hand fills or the player leaves; count it when the time is up
    require(g, roll.both(g, free, near))
    still = g.fork(g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("SipEnds"))), 300)
    g.set("SipReadyAt", g.op("Add_DoubleDouble", A=now, B=F["every"]))
    g.set("Sips", g.op("Add_IntInt", A=g.get("Sips"), B=1))
    g.run(ME + "StopSip")
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("Gulp"))
    g.run(ME + "CountStat", Key="water", Amount=1)
    still.set("FountainHint", "Dricker ur fontänen …")

    idle.branch(pp.out(look, "Aimed"))
    waiting = idle.op("Less_DoubleDouble", A=now, B=idle.get("SipReadyAt"))
    words = pad_input.words(idle, ME, "E · Drick direkt ur fontänen", "X · Drick direkt ur fontänen")
    for condition, text in ((waiting, "Vänta lite mellan klunkarna"), (inputs.not_(idle, near), "För långt bort"),
                            (inputs.not_(idle, free), "Lägg ifrån dig det du håller först")):
        words = idle.op("SelectString", A=text, B=words, bPickA=condition)
    idle.set("FountainHint", words)
    ready = roll.both(idle, roll.both(idle, free, near), inputs.not_(idle, waiting))
    idle.branch(roll.both(idle, ready, inputs.key(idle, "E")))
    # the web's animate releases a dribbled ball
    held = idle.fork(idle.branch(idle.op("Less_IntInt", A=idle.get("Dribble"), B=0)), idle.y + 300)
    idle.set("SipEnds", idle.op("Add_DoubleDouble", A=now, B=F["drinkSeconds"]))
    idle.set("FountainHint", "Dricker ur fontänen …")
    idle.run(ME + "ShowStream", Show=True)
    held.run(ME + "Tell", Command=held.pure("KismetStringLibrary:Concat_StrStr", A="shared\tft\tdrop\t",
                                            B=held.pure("KismetStringLibrary:Conv_IntToString", InInt=held.get("Dribble"))))
    held.set("Dribble", -1)
    held.set("Dribbling", False)
    held.set("SipEnds", held.op("Add_DoubleDouble", A=now, B=F["drinkSeconds"]))
    held.set("FountainHint", "Dricker ur fontänen …")
    held.run(ME + "ShowStream", Show=True)


def build(bp, spec):
    stats.count_function(bp)
    show_stream(bp)
    ensure_fountain(bp, spec)
    aimed(bp, spec)
    stop_sip(bp)
    tick(bp)


def defaults(default):
    default.set_editor_property("Gulp", u.load_asset(GULP_WAVE))
