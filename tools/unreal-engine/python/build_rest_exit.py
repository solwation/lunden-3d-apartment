"""Update only the stock Rest component's standing location choice (#2363) and its rustle (#2830, rest_rustle.py)."""

from hashlib import sha256
import json
from math import cos
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import rest_rustle  # noqa: E402  #2830

REST = "/Game/Lunden/Player/BPC_LundenRest"
CLASS = pp.class_path(REST)
PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"
STAMP = "Lunden.RestExit"
FUNCTIONS = ("TestStandingLocation", "ChooseStandingLocation")
VARIABLES = {"ExitCandidates": pp.array(pp.VEC), "ExitCandidateSpots": pp.array(pp.INT), "ExitKeepEntry": pp.array(pp.BOOL),
             "ExitFound": pp.BOOL, "ExitScore": pp.REAL, "ExitPosition": pp.VEC, **rest_rustle.variables(pp)}
FLOOR_CLEARANCE = (1.9 + 2.4) / 2  # Same CharacterMovement floor band as build_player.py.
FLOOR_PROBE = 12  # cm either side of the expected capsule centre on its current floor.
TANGENT = cos(0.9)  # The outer turn of the web's preferred front ring.


def owner(g):
    return g.pure("ActorComponent:GetOwner")


def controller(g):
    return g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)


def add_z(g, vector, height):
    return g.op("Add_VectorVector", A=vector, B=g.op("MakeVector", X=0, Y=0, Z=height))


def flat(g, vector):
    split = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return g.op("MakeVector", X=pp.out(split, "X"), Y=pp.out(split, "Y"), Z=0)


def spot_eye(g):
    return g.item(g.get("SpotEye"), g.get("Spot"))


def collision_args(g):
    ignore = g.named("Utilities|Array|MakeArray")
    pp.link(owner(g), pp.inp(ignore, "[0]"))
    return {"ProfileName": "Pawn", "bTraceComplex": False, "ActorsToIgnore": pp.out(ignore, "Array"),
            "DrawDebugType": "None", "bIgnoreSelf": True}


def standing_probe(bp, radius, half_height):
    g, p = pp.function(bp, "TestStandingLocation", [("Centre", pp.VEC), ("CheckPath", pp.BOOL)],
                       [("Free", pp.BOOL), ("Position", pp.VEC)])
    centre = p["Centre"]
    pawn = pp.owner_character(g)
    movement = g.get("CharacterMovement", "/Script/Engine.Character", target=pawn)
    trace = g.run("KismetSystemLibrary:CapsuleTraceSingleByProfile", Start=add_z(g, centre, FLOOR_PROBE),
                  End=add_z(g, centre, -FLOOR_PROBE), Radius=radius, HalfHeight=half_height, **collision_args(g))
    contact = pp.out(trace, "OutHit")
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=contact)
    rejected = [g.branch(pp.out(trace, "ReturnValue")), g.branch(g.op("Not_PreBool", A=pp.out(hit, "bInitialOverlap"))),
                g.branch(g.pure("CharacterMovementComponent:IsWalkable", target=movement, Hit=contact))]
    path = g.branch(p["CheckPath"])
    eye = spot_eye(g)
    eye_parts = g.node_of("KismetMathLibrary:BreakVector", InVec=eye)
    centre_parts = g.node_of("KismetMathLibrary:BreakVector", InVec=centre)
    end = g.op("MakeVector", X=pp.out(centre_parts, "X"), Y=pp.out(centre_parts, "Y"), Z=pp.out(eye_parts, "Z"))
    obstruction = g.run("KismetSystemLibrary:LineTraceSingleByProfile", Start=eye, End=end, **collision_args(g))
    rejected.append(g.branch(g.op("Not_PreBool", A=pp.out(obstruction, "ReturnValue"))))
    accepted = g.fork(path, 650)
    gate = accepted.named("Utilities|FlowControl|Sequence")
    accepted.step(gate, exec_out="then_0")
    pp.link(g.exec, pp.inp(gate, "execute"))
    accepted.ret(Free=True, Position=add_z(accepted, pp.out(hit, "Location"), FLOOR_CLEARANCE))
    for i, blocked in enumerate(rejected):
        g.fork(blocked, 950 + 250 * i).ret(Free=False, Position=centre)


def preferred_exit(bp, half_height):
    g, p = pp.function(bp, "ChooseStandingLocation", [("Heading", pp.REAL)], [("Free", pp.BOOL), ("Position", pp.VEC)])
    spot = g.get("Spot")
    eye = spot_eye(g)
    old = g.get("StandLocation")
    yaw = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=p["Heading"])
    ahead = g.op("GetForwardVector", InRot=yaw)
    old_direction = flat(g, g.op("Subtract_VectorVector", A=old, B=eye))
    old_ahead = g.op("GreaterEqual_DoubleDouble", A=g.op("Dot_VectorVector", A=old_direction, B=ahead), B=0)
    preserve = g.op("BooleanOR", A=g.item(g.get("ExitKeepEntry"), spot), B=old_ahead)
    supported = g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("ExitCandidateSpots"), ItemToFind=spot)
    keep = g.run(CLASS + ":TestStandingLocation", Centre=old, CheckPath=supported)
    search = g.branch(g.op("BooleanAND", A=pp.out(keep, "Free"), B=preserve))
    # Keep the original standing position exactly when it remains clear, including the valid bed entry.
    g.ret(Free=True, Position=old)
    g = g.fork(search, 550)
    g.set("ExitFound", pp.out(keep, "Free"))
    g.set("ExitPosition", old)
    g.set("ExitScore", g.op("SelectFloat", A=500, B=5000, bPickA=pp.out(keep, "Free")))
    floor, i, done = g.loop(g.get("ExitCandidates"))
    g.branch(g.op("EqualEqual_IntInt", A=g.item(g.get("ExitCandidateSpots"), i), B=spot))
    offset = flat(g, g.op("Subtract_VectorVector", A=floor, B=eye))
    distance = g.op("VSize", A=offset)
    unit = g.op("Normal", A=offset, Tolerance=0.0001)
    heading = g.op("Dot_VectorVector", A=unit, B=ahead)
    front = g.op("GreaterEqual_DoubleDouble", A=heading, B=TANGENT)
    # Prefer the visible front sector, then the saved point, then the other sides as a fallback.
    turn_cost = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=1, B=heading), B=200)
    range_cost = g.op("Multiply_DoubleDouble", A=distance, B=0.1)
    tier = g.op("SelectFloat", A=0, B=1000, bPickA=front)
    score = g.op("Add_DoubleDouble", A=tier, B=g.op("Add_DoubleDouble", A=turn_cost, B=range_cost))
    g.branch(g.op("Less_DoubleDouble", A=score, B=g.get("ExitScore")))
    walk = g.run(CLASS + ":TestStandingLocation", Centre=add_z(g, floor, half_height), CheckPath=True)
    g.branch(pp.out(walk, "Free"))
    g.set("ExitPosition", pp.out(walk, "Position"))
    g.set("ExitFound", True)
    g.set("ExitScore", score)
    g = g.fork(done, 1150)
    g.ret(Free=g.get("ExitFound"), Position=g.get("ExitPosition"))


def stand_up(bp):
    graph = pp.GRAPH.get_graph_editor_by_name(bp, "StandUp")
    graph.remove_nodes([node for node in graph.list_all_nodes() if node.get_class().get_name() != "K2Node_FunctionEntry"])
    g = pp.Graph(graph, graph.find_graph_entry_pin(), bp)
    spot = g.get("Spot")
    g.branch(g.op("GreaterEqual_IntInt", A=spot, B=0))
    pc = controller(g)
    now = g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Controller:GetControlRotation", target=pc))
    chosen = g.run(CLASS + ":ChooseStandingLocation", Heading=pp.out(now, "Yaw"))
    pawn = g.cast(owner(g), ["CastToCharacter"], u.Character.static_class(), u.load_class(None, pp.class_path(PLAYER)))
    waking = g.op("GreaterEqual_DoubleDouble", A=g.get("BlackoutT", pp.class_path(PLAYER), pawn), B=0)
    # Die() has already started its blackout and will relocate the pawn. Normal exits retry when the path is blocked.
    g.branch(g.op("BooleanOR", A=pp.out(chosen, "Free"), B=waking))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    for prop, saved in (("ViewPitchMin", "SavedPitchMin"), ("ViewPitchMax", "SavedPitchMax"),
                        ("ViewYawMin", "SavedYawMin"), ("ViewYawMax", "SavedYawMax")):
        g.set(prop, g.get(saved), pp.CAMERA, camera)
    lie = g.item(g.get("SpotLie"), spot)
    pitch = g.op("SelectFloat", A=0, B=pp.out(now, "Pitch"), bPickA=lie)
    g.run("Controller:SetControlRotation", target=pc,
          NewRotation=g.op("MakeRotator", Roll=0, Yaw=pp.out(now, "Yaw"), Pitch=pitch))
    location = g.op("SelectVector", A=pp.out(chosen, "Position"), B=g.get("StandLocation"), bPickA=pp.out(chosen, "Free"))
    g.run("Actor:K2_SetActorLocation", target=pawn, NewLocation=location, bSweep=False, bTeleport=True)
    g.run("Actor:SetActorEnableCollision", target=pawn, bNewActorEnableCollision=True)
    movement = g.get("CharacterMovement", "/Script/Engine.Character", target=pawn)
    g.run("CharacterMovementComponent:SetMovementMode", target=movement, NewMovementMode="MOVE_Walking", NewCustomMode=0)
    g.set("Spot", -1)
    # #2830: sfx.rustle(camera.position) at the end of standUp: at the standing eye
    eyes = g.node_of("Actor:GetActorEyesViewPoint", target=pawn)
    g.run(CLASS + ":Rustle", At=pp.out(eyes, "OutLocation"))


def defaults(bp, rows, spots):
    cdo = u.get_default_object(bp.generated_class())
    # A spot is its place. Its item is only the nearest exported mesh, and that id changes when the export splits or
    # renames a neighbour (#3109: the courtyard swings' was a parked bicycle), so the ids are refreshed from the export.
    items = [row["item"] for row in spots]
    eyes = list(cdo.get_editor_property("SpotEye"))
    if len(eyes) != len(spots) or any((eye - u.Vector(*row["eye"]["unreal"])).length() > 0.05 for eye, row in zip(eyes, spots)):
        raise RuntimeError("The baked BPC_LundenRest does not match the current rest spot export")
    keep = [True] * len(spots)
    indices, positions, seen = [], [], set()
    for row in rows:
        i = row["spot"]
        if i in seen or not 0 <= i < len(eyes) or (eyes[i] - u.Vector(*row["eye"])).length() > 0.05 or items[i] != row["item"]:
            raise RuntimeError(f"Rest exit does not match spot {i}: {row['item']}")
        seen.add(i)
        keep[i] = row["preserveEntry"]
        indices.extend([i] * len(row["candidates"]))
        positions.extend(u.Vector(*candidate) for candidate in row["candidates"])
    return cdo, {"SpotItem": items, "ExitKeepEntry": keep, "ExitCandidateSpots": indices, "ExitCandidates": positions}


def main(check):
    repo = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve().parents[1]
    spawn = json.loads((repo / "unreal/Lunden/Import/measurements.json").read_text(encoding="utf-8"))["spawn"]
    exits = spawn["restExit"]["rows"]
    spots = spawn["rest"]["spots"]
    radius, half_height = (100 * spawn["player"]["radius"], 50 * spawn["player"]["headroom"])
    sound = rest_rustle.build_sound(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())), repo, check)  # #2830
    stamp = sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + Path(rest_rustle.__file__).read_bytes().replace(b"\r\n", b"\n")
                   + json.dumps([exits, spots, radius, half_height], sort_keys=True).encode()).hexdigest()
    bp = pp.ASSETS.load_asset(REST)
    if not bp:
        raise RuntimeError("Build the normal player before updating the rest component")
    graph = pp.GRAPH.get_graph_editor_by_name(bp, "StandUp")
    current = pp.ASSETS.get_metadata_tag(bp, STAMP) == stamp
    helpers = {str(name) for name in pp.BP.list_graph_names(bp)}
    wired = all(name in helpers for name in FUNCTIONS) and any(
        str(pp.BP.get_node_title(node)).replace(" ", "").startswith("ChooseStandingLocation")
        for node in graph.list_all_nodes()) and rest_rustle.wired(pp, bp)
    if current and wired:
        cdo, wanted = defaults(bp, exits, spots)
        wanted["RustleSound"] = sound
        if any((list(cdo.get_editor_property(name)) if isinstance(value, list) else cdo.get_editor_property(name)) != value
               for name, value in wanted.items()):
            raise RuntimeError("Saved rest exit defaults do not match the export")
    elif check:
        # #3351: build_player.py rebuilds StandUp without this script's call, but the stamp stays: committed that way, every
        # later sync stopped here. Say which of the two it is.
        why = "its stamp is of other inputs" if not current else "StandUp no longer calls ChooseStandingLocation (build_player.py ran after this script)"
        raise RuntimeError(f"Stock BPC_LundenRest is missing its current standing-location graph: {why}; run build_rest_exit.py and commit the asset")
    else:
        # Disconnect only our old call before recreating the two generated helpers. Stock callers keep StandUp's entry.
        graph.remove_nodes([node for node in graph.list_all_nodes() if node.get_class().get_name() != "K2Node_FunctionEntry"])
        rest_rustle.unsplice(pp, bp)
        for name in FUNCTIONS + rest_rustle.FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.variables(bp, VARIABLES)
        standing_probe(bp, radius, half_height)
        preferred_exit(bp, half_height)
        rest_rustle.functions(pp, bp)
        # StandUp keeps its original entry instead of using pp.function(), which normally compiles the new callable.
        pp.BP.compile_blueprint(bp)
        stand_up(bp)
        rest_rustle.splice_begin(pp, bp)
        pp.compiled(bp)
        cdo, wanted = defaults(bp, exits, spots)
        wanted["RustleSound"] = sound
        for name, value in wanted.items():
            cdo.set_editor_property(name, value)
        pp.ASSETS.set_metadata_tag(bp, STAMP, stamp)
        if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + REST)
    u.log(f"LUNDEN_REST_EXIT_OK spots={len(exits)} candidates={sum(len(row['candidates']) for row in exits)} check={check}")


if __name__ == "__main__":
    main("--check" in sys.argv[1:])
