"""Bake the standalone campus football pieces from a stock campus export."""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import football_input as inputs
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
METHODS = roll.FUNCTIONS + inputs.FUNCTIONS + ("EnsurePitch", "SyncScore", "PlayFrame", "TickFootball", "LeavePitch",
                                                   pad_input.FUNCTION)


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
    g, _ = pp.function(bp, "EnsurePitch")
    have_ball = g.fork(g.branch(inputs.not_(g, inputs.valid(g, g.get("Ball")))), 480)
    action = next(str(node) for node in g.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = g.named(action)
    pp.feed(spawn, "Class", pp.class_path(BALL))
    home = spec["ball"]["homeCm"]
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Location=roll.vector(home), Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    g.set("Ball", pp.out(spawn, "ReturnValue"))
    g.branch(inputs.valid(g, g.get("Ball")))
    # The imported mesh has a collision body. Rolling samples the terrain with its own trace.
    g.run("Actor:SetActorEnableCollision", g.get("Ball"), bNewActorEnableCollision=False)
    g.run(ME + "MoveBall", GroundPoint=roll.vector(home))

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
    line = join(join("Fotboll · ", first), join("–", join(second, " · Lokalt")))
    # #2818: the pad's buttons while the pad was used last
    dribble = pad_input.words(g, ME, "E Släpp · Vänsterklick Sparka · Högerklick Passa", "X Släpp · RT Sparka · LT Passa")
    aim = pad_input.words(g, ME, "Sikta på bollen och tryck E", "Sikta på bollen och tryck X")
    tip = g.pure("KismetMathLibrary:SelectString", A=dribble, B=aim, bPickA=g.get("Dribbling"))
    waiting = g.op("Greater_DoubleDouble", A=g.get("ResetAt"), B=0)
    tip = g.pure("KismetMathLibrary:SelectString", A="Bollen återställs", B=tip, bPickA=waiting)
    changed = inputs.not_(g, g.pure(strings + "EqualEqual_StrStr", A=g.get("LastLabel"), B=join(line, tip)))
    g.branch(changed)
    g.set("LastLabel", join(line, tip))
    g.run(pp.class_path(ui.WIDGET) + ":ShowScore", board, Scoreline=line, Hint=tip)


def play_frame(bp, spec):
    g, p = pp.function(bp, "PlayFrame", [("Delta", pp.REAL)])
    resetting = g.op("Greater_DoubleDouble", A=g.get("ResetAt"), B=0)
    active = g.fork(g.branch(resetting), 450)
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("ResetAt")))
    g.set("ResetAt", 0)
    g.set("Accumulator", 0)
    g.run(ME + "MoveBall", GroundPoint=roll.vector(spec["ball"]["homeCm"]))

    active.run(ME + "PollInput")
    free = active.fork(active.branch(active.get("Dribbling")), 920)
    permit = active.node_of(ME + "CanPlay")
    denied = active.fork(active.branch(pp.out(permit, "Allowed")), 750)
    denied.set("Dribbling", False)
    ground_point = active.pure("Actor:K2_GetActorLocation", inputs.pawn(active))
    foot = roll.add(active, ground_point, roll.scaled(active, inputs.heading(active), spec["play"]["footAheadCm"]))
    active.run(ME + "AdvanceBall", Next=foot)

    moving = free.op("Greater_DoubleDouble", A=free.op("VSizeSquared", A=free.get("Velocity")), B=0)
    free.branch(moving)
    fixed = spec["play"]["stepSeconds"]
    precise = free.op("Add_DoubleDouble", A=free.get("Accumulator"), B=p["Delta"])
    free.set("Accumulator", free.op("FClamp", Value=precise, Min=0, Max=.10))
    count = free.op("FTrunc", A=free.op("Divide_DoubleDouble", A=free.get("Accumulator"), B=fixed))
    _, done = free.count(1, count)
    free.run(ME + "StepBall")
    post = free.fork(done, 1270)
    simulated = post.op("Multiply_DoubleDouble", A=post.op("Conv_IntToDouble", InInt=count), B=fixed)
    post.set("Accumulator", post.op("Subtract_DoubleDouble", A=post.get("Accumulator"), B=simulated))


def movement(bp, spec):
    g, _ = pp.function(bp, "LeavePitch")
    g.set("Dribbling", False)
    g.set("Accumulator", 0)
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
    g.branch(inputs.valid(g, g.get("Ball")))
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
    board = ui.make_panel()
    asset = pp.fresh_component(PLAY, METHODS)
    pp.variables(asset, {"Ball": pp.BP.get_object_reference_type(ball), "Board": pp.BP.get_object_reference_type(board),
                         "Velocity": pp.VEC, "Dribbling": pp.BOOL, "ResetAt": pp.REAL, "Accumulator": pp.REAL,
                         "First": pp.INT, "Second": pp.INT, "LastLabel": pp.STRING})
    pad_input.add_pad_active(asset)
    roll.build(asset, spec)
    inputs.build(asset, spec)
    ensure_pitch(asset, spec)
    scoreboard(asset)
    play_frame(asset, spec)
    movement(asset, spec)
    pp.compiled(asset)
    return asset


def main(argv):
    args = [arg for arg in argv if not arg.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    spec = json.loads(path.read_text(encoding="utf-8"))["interaction"]["football"]
    if spec["version"] != 1:
        raise RuntimeError("Invalid campus football export version")
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    digest.update(path.with_name(spec["ball"]["zone"] + ".glb").read_bytes())
    for name in ("build_football.py", "football_roll.py", "football_input.py", "football_ui.py", "pad_input.py"):
        digest.update(Path(__file__).with_name(name).read_text(encoding="utf-8").encode())
    signature = digest.hexdigest()
    paths = BALL, PLAY, ui.WIDGET
    present = all(ASSETS.does_asset_exist(asset) for asset in paths)
    same = present and ASSETS.get_metadata_tag(ASSETS.load_asset(PLAY), STAMP) == signature
    if "--check" in argv:
        if not same:
            raise RuntimeError("Football Blueprints are missing or stale")
        for path in paths:
            pp.compiled(ASSETS.load_asset(path))
    elif "--force" in argv or not same:
        asset = build(spec)
        ASSETS.set_metadata_tag(asset, STAMP, signature)
        save(asset)
    u.log(f"LUNDEN_FOOTBALL_OK {signature[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
