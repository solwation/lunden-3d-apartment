"""#2962: the paddock ponies shared with web players (pony_share.py).

The test is the launcher here: it feeds BPC_LundenSharedRoom packets with a `pd` row (unreal/Launcher/SharedPaddock.cs
writes them; SharedPaddockTests drives that side through a local Worker with a web player) and checks Zoey:
1. following a web leader: she jumps to the snapshot's place when far from it, with its heading and gait; Princess, whom
   the row does not carry, stays on her day; the next snapshot is glided to over one interval (src/paddock.js followPony);
   the leader's hay amount shows in her box;
2. a pat by this player while following counts here and is sent (`shared pd pet 0`); a pat the leader's snapshot shows
   (state pet) whinnies and sends hearts without counting;
3. the leader gone: she walks home to her day (the curiosity's StartHome);
4. leading for a web player: a pat the room forwards (from the web player's feet) turns her to those feet without counting,
   and each pony reports itself every second (`shared pd s <i> <x> <y> <yaw> <state> <hay>`);
5. out of the room: neither.
With RHI: pictures of the followed pony and of the remote pat's hearts."""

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

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "PonyShare2962"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
HEADER = "1\tX\t10\t10\t7\t"
IDLE, WALK, GRAZE, PET = 0, 1, 2, 3  # paddock_ponies.py GAITS
HOME = 6  # paddock_ponies.py MODES

u.AutomationScheduler.set_latent_command_timeout(600)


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


def row(poses, follow=1, lead=0, others=0, seq=1, hay=("-", "-"), pet=(0, -1, 0, 0)):
    """The launcher's `pd` row (poses: pony index -> (x, y, yaw, gait, state))."""
    cells = ["pd", str(follow), str(lead), str(others), str(seq)]
    for i in range(2):
        cells += [f"{v:g}" for v in poses[i]] if i in poses else ["-"] * 5
    cells += [str(h) for h in hay] + [f"{v:g}" for v in pet]
    return "\t".join(cells)


def picture(world, location, name):
    view = one(world, "test:2962-camera")
    eye = location + u.Vector(-520, -380, 260)
    view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, location + u.Vector(0, 0, 110)), False, True)
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    pawn = u.GameplayStatics.get_player_character(world, 0)
    component.set_editor_properties({"texture_target": target, "fov_angle": 45, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view, pawn], "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, 960, 600)
    return {"eyeCm": [eye.x, eye.y, eye.z]}


def yaw_off(a, b):
    return abs((a - b + 180) % 360 - 180)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["paddockPonies"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2962-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": []}
    problems = []

    def say(name, ok, **extra):
        result["checks"].append({"check": name, "ok": bool(ok), **extra})
        u.log(f"LUNDEN_PONY_SHARE {'ok' if ok else 'FAIL'} {name} {json.dumps(extra)}")
        if not ok:
            problems.append(name)

    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        first = spec["ponies"][0]["frames"][0]["cm"]
        pawn.set_actor_location(u.Vector(first[0], first[1] - 1500, first[2] + 200), False, True)
        zoey = yield from await_value(lambda: one(world, "paddock-pony-patrol:Zoey"), 40, "Zoey did not stream")
        princess = yield from await_value(lambda: one(world, "paddock-pony-patrol:Princess"), 10, "Princess did not stream")
        for each in (zoey, princess):
            each.set_editor_property("Curiosity", False)  # (the share is checked on the day, not the visitor's curiosity)
            each.get_editor_property("Figure").set_editor_property(
                "visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        need(zoey.get_editor_property("Index") == 0 and princess.get_editor_property("Index") == 1, "The patrols lack their index")
        comps = {x.get_class().get_name(): x for x in pawn.get_components_by_class(u.ActorComponent)}
        room = comps["BPC_LundenSharedRoom_C"]
        u.SystemLibrary.clear_timer(room, "RefreshShared")  # this script is the launcher's table now
        pony = zoey.get_editor_property("Bird")
        other = princess.get_editor_property("Bird")
        yield from seconds(world, 1.0)

        def packet(text, joined=True):
            room.call_method("ReceiveShared", (HEADER + "\n" + text if joined else "1\t\t-1\t-1\t7\t",))
            need(room.get_editor_property("Joined") == joined, "The room component did not take the packet")

        def flat(a, b):
            return math.hypot(a.x - b.x, a.y - b.y)

        # 1. A web leader's snapshot: Zoey 10 m from where she is, walking; Princess not carried.
        start = pony.get_actor_location()
        here = start + u.Vector(0, 1000, 0)
        other_at = other.get_actor_location()
        packet(row({0: (here.x, here.y, 35, WALK, 2)}, hay=(0.4, 0.9)))
        yield from seconds(world, .5)
        at = pony.get_actor_location()
        say("jumps to the leader's place", flat(at, here) < 3 and zoey.get_editor_property("Shared"), offCm=flat(at, here))
        say("takes the leader's heading and gait", yaw_off(pony.get_actor_rotation().yaw, 35) < 1
            and zoey.get_editor_property("ActiveGait") == WALK, yaw=pony.get_actor_rotation().yaw, gait=zoey.get_editor_property("ActiveGait"))
        say("stands on the ground", abs(at.z - start.z) < 150, zCm=at.z, fromZ=start.z)
        say("shows the leader's hay", abs(zoey.get_editor_property("HayAmount") - 0.4) < 1e-3, hay=zoey.get_editor_property("HayAmount"))
        say("a pony the row does not carry keeps its day", not princess.get_editor_property("Shared"), movedCm=flat(other.get_actor_location(), other_at))
        if RHI:
            result["followPicture"] = picture(world, at, "1-followed")
        # 2. The next snapshot 2 m on: a glide over one interval, not a jump.
        on = here + u.Vector(200, 0, 0)
        packet(row({0: (on.x, on.y, 90, WALK, 2)}, seq=2))
        yield from seconds(world, .35)
        mid = flat(pony.get_actor_location(), on)
        yield from seconds(world, 1.0)
        end = flat(pony.get_actor_location(), on)
        say("glides to the next snapshot", 20 < mid < 190 and end < 2 and yaw_off(pony.get_actor_rotation().yaw, 90) < 1,
            midCm=mid, endCm=end, yaw=pony.get_actor_rotation().yaw)
        # 3. This player's own pat while following: counted here and sent to the leader.
        pets, sent = zoey.get_editor_property("Pets"), zoey.get_editor_property("PetsSent")
        zoey.call_method("Pet", (pawn.get_actor_location(),))
        yield from seconds(world, .3)
        say("an own pat counts and is sent", zoey.get_editor_property("Pets") == pets + 1 and zoey.get_editor_property("PetsSent") == sent + 1
            and zoey.get_editor_property("ActiveGait") == PET, pets=zoey.get_editor_property("Pets"), sent=zoey.get_editor_property("PetsSent"))
        yield from seconds(world, zoey.get_editor_property("PetSeconds") + .5)
        say("then the leader's gait again", zoey.get_editor_property("ActiveGait") == WALK, gait=zoey.get_editor_property("ActiveGait"))
        # 4. The leader's snapshot shows her petted by somebody else: hearts and a whinny here, not counted.
        pets, sent = zoey.get_editor_property("Pets"), zoey.get_editor_property("PetsSent")
        packet(row({0: (on.x, on.y, 90, PET, 4)}, seq=3))
        yield from seconds(world, .5)
        say("somebody else's pat shows", zoey.get_editor_property("PetT") > 0 and zoey.get_editor_property("HeartsLive")
            and zoey.get_editor_property("Pets") == pets and zoey.get_editor_property("PetsSent") == sent
            and zoey.get_editor_property("ActiveGait") == PET, petT=zoey.get_editor_property("PetT"))
        if RHI:
            result["heartsPicture"] = picture(world, pony.get_actor_location(), "2-somebody-elses-pat")
        # 5. The leader is gone (follow 0): she walks home to her day.
        packet(row({0: (on.x, on.y, 90, IDLE, 0)}, follow=0, seq=3))
        yield from seconds(world, .5)
        say("the leader gone: she walks home", not zoey.get_editor_property("Shared") and zoey.get_editor_property("Mode") == HOME,
            mode=zoey.get_editor_property("Mode"))
        yield from await_value(lambda: zoey.get_editor_property("Mode") == 0, 90, "Zoey did not get back to her day")
        say("back on her day", True, follows=zoey.get_editor_property("Follows"))
        # 6. Leading for a web player: the room forwards its pat (from its feet), and both ponies report themselves.
        pets = zoey.get_editor_property("Pets")
        feet = pony.get_actor_location() + u.Vector(250, -150, 0)
        packet(row({}, follow=0, lead=1, others=1, seq=3, pet=(1, 0, feet.x, feet.y)))
        yield from seconds(world, 1.3)
        face = zoey.get_editor_property("Face")
        say("a forwarded pat turns her to the patter", zoey.get_editor_property("PetT") > 0 and zoey.get_editor_property("Pets") == pets
            and flat(face, feet) < 2 and zoey.get_editor_property("PetSeen") == 1, faceOffCm=flat(face, feet))
        for patrol, i in ((zoey, 0), (princess, 1)):
            report = (patrol.get_editor_property("ShareReport") or "").split("\t")
            loc, bird = patrol.get_editor_property("Bird").get_actor_location(), patrol.get_editor_property("Bird")
            # (the report is up to a second old: a petted pony turns to the patter at TurnRate meanwhile)
            turn = 5 + (patrol.get_editor_property("TurnRate") if i == 0 else 0)
            hay = patrol.get_editor_property("HayAmount")
            ok = (len(report) == 9 and report[:4] == ["shared", "pd", "s", str(i)] and abs(float(report[4]) - loc.x) < 60
                  and abs(float(report[5]) - loc.y) < 60 and yaw_off(float(report[6]), bird.get_actor_rotation().yaw) < turn
                  and 0 <= int(report[7]) <= 5 and (i or report[7] == "4") and abs(float(report[8]) - hay) < .05)
            say(f"pony {i} reports itself as leader", ok, report=report, at=[loc.x, loc.y], yaw=bird.get_actor_rotation().yaw, hay=hay)
        packet(row({}, follow=0, lead=1, others=1, seq=3, pet=(1, 0, feet.x, feet.y)))  # (the same pat again: once)
        yield from seconds(world, .3)
        say("a forwarded pat is taken once", zoey.get_editor_property("PetSeen") == 1)
        # 7. Out of the room: neither following nor leading.
        packet("", joined=False)
        yield from seconds(world, .5)
        say("out of the room", not zoey.get_editor_property("Shared") and not zoey.get_editor_property("ShareLeads"))
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_PONY_SHARE_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_PONY_SHARE_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_PONY_SHARE_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
