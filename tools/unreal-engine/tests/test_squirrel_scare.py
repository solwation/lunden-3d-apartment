"""#2947: a squirrel on the ground is frightened up a trunk by a player who comes right up to it or runs near it
(squirrel_scare.py), and goes back to its baked day afterwards.

The sky hour is set to a long ground stretch of one squirrel's baked day (inside the repeated loop). A player standing
still 3 m off does not frighten it; one stepping within SQUIRRELS.touch does: it flees to the foot of one of its own
climbs, climbs it and clings at the top, then (calm time cut short) climbs down head first and runs back to where the
hour puts it, and rejoins the day. A second scare by a running player (a launch, at about 3 m/s) within its shy reach.
The bestiary's `squirrel:<name>` card is found with the action `scare`. #3350: another player's ghost (a BP_LundenPeer)
frightens it too: still within the shy reach nothing, moving fast it does, and rising from a crouch it does; those scares
are not the local player's, so the bestiary keeps its two. With RHI: pictures of the flight and the climb."""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
from png_export import export_png  # noqa: E402
import save_isolation  # noqa: E402

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SquirrelScare2947"
MAP = "/Game/Lunden/Maps/L_Lunden"
BOOK = "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
GROUND = (0, 1, 2, 4)

u.AutomationScheduler.set_latent_command_timeout(300)


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def await_value(action, timeout, message):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = action()
        if value:
            return value
        yield
    raise RuntimeError(message)


def seconds(world, count):
    end = u.GameplayStatics.get_time_seconds(world) + count
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 60, "The PIE world clock stalled")


def ground_stretch(day):
    """The middle of the longest stretch (>= 12 s) of ground keys inside the loop: (clock, key)."""
    loop, t, c = day.get("loop"), day["times"], day["clip"]
    best, i = None, 0
    while i < len(t) - 1:
        if c[i] not in GROUND:
            i += 1
            continue
        j = i
        while j + 1 < len(t) and c[j + 1] in GROUND:
            j += 1
        inside = loop and loop["start"] <= t[i] and t[j] < loop["start"] + loop["length"]
        if inside and t[j] - t[i] >= 12 and (not best or t[j] - t[i] > best[1] - best[0]):
            best = (t[i], t[j])
        i = j + 1
    return best


def trunk_near(world, foot, ignore):
    """Whether something solid stands at a trunk foot: eight level traces 1.5 m up, from 1.5 m out towards it."""
    up = foot + u.Vector(0, 0, 150)
    for k in range(8):
        a = math.radians(45 * k)
        start = up + u.Vector(150 * math.cos(a), 150 * math.sin(a), 0)
        hit = u.SystemLibrary.line_trace_single(world, start, up, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, ignore,
                                                u.DrawDebugTrace.NONE, True)
        if hit is not None and hit.to_tuple()[0]:
            return True
    return False


def picture(world, location, name, back=1.0):
    view = one(world, "test:2947-camera")
    eye = location + u.Vector(-220, 160, 90) * back
    view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, location + u.Vector(0, 0, 10)), False, True)
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    pawn = u.GameplayStatics.get_player_character(world, 0)
    component.set_editor_properties({"texture_target": target, "fov_angle": 50, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view, pawn], "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, 960, 600)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["squirrels"]
    # the squirrel with the longest ground stretch in its loop
    found = [(row, ground_stretch(row["day"])) for row in spec["animals"]]
    row, (g0, g1) = max(((r, s) for r, s in found if s), key=lambda rs: rs[1][1] - rs[1][0])
    clock = (g0 + g1) / 2
    name = row["name"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": clock / 3600,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2947-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    # #3350: another player's ghost, copied into PIE (placed out of the way until the test moves it)
    ghost = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.load_class(None, PEER), u.Vector(0, 0, -50000))
    ghost.tags = [u.Name("test:3350-peer")]
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "squirrel": name, "hour": round(clock / 3600, 4), "checks": []}
    problems = []

    def say(check, ok, **extra):
        result["checks"].append({"check": check, "ok": bool(ok), **extra})
        u.log(f"LUNDEN_SQUIRREL_SCARE {'ok' if ok else 'FAIL'} {check} {json.dumps(extra)}")
        if not ok:
            problems.append(check)

    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        animal = yield from await_value(lambda: one(world, f"squirrel:{name}"), 30, f"Squirrel {name} did not stream")
        day = one(world, f"squirrel-day:{name}")
        need(len(day.get_editor_property("ClimbFrom")) > 0, f"Squirrel {name} has no trunk to flee up")
        animal.skeletal_mesh_component.set_editor_property(
            "visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        pc = u.GameplayStatics.get_player_controller(world, 0)
        book = pc.get_component_by_class(u.load_class(None, BOOK))
        yield from await_value(lambda: book.get_editor_property("Book"), 20, "The profile's bestiary did not open")
        yield from seconds(world, .5)
        baked = animal.get_actor_location()
        need(not animal.get_editor_property("hidden") and not day.get_editor_property("Off"), "The squirrel is not out on its day")
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def stand(dx, dy):
            pawn.set_actor_location(baked + u.Vector(dx, dy, half + 5), False, True)
            pawn.character_movement.stop_movement_immediately()

        # 1. Standing still 3 m off: nothing (no speed, no rise, beyond SQUIRRELS.touch).
        stand(-300, 0)
        yield from seconds(world, 1.0)
        say("a still player 3 m off does not frighten it", not day.get_editor_property("Off"), scares=day.get_editor_property("Scares"))
        # 2. Right up to it (within 1.5 m): it flees to a trunk's foot, up the trunk, clinging at the top.
        stand(-100, 0)
        def why():
            at, me = day.get_editor_property("BakedAt"), day.get_editor_property("PlayerAt")
            return json.dumps({"dCm": math.hypot(at.x - me.x, at.y - me.y), "onGround": day.call_method("OnGround"),
                               "groundHit": day.get_editor_property("GroundHit"), "groundAt": day.get_editor_property("GroundAt"),
                               "bakedZ": at.z, "want": day.get_editor_property("Want"), "bakedOut": day.get_editor_property("BakedOut"),
                               "shared": day.get_editor_property("Shared")})
        try:
            yield from await_value(lambda: day.get_editor_property("Off"), 10, "")
        except RuntimeError:
            raise RuntimeError("The squirrel did not take fright at a touch: " + why())
        say("a touch frightens it", day.get_editor_property("Phase") == 1 and day.get_editor_property("Scares") == 1)
        stand(-2500, 0)  # (away again, so nothing renews the scare)
        yield from seconds(world, .3)
        if RHI:
            picture(world, animal.get_actor_location(), "1-fleeing")
        foot = day.get_editor_property("Positions")[day.get_editor_property("ClimbFrom")[day.get_editor_property("Pick")]]

        yield from await_value(lambda: day.get_editor_property("Phase") >= 2, 30, "The squirrel did not reach its trunk")
        yield from seconds(world, .3)
        at = animal.get_actor_location()
        flat = math.hypot(at.x - foot.x, at.y - foot.y)
        say("runs to the foot of its trunk and climbs", flat < 80 and day.get_editor_property("ActiveClip") == 3 and day.get_editor_property("Phase") == 2,
            offFootCm=flat, fromBakedCm=(foot - baked).length())
        yield from await_value(lambda: day.get_editor_property("Phase") >= 3 or animal.get_actor_location().z > foot.z + 120, 30,
                               "The squirrel did not climb its trunk")
        if RHI and day.get_editor_property("Phase") == 2:
            picture(world, animal.get_actor_location(), "2-up-the-trunk", back=1.4)
        yield from await_value(lambda: day.get_editor_property("Phase") >= 3, 30, "The squirrel did not climb its trunk")
        yield from seconds(world, .3)
        top = animal.get_actor_location()
        say("climbs up and clings at the top", top.z > foot.z + 140 and day.get_editor_property("ActiveClip") == 0, riseCm=top.z - foot.z)
        trunk = trunk_near(world, foot, [pawn])
        say("a trunk stands where it climbs", trunk)
        # every squirrel's trunks: how many of its baked climbs have solid trunk collision (none in the home block, as on
        # the web; test_squirrel_trees.py checks the drawn trunks, #3199)
        result["trunks"] = {}
        for other in spec["animals"]:
            od = one(world, f"squirrel-day:{other['name']}")
            feet = [od.get_editor_property("Positions")[k] for k in od.get_editor_property("ClimbFrom")]
            result["trunks"][other["name"]] = [sum(trunk_near(world, f, [pawn]) for f in feet), len(feet)]
        u.log("LUNDEN_SQUIRREL_SCARE trunks " + json.dumps(result["trunks"]))
        # 3. Calm time cut short: down head first, back over the ground and into its day at the hour's place.
        day.set_editor_property("CalmUntil", 0.0)
        yield from await_value(lambda: day.get_editor_property("Phase") >= 4, 30, "The squirrel stayed up after its calm")
        yield from seconds(world, .2)
        say("climbs down head first", day.get_editor_property("ActiveClip") == 3)
        yield from await_value(lambda: not day.get_editor_property("Off"), 60, "The squirrel did not go back to its day")
        yield from seconds(world, .3)
        back = (animal.get_actor_location() - day.get_editor_property("BakedAt")).length()
        say("back on its baked day", back < 2, offBakedCm=back)
        # 4. A running player within its shy reach (not touching): frightened again.
        baked = animal.get_actor_location()
        reach = day.get_editor_property("ShyCm") * day.get_editor_property("ReachFactor")
        stand(-(reach - 150), 0)
        yield from seconds(world, .5)
        need(not day.get_editor_property("Off"), "The squirrel took fright at a still player")
        pawn.launch_character(u.Vector(400, 0, 250), True, True)  # (in the air: no braking on the ground)
        yield from await_value(lambda: day.get_editor_property("Off"), 5, "A running player did not frighten the squirrel")
        say("a running player frightens it", day.get_editor_property("Scares") == 2, reachCm=reach)
        # 5. The bestiary: the card is found with the scare counted.
        saved = book.get_editor_property("Book")
        keys = [str(k) for k in saved.get_editor_property("ActionKeys")] if saved else []
        counts = list(saved.get_editor_property("ActionCounts")) if saved else []
        actions = dict(zip(keys, counts))
        ident = f"squirrel:{name}"
        say("the bestiary counts the scares", saved and ident in [str(i) for i in saved.get_editor_property("FoundIds")]
            and actions.get(ident + "|scare") == 2, actions={k: v for k, v in actions.items() if k.startswith("squirrel")})
        # 6. #3350: another player (a peer's ghost) frightens it too; the local player stands far off.
        peer = one(world, "test:3350-peer")
        need(peer, "The test's peer did not reach PIE")

        def settle():
            stand(-2500, 0)
            yield from await_value(lambda: day.get_editor_property("Phase") >= 3 or not day.get_editor_property("Off"), 60,
                                   "The squirrel did not climb its trunk")
            day.set_editor_property("CalmUntil", 0.0)
            yield from await_value(lambda: not day.get_editor_property("Off"), 90, "The squirrel did not go back to its day")
            yield from seconds(world, .5)

        def ghost_at(dx, dy=0.0, crouch=False):
            """The peer's state row as the network applies it (build_network_peers.py ApplyState: its feet, crouch)."""
            at = baked + u.Vector(dx, dy, 0)
            fields = ["ghost-3350", "Spoke", "", str(at.x), str(at.y), str(at.z), "0", "0", "1" if crouch else "0", "0", "0", "0"]
            peer.call_method("ApplyState", (fields,))

        def running(dx):
            """Rows 3 m apart every 0.25 s (SpeedCm 15 m/s while it glides) until the squirrel takes fright."""
            end, k = time.monotonic() + 8, 0
            while time.monotonic() < end and not day.get_editor_property("Off"):
                ghost_at(dx, 300.0 * (k % 2))
                k += 1
                yield from seconds(world, .25)

        yield from settle()
        stand(-2500, 0)
        baked = animal.get_actor_location()
        ghost_at(-(reach - 150))
        yield from seconds(world, 1.0)
        say("a still player near it does not frighten it", not day.get_editor_property("Off"))
        yield from running(-(reach - 150))
        say("another player running near frightens it", day.get_editor_property("Off") and day.get_editor_property("Scares") == 3,
            scares=day.get_editor_property("Scares"))
        ghost_at(-2500)
        yield from settle()
        baked = animal.get_actor_location()
        ghost_at(-(reach - 150), crouch=True)
        ghost_at(-(reach - 150), crouch=True)
        yield from seconds(world, 1.0)
        need(not day.get_editor_property("Off"), "The squirrel took fright at a crouched, still player")
        ghost_at(-(reach - 150), crouch=False)
        yield from await_value(lambda: day.get_editor_property("Off"), 5, "Another player rising from a crouch did not frighten the squirrel")
        say("another player rising from a crouch frightens it", day.get_editor_property("Scares") == 4)
        ghost_at(-2500)
        saved = book.get_editor_property("Book")
        counts = dict(zip([str(k) for k in saved.get_editor_property("ActionKeys")], list(saved.get_editor_property("ActionCounts"))))
        say("the other players' scares are not in the local bestiary", counts.get(ident + "|scare") == 2, scare=counts.get(ident + "|scare"))
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_SQUIRREL_SCARE_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_SQUIRREL_SCARE_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_SQUIRREL_SCARE_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        u.get_editor_subsystem(u.EditorActorSubsystem).destroy_actor(ghost)
