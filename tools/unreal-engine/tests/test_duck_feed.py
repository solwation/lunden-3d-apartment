"""#2939: feed a mallard on Höje å a bite of a plain slice of bread with an ordinary E press (src/ducks.js feed).

Copy to Content/Python and run run-tests.ps1 [-WithRhi] with filter Editor.Python.Lunden.test_duck_feed on the composed map.
The slice in the hand is set on BP_LundenSandwich directly (its own test makes it from the bag); the press, the bird's
Pick box, the reach, the eating, the cooldown, the quack and the refusals are the real ones. The test owns a temporary
save profile and puts the previous local save files back even on failure.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
spec = measurements["site"]["riverDucks"]
feed = spec["feed"]
T = feed["texts"]
SANDWICH = "/Game/Lunden/Kitchen/BP_LundenSandwich.BP_LundenSandwich_C"
NEAR = 90  # cm from the bird: the hand's view ray reaches 220 cm from the eye (carry.reach)
HOUR = 12.0  # the first bird waddles on the bank at noon (its baked day), and stands still while the hour does
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden before testing the mallards")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "DuckFeed2939"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 270
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Duck feeding test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def duck(name):
        return state["duck"].get_editor_property(name)

    def bread(exists=True, in_hand=True, bites=None, butter=False):
        s = state["sandwich"]
        s.set_editor_properties({"Exists": exists, "InHand": in_hand, "HasButter": butter, "CheeseN": 0, "CucN": 0, "EggN": 0,
                                 "Bites": s.get_editor_property("BitesFull") if bites is None else bites})
        s.call_method("Place")
        s.call_method("Show")

    def picture(file):
        if not capture_enabled:
            return
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    def aim():
        eye = state["pc"].player_camera_manager.get_camera_location()
        target = state["bird"].get_actor_location() + u.Vector(0, 0, feed["pickLiftCm"])
        state["pc"].set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))

    def stand(away):
        """The player about `away` cm from the bird where they stay put (the bank slopes into the river: a spot the
        player slides from is skipped), looking at its Pick box."""
        pawn, bird = state["pawn"], state["bird"]
        at = bird.get_actor_location()
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        tried = []
        for turn in range(0, 360, 45):
            for reach in (away, away + 40):
                rad = math.radians(turn)
                pawn.set_actor_location(at + u.Vector(math.cos(rad), math.sin(rad), 0) * reach + u.Vector(0, 0, height + 10),
                                        False, True)
                pawn.character_movement.stop_movement_immediately()
                yield from seconds(0.8)
                before = pawn.get_actor_location()
                yield from seconds(0.5)
                now = pawn.get_actor_location()
                eye = state["pc"].player_camera_manager.get_camera_location()
                to_pick = (at + u.Vector(0, 0, feed["pickLiftCm"]) - eye).length()
                tried.append([turn, reach, round((now - before).length(), 1), round(to_pick)])
                walking = pawn.character_movement.movement_mode == u.MovementMode.MOVE_WALKING  # (not swimming in the river)
                tried[-1].append(str(pawn.character_movement.movement_mode))
                if walking and (now - before).length() < 3 and to_pick < 180:
                    result["stood"] = {"turn": turn, "reach": reach, "toPickCm": to_pick, "tried": len(tried)}
                    aim()
                    yield from seconds(0.2)
                    return
        raise RuntimeError(f"No steady spot near the mallard: {tried}")

    def press():
        """One E press that reaches the controller's use dispatcher (the first seconds after the start can drop one)."""
        pc, game = state["pc"], state["game"]
        for _ in range(6):
            state["duck"].set_editor_property("LastRefusal", "")
            aim()
            yield
            uses = pc.get_editor_property("HandUses")
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
            yield from seconds(0.2)
            if pc.get_editor_property("HandUses") > uses:
                break
            yield from seconds(0.8)
        hit = state["hand"].get_editor_property("HitActor")
        eye = state["pc"].player_camera_manager.get_camera_location()
        pick = state["duck"].get_component_by_class(u.BoxComponent)
        result["lastAim"] = {"hit": hit.get_actor_label() if hit else None, "eye": [eye.x, eye.y, eye.z],
                             "pick": [*pick.get_world_location().to_tuple()] if pick else None,
                             "half": [*pick.get_scaled_box_extent().to_tuple()] if pick else None,
                             "lastUse": state["hand"].get_editor_property("LastUse"),
                             "tryUse": pc.get_editor_property("HandUses") - uses,
                             "mode": str(state["pawn"].character_movement.movement_mode),
                             "handEye": [*state["hand"].get_editor_property("Eye").to_tuple()],
                             "handAhead": [*state["hand"].get_editor_property("Ahead").to_tuple()],
                             "pawn": [*state["pawn"].get_actor_location().to_tuple()],
                             "now": u.GameplayStatics.get_time_seconds(state["game"])}
        if pick:
            ahead = state["pc"].get_control_rotation().get_forward_vector()
            got = u.SystemLibrary.line_trace_single(state["game"], eye, eye + ahead * 300, u.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                    False, [], u.DrawDebugTrace.NONE, True)
            if got:
                t = got.to_tuple()
                result["lastAim"]["trace"] = [str(t[9].get_actor_label() if t[9] else None), str(t[10].get_name() if t[10] else None), t[3]]
            centre = pick.get_world_location()
            hits = u.SystemLibrary.line_trace_multi(state["game"], eye, centre + (centre - eye) * 0.5,
                                                    u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], u.DrawDebugTrace.NONE, True)
            result["lastAim"]["toPick"] = [(str(h.to_tuple()[9].get_actor_label() if h.to_tuple()[9] else None), h.to_tuple()[3])
                                           for h in (hits or [])]
            result["lastAim"]["rot"] = [state["pc"].get_control_rotation().pitch, state["pc"].get_control_rotation().yaw,
                                        state["pc"].player_camera_manager.get_camera_rotation().pitch,
                                        state["pc"].player_camera_manager.get_camera_rotation().yaw]
            result["lastAim"]["pickCollision"] = str(pick.get_collision_enabled())
            result["lastAim"]["pickResponse"] = str(pick.get_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY))

    try:
        sky = next(iter(u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky")), None)
        if sky:
            sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": HOUR,
                                       "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                row = spec["birds"][0]
                patrols = u.GameplayStatics.get_all_actors_with_tag(game, f"river-duck-patrol:{row['id']}")
                sandwich = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, SANDWICH))
                if hands and patrols and sandwich and hands[0].get_editor_property("HomeReady") \
                        and sandwich.get_editor_property("Loaded"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, pc=pawn.get_controller(), hand=hands[0], duck=patrols[0], sandwich=sandwich,
                     bird=patrols[0].get_editor_property("Bird"))
        skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if skies:
            skies[0].set_editor_properties({"UseClock": False, "Hour": HOUR, "TimeScale": 0.0})
            skies[0].call_method("UpdateSky")
        # #3179: the bread in the hand lures the birds to the player's feet (test_duck_lure.py); here the first bird is fed
        # where its day puts it, so no bird comes (its mate would stand in front of it)
        for row in spec["birds"]:
            for patrol in u.GameplayStatics.get_all_actors_with_tag(game, f"river-duck-patrol:{row['id']}"):
                patrol.set_editor_property("LureReach", 0.0)
        yield from seconds(0.5)
        female = bool(spec["birds"][0]["female"])
        check("the mallard's controller follows its bird with the fed sex's quack",
              (state["duck"].get_actor_location() - state["bird"].get_actor_location()).length() < 1
              and duck("QuackSound").get_name() == "SW_LundenDuckQuack" + ("Female" if female else "Male")
              and duck("DiscoveryId") == ("duck:female" if female else "duck:male"))

        bread(in_hand=False)
        yield from stand(NEAR)
        yield from press()
        check("no bread in the hand: refused", duck("Feeds") == 0 and duck("LastRefusal") == T["bread"],
              refusal=duck("LastRefusal"), aim=result["lastAim"])
        bread(butter=True)
        yield from press()
        check("a buttered slice: refused", duck("Feeds") == 0 and duck("LastRefusal") == T["bread"], refusal=duck("LastRefusal"))
        bread()
        full = state["sandwich"].get_editor_property("Bites")
        # beyond the bird's reach (the hand's view ray reaches less far than reachCm, so the reach is narrowed instead of
        # walking away, which can put the player in the river)
        state["duck"].set_editor_property("FeedReach", NEAR / 3)
        yield from press()
        check("beyond the reach: nothing", duck("Feeds") == 0 and state["sandwich"].get_editor_property("Bites") == full
              and duck("LastRefusal") == "", aim=result["lastAim"])
        state["duck"].set_editor_property("FeedReach", float(feed["reachCm"]))
        yield from press()
        check("E on the mallard with a plain slice feeds it a bite", duck("Feeds") == 1 and duck("Eating") > 0
              and duck("FeedCooldown") > 0 and duck("Quacks") == 1 and duck("LastRefusal") == ""
              and state["sandwich"].get_editor_property("Bites") == full - 1, aim=result["lastAim"],
              feeds=duck("Feeds"), bites=state["sandwich"].get_editor_property("Bites"))
        yield from seconds(0.15)
        check("it eats (the eat clip)", duck("ActiveClip") == duck("EatClip"), clip=duck("ActiveClip"))
        yield from picture("duck-eating")
        yield from press()
        check("again at once: 'Ankan tuggar'", duck("Feeds") == 1 and duck("LastRefusal") == T["chewing"],
              refusal=duck("LastRefusal"))
        for n in range(2, full + 1):
            yield from seconds(feed["cooldownSeconds"] + 0.2)
            yield from stand(NEAR)
            yield from press()
            check(f"feed {n}", duck("Feeds") == n, feeds=duck("Feeds"), refusal=duck("LastRefusal"), aim=result["lastAim"])
        check("the slice's last bite uses it up", not state["sandwich"].get_editor_property("Exists")
              and not state["sandwich"].get_editor_property("InHand"))
        check("the quack waits for its cooldown", 1 <= duck("Quacks") <= duck("Feeds"), quacks=duck("Quacks"))
        yield from seconds(feed["eatSeconds"] + 0.3)
        check("then it goes back to its day", duck("ActiveClip") != duck("EatClip") and duck("Eating") == 0,
              clip=duck("ActiveClip"))
        u.log("LUNDEN_DUCK_FEED_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                levels.editor_request_end_play()
                while editor.get_game_world():
                    yield from wait()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
