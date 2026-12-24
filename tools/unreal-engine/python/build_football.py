"""Bake the standalone campus football pieces from a stock campus export."""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import football_fountain as fountain  # #2351
import football_input as inputs
import football_shared as shared  # #2684
import football_roll as roll
import football_ui as ui
import pad_input
import player_parts as pp
from build_drawings import save
from build_pilot_doors import blueprint

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ASSETS = u.EditorAssetLibrary
BALL, PLAY, ME = roll.BALL, roll.PLAY, roll.ME
UMG = "/Script/UMG."
STAMP = "Lunden.FootballSpec"
METHODS = roll.FUNCTIONS + roll.LEGACY + inputs.FUNCTIONS + shared.FUNCTIONS + ("EnsurePitch", "SyncScore", "PlayFrame", "TickFootball",
                                                                "LeavePitch", "StepBall", pad_input.FUNCTION) + fountain.FUNCTIONS


def ball_asset(spec):
    zone = spec["ball"]["zone"]
    level = u.EditorLoadingAndSavingUtils.load_map(f"/Game/Lunden/Generated/{zone}/Level_{zone}")
    if not level:
        raise RuntimeError(f"Import the stock {zone} GLB before baking football")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    model, = [actor.static_mesh_component.static_mesh for actor in actors
              if actor.get_name() == spec["ball"]["node"] and isinstance(actor, u.StaticMeshActor)]
    radius = spec["ball"]["radiusCm"]
    bounds = model.get_bounding_box()
    mesh_size = bounds.max - bounds.min
    if any(not radius * 1.8 < n <= radius * 2.01 for n in (mesh_size.x, mesh_size.y, mesh_size.z)):
        raise RuntimeError(f"Imported football differs from the {radius} cm web radius: {mesh_size}")
    slots = model.static_materials
    vertex_master = "/Game/Lunden/Materials/M_LundenGltfVertexColor.M_LundenGltfVertexColor"
    if len(slots) != 1 or slots[0].material_interface.get_base_material().get_path_name() != vertex_master:
        raise RuntimeError("The imported football does not use the project’s lit vertex-colour material")
    asset, _ = blueprint(BALL, u.StaticMeshActor)
    pp.compiled(asset)
    default = u.get_default_object(asset.generated_class())
    default.set_editor_property("tags", [u.Name("football:campus-ball")])
    mesh = default.static_mesh_component
    mesh.set_static_mesh(model)
    mesh.set_mobility(u.ComponentMobility.MOVABLE)
    save(asset)
    return asset.generated_class()


def ensure_pitch(bp, spec):
    """#2683: the web's two balls (src/football.js); the second carries its own tag so `football:campus-ball` stays one."""
    g, _ = pp.function(bp, "EnsurePitch")
    have_ball = g.fork(g.branch(inputs.not_(g, g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Balls")), B=2))), 480)
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Balls"))
    action = next(str(node) for node in g.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    for i in range(2):
        spawn = g.named(action)
        pp.feed(spawn, "Class", pp.class_path(BALL))
        pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Location=roll.vector(spec["ball"]["homeCm"]), Scale="1,1,1"))
        pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
        g.step(spawn)
        ball = pp.out(spawn, "ReturnValue")
        # The imported mesh has a collision body. The balls sample the terrain with their own trace.
        g.run("Actor:SetActorEnableCollision", ball, bNewActorEnableCollision=False)
        if i:
            g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("Tags", "/Script/Engine.Actor", ball))
            g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Tags", "/Script/Engine.Actor", ball), NewItem="football:campus-ball-2")
        g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Balls"), NewItem=ball)
    g.run(ME + "Draw")

    have_ball.branch(inputs.not_(have_ball, inputs.valid(have_ball, have_ball.get("Board"))))
    overlay = have_ball.named("UserInterface|CreateWidget")
    pp.feed(overlay, "Class", pp.class_path(ui.WIDGET))
    pp.feed(overlay, "OwningPlayer", inputs.controller(have_ball))
    have_ball.step(overlay)
    have_ball.set("Board", pp.out(overlay, "ReturnValue"))
    have_ball.branch(inputs.valid(have_ball, have_ball.get("Board")))
    have_ball.run(UMG + "UserWidget:AddToViewport", have_ball.get("Board"), ZOrder=1)


def scoreboard(bp):
    g, _ = pp.function(bp, "SyncScore")
    board = g.get("Board")
    g.branch(inputs.valid(g, board))
    g.run(UMG + "Widget:SetVisibility", board, InVisibility="HitTestInvisible")
    strings = "KismetStringLibrary:"

    def join(a, b):
        return g.pure(strings + "Concat_StrStr", A=a, B=b)

    first, second = (g.pure(strings + "Conv_IntToString", InInt=g.get(team)) for team in ("First", "Second"))
    where = g.pure("KismetMathLibrary:SelectString", A=" · Delat spel", B=" · Lokalt", bPickA=g.get("Shared"))  # (#2684, src/football.js)
    line = join(join("Fotboll · ", first), join("–", join(second, where)))
    # #2818: the pad's buttons while the pad was used last
    dribble = pad_input.words(g, ME, "E Släpp · Vänsterklick Sparka · Högerklick Passa", "X Släpp · RT Sparka · LT Passa")
    aim = pad_input.words(g, ME, "Sikta på bollen och tryck E", "Sikta på bollen och tryck X")
    tip = g.pure("KismetMathLibrary:SelectString", A=dribble, B=aim, bPickA=g.get("Dribbling"))
    waiting = g.op("Greater_DoubleDouble", A=g.get("ResetAt"), B=0)  # (the played ball: roll.mirror)
    tip = g.pure("KismetMathLibrary:SelectString", A="Bollen återställs", B=tip, bPickA=waiting)
    at_fountain = inputs.not_(g, g.pure(strings + "EqualEqual_StrStr", A=g.get("FountainHint"), B=""))  # (#2351)
    tip = g.pure("KismetMathLibrary:SelectString", A=g.get("FountainHint"), B=tip, bPickA=at_fountain)
    changed = inputs.not_(g, g.pure(strings + "EqualEqual_StrStr", A=g.get("LastLabel"), B=join(line, tip)))
    g.branch(changed)
    g.set("LastLabel", join(line, tip))
    g.run(pp.class_path(ui.WIDGET) + ":ShowScore", board, Scoreline=line, Hint=tip)


def play_frame(bp, spec):
    """Input, the dribbled ball at the feet, the header player, the fixed 10 ms ticks for both balls, then the drawing."""
    g, p = pp.function(bp, "PlayFrame", [("Delta", pp.REAL)])
    g.branch(inputs.not_(g, g.get("Manual")))  # (the PIE test drives the ticks itself)
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.set("Clock", g.op("FMax", A=g.get("Clock"), B=now))  # (game time; a paused frame catches up)
    g.run(ME + "SyncShared")  # #2684: the room's match first
    g.run(ME + "PollInput")
    dribbling = g.fork(g.branch(g.op("Less_IntInt", A=g.get("Dribble"), B=0)), 600)
    after = dribbling.named("Utilities|FlowControl|Sequence")
    permit = dribbling.node_of(ME + "CanPlay")
    denied = dribbling.fork(dribbling.branch(pp.out(permit, "Allowed")), 750)
    denied.set("Dribble", -1)
    feet = dribbling.pure("Actor:K2_GetActorLocation", inputs.pawn(dribbling))
    foot = roll.add(dribbling, feet, roll.scaled(dribbling, inputs.heading(dribbling), spec["play"]["footAheadCm"]))
    dribbling.run(ME + "DribbleTo", Foot=dribbling.pure(ME + "ToLocal", result="Local", World=foot))
    dribbling.step(after, exec_out="then_0")
    pp.link(g.exec, pp.inp(after, "execute"))
    pp.link(denied.exec, pp.inp(after, "execute"))
    g = g.fork(pp.out(after, "then_0"), 1100)
    # the local player heads a ball (src/footballphysics.js footballActor: on the ground and on the pitch)
    who = pp.owner_character(g)
    movement = g.get("CharacterMovement", "/Script/Engine.Character", who)
    place = g.pure(ME + "ToLocal", result="Local", World=g.pure("Actor:K2_GetActorLocation", inputs.pawn(g)))
    pu, pv = roll.uv(g, place)
    pitch = spec["pitch"]
    on_pitch = roll.both(g, g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=pu), B=pitch["halfWidthCm"] + pitch["runoffCm"]),
                         g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=pv), B=pitch["halfLengthCm"] + pitch["runoffCm"]))
    g.set("HeaderOn", roll.both(g, on_pitch, g.pure("NavMovementComponent:IsMovingOnGround", movement)))
    g.set("HeaderFeet", place)
    centre = g.pure(ME + "ToWorld", result="World", Local="0,0,0")
    g.set("HeaderDir", g.pure(ME + "ToLocal", result="Local", World=roll.add(g, inputs.heading(g), centre)))
    fixed = spec["play"]["stepSeconds"]
    precise = g.op("Add_DoubleDouble", A=g.get("Accumulator"), B=p["Delta"])
    g.set("Accumulator", g.op("FClamp", Value=precise, Min=0, Max=.10))
    count = g.op("FTrunc", A=g.op("Divide_DoubleDouble", A=g.get("Accumulator"), B=fixed))
    ticks = roll.local(g, "Ticks", pp.INT, count)
    g.run(ME + "RunTicks", Count=ticks)
    simulated = g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=ticks), B=fixed)
    g.set("Accumulator", g.op("Subtract_DoubleDouble", A=g.get("Accumulator"), B=simulated))
    g.run(ME + "Draw")
    g.run(ME + "Mirror")


def movement(bp, spec):
    g, _ = pp.function(bp, "LeavePitch")
    g.set("Dribbling", False)
    g.set("Accumulator", 0)
    g.run(ME + "StopSip")  # (#2351)
    g.set("FountainHint", "")
    board = g.get("Board")
    g.branch(inputs.valid(g, board))
    g.run(UMG + "Widget:SetVisibility", board, InVisibility="Collapsed")

    g, p = pp.function(bp, "TickFootball", [("Delta", pp.REAL)])
    who = pp.owner_character(g)
    g.branch(g.pure("Pawn:IsLocallyControlled", who))
    pitch = spec["pitch"]
    at = g.pure("Actor:K2_GetActorLocation", who)
    distance = g.op("Vector_Distance2D", V1=at, V2=roll.vector(pitch["centreCm"]))
    near = g.op("LessEqual_DoubleDouble", A=distance, B=pitch["drawDistanceCm"])
    g.fork(g.branch(near), 480).run(ME + "LeavePitch")
    g.run(ME + "EnsurePitch")
    g.run(ME + "TickFountain")  # #2351: before the balls' E
    g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Balls")), B=2))
    g.run(ME + "PlayFrame", Delta=p["Delta"])
    g.run(ME + "SyncScore")

    g = pp.events(bp)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    g.run(ME + "TickFootball", Delta=pp.out(tick, "DeltaSeconds"))
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 600)
    g.branch(inputs.valid(g, g.get("Board")))
    g.run(UMG + "Widget:RemoveFromParent", g.get("Board"))


def build(spec):
    ball = ball_asset(spec)
    fountain.water_asset()
    board = ui.make_panel()
    asset = pp.fresh_component(PLAY, METHODS)
    pp.variables(asset, {"Balls": pp.array(pp.BP.get_object_reference_type(ball)), "Board": pp.BP.get_object_reference_type(board),
                         "Velocity": pp.VEC, "Dribbling": pp.BOOL, "ResetAt": pp.REAL, "Accumulator": pp.REAL,
                         "First": pp.INT, "Second": pp.INT, "LastLabel": pp.STRING, **roll.VARIABLES, **shared.variables(),
                         **fountain.variables()})
    for name in [*roll.VARIABLES, "First", "Second", "SharedKey"]:  # (the PIE tests set the state)
        pp.BP.set_blueprint_variable_instance_editable(asset, name, True)
    if "Ball" in {str(n) for n in pp.BP.list_member_variable_names(asset)}:
        pp.BP.remove_member_variable(asset, "Ball") if hasattr(pp.BP, "remove_member_variable") else None
    pad_input.add_pad_active(asset)
    roll.build(asset, spec)
    shared.install(asset)
    inputs.build(asset, spec)
    fountain.build(asset, spec)
    ensure_pitch(asset, spec)
    scoreboard(asset)
    play_frame(asset, spec)
    movement(asset, spec)
    pp.compiled(asset)
    default = u.get_default_object(asset.generated_class())
    for name, value in roll.defaults().items():
        if name == "Spots" or name == "Velocities":
            value = [u.Vector(*v) for v in value]
        default.set_editor_property(name, value)
    fountain.defaults(default)
    return asset


def main(argv):
    args = [arg for arg in argv if not arg.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    spec = json.loads(path.read_text(encoding="utf-8"))["interaction"]["football"]
    if spec["version"] != 1:
        raise RuntimeError("Invalid campus football export version")
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    digest.update(path.with_name(spec["ball"]["zone"] + ".glb").read_bytes())
    for name in ("build_football.py", "football_roll.py", "football_input.py", "football_ui.py", "pad_input.py", "football_shared.py",
                 "football_fountain.py", "river_material.py"):
        digest.update(Path(__file__).with_name(name).read_text(encoding="utf-8").encode())
    digest.update(roll.CONTRACT_FILE.read_text(encoding="utf-8").replace("\r\n", "\n").encode())  # #2683
    signature = digest.hexdigest()
    paths = BALL, PLAY, ui.WIDGET, *fountain.ASSETS
    present = all(ASSETS.does_asset_exist(asset) for asset in paths)
    same = present and ASSETS.get_metadata_tag(ASSETS.load_asset(PLAY), STAMP) == signature
    if "--check" in argv:
        if not same:
            raise RuntimeError("Football Blueprints are missing or stale")
        for path in paths:
            if path != fountain.MATERIAL:
                pp.compiled(ASSETS.load_asset(path))
    elif "--force" in argv or not same:
        asset = build(spec)
        ASSETS.set_metadata_tag(asset, STAMP, signature)
        save(asset)
    u.log(f"LUNDEN_FOOTBALL_OK {signature[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
