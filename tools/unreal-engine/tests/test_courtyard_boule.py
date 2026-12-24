"""Play an entire local end of boule on the ordinary Lunden map (#2350)."""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
CONTRACT = json.loads((TOOLS / "boule-contract.json").read_text(encoding="utf-8"))
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
OUT = PROJECT / "Saved/Boule2350"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
PHASES = ("jack", "ball", "done", "over")


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def wait_for(predicate, reason, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        yield
    raise RuntimeError(reason)


def wait(world, seconds):
    end = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from wait_for(lambda: u.GameplayStatics.get_time_seconds(world) >= end, "The PIE clock stalled")


def press_e(world, controller):
    u.SystemLibrary.execute_console_command(world, "Input.+key E 1", controller)
    yield
    u.SystemLibrary.execute_console_command(world, "Input.-key E", controller)


def prop(court, key):
    return court.get_editor_property(key)


def state(court):
    return {"phase": PHASES[prop(court, "Phase")], "turn": prop(court, "Turn"),
            "left": list(prop(court, "Left")), "scores": list(prop(court, "Score"))}


def one(world, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    require(len(found) == 1, f"Expected one actor tagged {tag}, found {len(found)}")
    return found[0]


def existing_floor(world, pawn, x, y):
    hit = u.SystemLibrary.line_trace_single(world, u.Vector(x, y, 150), u.Vector(x, y, -30),
                                            u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    fields = hit.to_tuple() if hit else None
    require(fields and fields[0] and abs(fields[5].z - CONTRACT["circle"][2]) < 8, f"Court floor missing at {x},{y}")
    return fields[5]


def put_player(world, pawn, x, y):
    floor = existing_floor(world, pawn, x, y)
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(floor + u.Vector(0, 0, half + 3), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from wait(world, .2)
    require(not pawn.character_movement.is_falling(), "Player never stood on the actual courtyard")


def aim(world, controller, point):
    camera = u.GameplayStatics.get_player_camera_manager(world, 0)
    controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), point))
    yield from wait(world, .12)


def capture(world, controller, name):
    target = OUT / (name + ".png")
    target.unlink(missing_ok=True)
    size = viewport_capture.request(world, target, controller)
    yield from wait_for(lambda: target.is_file() and target.stat().st_size > 32, "The live viewport PNG was not written")
    viewport_capture.verify(target, size)


def capture_ui(world, controller, name):
    """A picture with the HUD (the badge): the shot command's showui."""
    target = OUT / (name + ".png")
    target.unlink(missing_ok=True)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{target.as_posix()}" -nosuffix', controller)
    yield from wait_for(lambda: target.is_file() and target.stat().st_size > 32, "The viewport PNG was not written")
    viewport_capture.verify(target, None)


def compare_physics(court, fixture):
    court.call_method("ResetCourt", (True,))
    for row in fixture["start"]:
        court.call_method("Land", (row["id"], u.Vector(*row["position"]), u.Vector(*row["velocity"])))
    first = fixture["start"][0]["id"]
    def sample():
        return {"active": prop(court, "Active")[first], "position": prop(court, "Positions")[first].to_tuple(),
                "velocity": prop(court, "Velocities")[first].to_tuple()}

    landed = sample()
    expected_velocity = fixture["start"][0]["velocity"]
    require(landed["active"] and landed["position"] != (0, 0, 0)
            and math.dist(landed["velocity"], expected_velocity) < .001,
            f"{fixture['name']} Land did not initialise object {first}: {landed}")
    for tick in range(fixture["steps"]):
        court.call_method("PhysicsStep")
        if tick == 0:
            first_step = sample()
        if tick % 40 == 39:
            yield
    points, speeds = prop(court, "Positions"), prop(court, "Velocities")
    error = max(math.dist(points[row["id"]].to_tuple()[:2], row["position"][:2]) for row in fixture["end"])
    velocity = max(math.dist(speeds[row["id"]].to_tuple(), row["velocity"]) for row in fixture["end"])
    require(error < .1 and velocity < .1, f"{fixture['name']} differs from the web: {error:.4f} cm and {velocity:.4f} cm/s, {landed=} {first_step=}")
    return {"case": fixture["name"], "positionErrorCm": error, "velocityErrorCmS": velocity}


def guarded_use(world, pawn, controller, court):
    carries = MEASUREMENTS["interaction"]["carry"]["items"]
    index, row = next((i, item) for i, item in enumerate(carries) if item["id"].startswith("furn_basketball_"))
    item = one(world, row["id"])
    box = one(world, "carry:" + row["id"])
    hand = next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C")
    home, rotation = item.get_actor_location(), item.get_actor_rotation()
    hand.call_method("Take", (index, item, box))
    require(prop(hand, "Held") == index and not court.call_method("CanPlay"), "A carried item did not block the boule court")
    yield from press_e(world, controller)
    yield from wait(world, .15)
    require(not prop(court, "Busy"), "E with a carried item threw a ball")
    if prop(hand, "Held") >= 0:
        hand.call_method("Release", (home, rotation, True))
    controller.set_editor_property("show_mouse_cursor", True)
    require(not court.call_method("CanPlay"), "A menu cursor did not block the boule court")
    yield from press_e(world, controller)
    yield from wait(world, .15)
    controller.set_editor_property("show_mouse_cursor", False)
    require(not prop(court, "Busy"), "E while using the cursor threw a ball")
    require(court.call_method("CanPlay"), "The empty hand could not resume boule")


def verify_mallard(world):
    ident = MEASUREMENTS["site"]["riverDucks"]["birds"][0]["id"]
    bird = one(world, f"river-duck:{ident}")
    patrol = one(world, f"river-duck-patrol:{ident}")
    require(prop(patrol, "Bird") == bird, "The refreshed SiteWorld lost the first mallard's patrol")
    first = bird.get_actor_location()
    yield from wait(world, .6)
    travelled = (bird.get_actor_location() - first).length()
    require(travelled > 4, "The mallard in the refreshed SiteWorld did not move")
    return {"id": ident, "travelledCm": travelled}


u.AutomationScheduler.set_latent_command_timeout(180)


@u.AutomationScheduler.add_latent_command
def run():
    require(u.EditorLoadingAndSavingUtils.load_map(MAP), "Could not load L_Lunden")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "physics": [], "throws": []}
    try:
        LEVELS.editor_request_begin_play()
        world = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(world, 0), "No ordinary pawn")
        controller = pawn.get_controller()
        court = one(world, "boule:court")
        result["mallard"] = yield from verify_mallard(world)
        if sky := u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky"):
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                           "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky[0].call_method("UpdateSky")
        balls = prop(court, "BallActors")
        require(len(balls) == 7 and all(ball.get_editor_property("hidden") for ball in balls), "Balls were not hidden before play")
        # #2350: the web's impact sounds (ball 0, rail 1); the lone rolling ball is silent
        heard = {"gravel": None, "boule-to-boule": 0, "boule-to-jack": 0, "edge": 1}
        for fixture in CONTRACT["physics"]:
            before = prop(court, "SoundsPlayed")
            result["physics"].append((yield from compare_physics(court, fixture)))
            count, kind = prop(court, "SoundsPlayed") - before, heard[fixture["name"]]
            require((count == 0) if kind is None else (count >= 1 and prop(court, "LastSound") == kind),
                    f"{fixture['name']}: {count} impact sounds, last {prop(court, 'LastSound')}")
            result["physics"][-1]["sounds"] = count
        badge = lambda: str(prop(court, "BadgeText"))  # noqa: E731
        court.call_method("ResetCourt", (True,))
        x, y, z = CONTRACT["circle"]
        far_target = u.Vector(*CONTRACT["end"][1]["aim"])
        yield from put_player(world, pawn, x, y + 145)
        yield from aim(world, controller, far_target)
        yield from press_e(world, controller)
        yield from wait(world, .15)
        require(not prop(court, "Busy") and state(court)["phase"] == "jack", "E outside the circle threw a ball")
        require(badge() == CONTRACT["texts"]["circle"] and prop(court, "Badge").is_visible(), f"No circle refusal: {badge()}")
        yield from put_player(world, pawn, x, y)
        yield from aim(world, controller, far_target)
        yield from guarded_use(world, pawn, controller, court)
        result["blockedE"] = ["outside circle", "with carried basketball", "with active cursor"]
        for index, row in enumerate(CONTRACT["end"]):
            yield from aim(world, controller, u.Vector(*row["aim"]))
            yield from press_e(world, controller)
            yield from wait_for(lambda: prop(court, "Busy"), f"E did not throw ball {index}")
            flying = prop(court, "FlightIndex")
            require(badge().startswith("Lag ") and " kastar" in badge(), f"No throw badge: {badge()}")
            sounds = prop(court, "SoundsPlayed")
            require(prop(court, "Flying") and not balls[flying].get_editor_property("hidden"), "No visible throwing arc")
            if index == 1 and RHI:
                yield from wait(world, .25)
                yield from capture(world, controller, "jack-flight")
            yield from wait_for(lambda: not prop(court, "Busy"), f"Ball {index} did not come to rest")
            actual = state(court)
            expected = {key: row[key] for key in actual}
            require(actual == expected, f"Throw {index} disagrees with web rules: {actual} vs {expected}")
            require(badge() == str(prop(court, "Message")) and badge(), f"No verdict badge: {badge()}")
            require(prop(court, "SoundsPlayed") > sounds, f"Throw {index} landed without a sound")
            if index == len(CONTRACT["end"]) - 1 and RHI:
                yield from capture_ui(world, controller, "verdict-badge")
            result["throws"].append({**actual, "object": flying, "positionCm": prop(court, "Positions")[flying].to_tuple()})
        require(prop(court, "RoundPoints") == 3 and prop(court, "JackTeam") == 0, "The winning team did not keep the jack")
        require(all(prop(court, "Active")), "All seven objects should remain visible at the scored end")
        scoreboard = one(world, "boule:score")
        face_tag = prop(court, "BoardFaceTag")
        face = one(world, face_tag).get_component_by_class(u.StaticMeshComponent)
        surface = face.get_material(0)
        require(surface == prop(court, "BoardFaceMaterial") and surface.get_name() == "M_BouleScoreboard",
                "The old baked scoreboard canvas was not replaced on the exact imported mesh")
        said = lambda tag: str(one(world, tag).get_component_by_class(u.TextRenderComponent).get_editor_property("text"))  # noqa: E731
        # #3001: the web's board: the team columns' points, the turn line and the message line (src/boule.js drawBoard)
        text = {tag: said(tag) for tag in ("boule:headline", "boule:points:0", "boule:points:1", "boule:score", "boule:message")}
        holes = [one(world, f"boule:dot-hole:{team}:{j}").get_editor_property("hidden") for team in range(2)
                 for j in range(CONTRACT["constants"]["balls"])]
        require(text == {"boule:headline": "Boule · Omgång 1 · till 13", "boule:points:0": "3", "boule:points:1": "0",
                         "boule:score": "Tryck E på banan för nästa omgång", "boule:message": "Omgång 1: Lag 1 får 3 poäng"}
                and not any(holes), f"Scored board did not update: {text}, holes hidden {holes}")
        if RHI:
            yield from aim(world, controller, far_target)
            yield from capture(world, controller, "scored-court")
            desk_x, desk_y, desk_z = CONTRACT["desk"]
            yield from put_player(world, pawn, desk_x - 100, desk_y)
            yield from aim(world, controller, u.Vector(desk_x, desk_y, desk_z))
            yield from capture(world, controller, "scoreboard")
            yield from put_player(world, pawn, x, y)
            yield from aim(world, controller, far_target)
        yield from press_e(world, controller)
        yield from wait(world, .15)
        final = state(court)
        require(final == {"phase": "jack", "turn": 0, "left": [3, 3], "scores": [3, 0]}, f"E collection failed: {final}")
        require(prop(court, "EndNumber") == 2 and all(ball.get_editor_property("hidden") for ball in balls),
                "Collect did not clear the court for the next end")
        require(badge() == str(prop(court, "Message")), f"Collect showed no verdict: {badge()}")
        # a finished game takes no more throws: the web's refusal, not a silent new game
        court.set_editor_property("Phase", 3, u.PropertyAccessChangeNotifyMode.NEVER)
        yield from press_e(world, controller)
        yield from wait(world, .15)
        require(state(court)["phase"] == "over" and state(court)["scores"] == [3, 0] and badge() == CONTRACT["texts"]["over"],
                f"E on a finished game: {state(court)} {badge()}")
        result["soundsPlayed"] = prop(court, "SoundsPlayed")
        result.update({"nextEnd": final, "scoreboard": text, "boardFaceTag": str(face_tag), "boardFaceMaterial": surface.get_path_name()})
        u.log("LUNDEN_COURTYARD_BOULE_TEST_OK " + json.dumps(result))
    finally:
        LEVELS.editor_request_end_play()
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(saved, EDITOR)
