"""Use the full clubhouse (Hall, BIO, BILJARD, DJ podium, SPEL) through normal first-person controls (#2352, #2675)."""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import pie_input
import pie_walk
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Clubhouse2675"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)  # #3214: PIE can take minutes to start


def xyz(vector):
    return [round(vector.x, 3), round(vector.y, 3), round(vector.z, 3)]


@u.AutomationScheduler.add_latent_command
def clubhouse():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["clubhouse"]
    if not u.EditorLoadingAndSavingUtils.load_map(WORLD):
        raise RuntimeError("The composed map is required")
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 400
    result = {"engine": u.SystemLibrary.get_engine_version(), "walk": [], "shots": {}}
    RESULTS.mkdir(parents=True, exist_ok=True)

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {result}")
        yield

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(game, tag)

    def feet():
        return pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def press(key):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", player)

    def release(key):
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", player)

    def face(target):
        camera = player.player_camera_manager
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.14)

    def use(expected=None):
        if expected is not None:
            camera = player.player_camera_manager
            eye = camera.get_camera_location()
            target = eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 220
            hit = u.SystemLibrary.line_trace_single(game, eye, target, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                   [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            actor = hit.to_tuple()[9] if hit and hit.to_tuple()[0] else None
            if actor != expected:
                actual = actor.get_actor_label() if actor else None
                raise RuntimeError(f"Ordinary E targets {actual} instead of {expected.get_actor_label()} at {xyz(eye)}")
        yield from pie_input.press_counted(game, player, log=result.setdefault("retries", []))  # #3214: never a lost press
        yield from frames(.26)

    def room_sound(label, indoors):
        """#2352: the step sensor and the ambient sound under the feet answer as the web's stepInfo (wood, indoor, soft)."""
        step = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Player/BPC_LundenStepSurface.BPC_LundenStepSurface_C"))
        audio = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Audio/BPC_LundenAudio.BPC_LundenAudio_C"))
        surface, where, _, _, outdoor, _ = step.call_method("FeetInfo")
        yield from frames(.6)  # the audio component's own tick
        got = {"surface": str(surface), "where": str(where), "outdoor": outdoor,
               "indoors": audio.get_editor_property("Indoors"), "zone": str(audio.get_editor_property("ReverbZone"))}
        result.setdefault("roomSound", {})[label] = got
        if got["indoors"] != indoors or outdoor == indoors or (indoors and (got["surface"], got["where"], got["zone"]) != ("wood", "indoor", "soft")):
            raise RuntimeError(f"Room sound {label}: {got}")

    def verify_anchors():
        for key, proxy in (("entrance", entrance), ("exit", exit_box)):
            centre = u.Vector(*spec[key]["center"])
            if (proxy.get_actor_location() - centre).length() > 0.1:
                raise RuntimeError(f"Ordinary E moved the {key} trigger from {xyz(centre)} to {xyz(proxy.get_actor_location())}")

    def reach(target, label):  # #3206, #3213: the shared low-fps-safe walk
        return (yield from pie_walk.reach(target, label, pawn=pawn, player=player, feet=feet, press=press, release=release,
                                          wait=wait, frames=frames, elapsed=elapsed, xyz=xyz, log=result["walk"]))

    def photo(name):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(target, requested)

    def check_landing(target, label):
        actual = feet()
        error = u.Vector(actual.x - target[0], actual.y - target[1], 0).length()
        if error > 12 or abs(actual.z - target[2]) > 50:
            raise RuntimeError(f"{label} landed at {xyz(actual)} for {target}, horizontal error {error:.1f} cm")
        result[label] = {"feetCm": xyz(actual), "horizontalErrorCm": round(error, 3)}

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len(tagged("clubhouse:portal")) == 2:
                break
            yield from wait("starting normal PIE")
        player = pawn.get_controller()
        entrance, = tagged("clubhouse:pick:entrance")
        exit_box, = tagged("clubhouse:pick:exit")
        entrystate, exitstate = (pick.get_attach_parent_actor() for pick in (entrance, exit_box))
        if len(tagged("world-time:shared")) != 1 or len(tagged("courtyard-cat:Kanel")) != 1:
            raise RuntimeError("The shared clock and Kanel must be loaded alongside the clubhouse")

        # Verify all clubhouse room actors are present in the live PIE world.
        counts = {}
        for role in ("chairSeat", "billiardTable", "billiardBall", "billiardCue", "djPodium", "djCounter",
                     "discoBall", "popcornCart", "pcCase", "gamingChairSeat"):
            expected = sum(b["role"] == role for b in spec["boxes"])
            actual = len(tagged("clubhouse:" + role))
            if actual != expected:
                raise RuntimeError(f"Expected {expected} clubhouse:{role} in PIE, found {actual}")
            counts[role] = actual
        counts["signs"] = len(tagged("clubhouse:sign"))
        if counts["signs"] != len(spec["signs"]):
            raise RuntimeError(f"Expected {len(spec['signs'])} clubhouse signs in PIE, found {counts['signs']}")
        result["counts"] = counts
        result["seats"] = counts["chairSeat"]

        outside = u.Vector(*spec["outside"])
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(outside + u.Vector(0, 0, half + 20), False, True):
            raise RuntimeError("Could not place the fixture in front of the ordinary courtyard playhouse")
        yield from frames(.45)
        player.set_control_rotation(u.Rotator(yaw=-90))
        yield from frames(.12)
        yield from use()
        if entrystate.get_editor_property("ChangeCount") != 0:
            raise RuntimeError("Facing away from the playhouse must leave the portal alone")
        yield from face(entrance.get_actor_location())
        yield from use(entrance)
        verify_anchors()
        check_landing(spec["arrived"], "entered")
        if entrystate.get_editor_property("ChangeCount") != 1:
            raise RuntimeError("The real E press must call the exterior interactable exactly once")

        floor = next(row for row in spec["boxes"] if row["role"] == "floor")
        centre = (u.Vector(*floor["min"]) + u.Vector(*floor["max"])) / 2
        centre.z = 0
        pt = lambda dx, dy, dz=0: centre + u.Vector(dx, dy, dz)
        yield from room_sound("hall", True)

        # 1. Entry hall overview & signs
        yield from face(pt(0, 150, 175))
        yield from frames(.2)
        yield from photo("hall-and-signs")

        # 2. Popcorn cart corner & BIO passage + central aisle
        yield from reach(pt(-560, 350), "popcorn view")
        yield from face(pt(-868, 390, 115))
        yield from frames(.2)
        yield from photo("popcorn-and-exit")
        for label, point in (
            ("BIO passage", pt(-600, 95)),
            ("BIO south-east aisle", pt(-370, 95)),
            ("BIO rear aisle", pt(-370, -160)),
        ):
            yield from reach(point, label)
        yield from face(pt(-878, -183, 130))
        yield from frames(.2)
        yield from photo("bio-salon")
        yield from room_sound("bio", True)
        for label, point in (
            ("BIO central aisle", pt(-600, -160)),
            ("BIO screen aisle", pt(-760, -160)),
            ("BIO south aisle", pt(-760, 95)),
            ("BIO return passage", pt(-600, 95)),
            ("hall after BIO", pt(-600, 330)),
        ):
            yield from reach(point, label)

        # 3. BILJARD room: passage, walk around billiard table, step up onto DJ podium behind decks, return to hall
        for label, point in (
            ("hall center", pt(0, 330)),
            ("BILJARD passage", pt(0, 80)),
            ("BILJARD west view", pt(-160, 80)),
        ):
            yield from reach(point, label)
        yield from face(pt(60, -250, 115))
        yield from frames(.2)
        yield from photo("biljard-and-dj")
        for label, point in (
            ("BILJARD north-west", pt(-160, -400)),
            ("DJ podium approach", pt(60, -400)),
            ("DJ podium entry", pt(60, -488)),
        ):
            yield from reach(point, label)
        podium_feet = yield from reach(pt(195, -488), "DJ podium top")
        if podium_feet.z < 15.0:
            raise RuntimeError(f"Expected pawn feet on the 20 cm DJ podium, got z={podium_feet.z:.2f} cm")
        result["djPodiumFeetZCm"] = round(podium_feet.z, 3)
        for label, point in (
            ("DJ podium exit", pt(60, -488)),
            ("BILJARD south of the DJ counter", pt(60, -340)),  # the straight line to the east side crosses the counter
            ("BILJARD east-north", pt(160, -340)),
            ("BILJARD east-south", pt(160, 80)),
            ("BILJARD return passage", pt(0, 80)),
            ("hall after BILJARD", pt(0, 330)),
        ):
            yield from reach(point, label)

        # 4. SPEL room: passage, central aisle past all four gaming stations, return to hall & exit door
        for label, point in (
            ("hall east", pt(600, 330)),
            ("SPEL passage", pt(600, 80)),
        ):
            yield from reach(point, label)
        yield from face(pt(600, -350, 125))
        yield from frames(.2)
        yield from photo("spel-gaming")
        for label, point in (
            ("SPEL north aisle", pt(600, -380)),
            ("SPEL return passage", pt(600, 80)),
            ("hall return east", pt(600, 330)),
            ("hall return center", pt(0, 330)),
            ("exit view", pt(0, 360)),
        ):
            yield from reach(point, label)
        yield from face(pt(0, 520, 145))
        yield from frames(.2)
        yield from photo("clubhouse-exit")
        yield from reach(u.Vector(*spec["arrived"]), "clubhouse exit")
        yield from face(exit_box.get_actor_location())
        yield from use(exit_box)
        verify_anchors()
        check_landing(spec["outside"], "exited")
        yield from room_sound("courtyard", False)
        if exitstate.get_editor_property("ChangeCount") != 1:
            raise RuntimeError("The real E press must call the interior interactable exactly once")
        yield from face(entrance.get_actor_location())
        yield from frames(.2)
        yield from photo("courtyard-return")

        # A portal remains usable through both toggle states.
        yield from use(entrance)
        verify_anchors()
        check_landing(spec["arrived"], "reentered")
        yield from face(exit_box.get_actor_location())
        yield from use(exit_box)
        verify_anchors()
        check_landing(spec["outside"], "reexited")
        if [a.get_editor_property("ChangeCount") for a in (entrystate, exitstate)] != [2, 2]:
            raise RuntimeError("Both ordinary interactables should record two independent uses")
        result["uses"] = {"entrance": 2, "exit": 2}
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_CLUBHOUSE_PIE_OK " + json.dumps(result))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
