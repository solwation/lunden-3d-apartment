"""The bow and its arrows from the cushion box at the foot of Hus C's NW stair (#3065; src/bow.js, src/bowflight.js).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_bow.

PIE on L_Lunden, real input:
1. E on the box's shut lid opens it (a storage row of the l1007 interaction level); E on the bow takes it: drawn at
   BOW.heldScale, the Nerf target rises (`hitsTarget`).
2. The left mouse button held: the draw comes back to 1 over BOW.drawTime s with the nocked arrow on the string; let go,
   one arrow flies at BOW.speed[1] from BOW loose.ahead m in front of the eye, with the thwip; at the target's face from
   8 m it sticks in it, scores (Target.hit) and rides with the target.
   #2356: drawn, the bow comes BOW toEye m towards the eye (Bow.setString) and goes back where the hand held it on the loose.
3. A click without holding (under BOW.minDraw) looses nothing. #2356: a right click looses one arrow at BOW.tap (Bow.use),
   and a second within BOW tapGuard s looses nothing.
4. An arrow loosed into the open sky follows stepArrow (gravity, then the step) and is gone after BOW.flight s.
5. A half draw at a wall: the arrow sticks BOW.depth deep for BOW.stick s.
6. E at the open box puts the bow back at its own size.
Pictures under Saved/Bow3065 when rendering.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402
from pie_input import press_counted  # noqa: E402

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Bow3065"
P = json.loads((REPO / "tools/unreal-engine/nerf-params.json").read_text(encoding="utf-8"))
B = P["bow"]
measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
LID = next(r for r in measurements["interaction"]["storage"] if r["id"].startswith("furn_bow_box"))
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(480)


def xyz(v):
    return [round(v.x, 2), round(v.y, 2), round(v.z, 2)]


@u.AutomationScheduler.add_latent_command
def bow_test():
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed map is required")
    for sky in u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")):
        for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
            sky.set_editor_property(name, value)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 460
    result = {"engine": u.SystemLibrary.get_engine_version(), "lid": LID["id"], "play": [], "shots": {}}
    RESULTS.mkdir(parents=True, exist_ok=True)

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result, default=str)[:3000]}")
        yield

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def prop(name):
        return ctrl.get_editor_property(name)

    def tagged(tag):
        found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
        if len(found) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(found)}")
        return found[0]

    def photo(name):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        cam = player.player_camera_manager
        result["shots"][name] = {"size": list(viewport_capture.verify(target, requested)), "camera": {
            "location": xyz(cam.get_camera_location()), "rotation": [round(cam.get_camera_rotation().pitch, 3), round(cam.get_camera_rotation().yaw, 3)]}}

    def ground_under(x, y, top):
        hit = u.SystemLibrary.line_trace_single(game, u.Vector(x, y, top), u.Vector(x, y, top - 800), u.TraceTypeQuery.ECC_VISIBILITY, False,
                                               [pawn], u.DrawDebugTrace.NONE, True)
        hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
        parts = hit.to_tuple() if hit else None
        return parts[4].z if parts and parts[0] else top - 800

    def stand(feet, look_at):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(feet + u.Vector(0, 0, half + 3), False, True):
            raise RuntimeError(f"Could not stand at {xyz(feet)}")
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.5)
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), look_at))
        yield from frames(.3)

    def hold(seconds):
        u.SystemLibrary.execute_console_command(game, "Input.+key LeftMouseButton 1", player)
        yield from frames(seconds)

    def let_go(settle=.1):
        u.SystemLibrary.execute_console_command(game, "Input.-key LeftMouseButton", player)
        yield from frames(settle)

    def held():
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller") if game else []
            if pawn and ctrls and ctrls[0].get_editor_property("BowActor") and len(ctrls[0].get_editor_property("ALife")) == B["arrows"]:
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        player = pawn.get_controller()
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        while not hand.get_editor_property("HomeReady"):
            yield from wait("the hand's homes")
        bow = prop("BowActor")
        home = bow.get_actor_transform()
        nock = prop("NockActor")
        if not nock:
            raise RuntimeError("The spare arrow (the nocked one) must be found")
        result["bow"] = {"at": xyz(home.translation), "scale": round(bow.get_actor_scale3d().x, 3)}

        # 1. E on the lid opens it, E on the bow takes it
        lid_use = tagged("storage-use:" + LID["id"]).get_actor_location()
        box = tagged("interact:" + LID["id"])
        side = u.Vector(lid_use.x - home.translation.x, lid_use.y - home.translation.y, 0)
        out = u.Vector(-1, 0, 0)  # the box faces web -x (FURNITURE rot 90, its back to the retaining wall): Unreal -X
        feet = u.Vector(home.translation.x + out.x * 110, home.translation.y, ground_under(home.translation.x + out.x * 110, home.translation.y, home.translation.z + 150))
        yield from stand(feet, lid_use)
        yield from photo("box-shut")
        over = u.Vector(home.translation.x - 65, home.translation.y, feet.z)  # (just in front of the box: down into it)
        yield from press_counted(game, player)
        yield from frames(1.2)
        opened = box.get_editor_property("TargetOpen")
        result["play"].append({"step": "lid", "open": opened, "side": xyz(side)})
        if not opened:
            raise RuntimeError(f"E on the lid must open the box: {result['play'][-1]}")
        yield from stand(over, home.translation)
        yield from photo("box-open")
        yield from press_counted(game, player)
        yield from frames(1.0)
        if held() != bow:
            raise RuntimeError(f"E on the bow must take it: held {held()}, aimed {hand.get_editor_property('HitActor')}")
        scale = bow.get_actor_scale3d().x
        row = {"step": "take", "scale": round(scale, 3), "K": round(prop("K"), 3)}
        result["play"].append(row)
        if abs(scale - B["heldScale"]) > 1e-3 or prop("K") < 0.999:
            raise RuntimeError(f"Held, the bow is drawn at BOW.heldScale and the target rises: {row}")

        # 2. a full draw at the target's face from 8 m
        centre, normal = prop("FaceCentre"), prop("FaceNormal")
        spot = centre + normal * 800
        yield from stand(u.Vector(spot.x, spot.y, ground_under(spot.x, spot.y, centre.z + 300)), centre + u.Vector(0, 0, 12))
        yield from frames(.4)
        shots, hits, stuck, target_hits = prop("BowShots"), prop("TargetHits"), prop("ArrowsStuck"), prop("ArrowTargetHits")
        yield from photo("held")  # (#2356: relaxed, against "draw": the bow 4 cm nearer the eye)

        def in_view():  # the bow's place in the view (cm: ahead, right, up of the eye)
            cam = player.player_camera_manager
            d, r = bow.get_actor_location() - cam.get_camera_location(), cam.get_camera_rotation()
            return u.Vector(d.dot(r.get_forward_vector()), d.dot(r.get_right_vector()), d.dot(r.get_up_vector()))

        rel0 = in_view()
        yield from hold(B["drawTime"] + .4)
        drawing, draw = prop("Drawing"), prop("Draw")
        rel1 = in_view()
        on_string = (nock.get_actor_location() - bow.get_actor_location()).length()
        yield from photo("draw")
        strings = prop("StringActors")
        span = (strings[0].get_actor_location() - strings[1].get_actor_location()).length() if len(strings) == 2 else 0
        yield from let_go(.05)
        rel2 = in_view()
        eye_row = {"step": "towards the eye", "toEye": round(rel0.x - rel1.x, 3), "aside": round(math.hypot(rel1.y - rel0.y, rel1.z - rel0.z), 3),
                   "back": round((rel2 - rel0).length(), 3), "held": xyz(rel0), "drawn": xyz(rel1), "pushed": prop("DrawPushed")}
        result["play"].append(eye_row)
        if abs(eye_row["toEye"] - B["toEye"] * 100 * draw) > 0.15 or eye_row["aside"] > 0.05 or eye_row["back"] > 0.05:
            raise RuntimeError(f"Drawn, the bow must come BOW toEye towards the eye and go back on the loose: {eye_row}")
        row = {"step": "full draw", "drawing": drawing, "draw": round(draw, 3), "shots": prop("BowShots") - shots,
               "speed": round(prop("LastArrowSpeed"), 1), "loose": round(prop("LastLoose"), 3), "stringSpan": round(span, 1),
               "origin": xyz(prop("LastArrowOrigin")), "nockFromGrip": round(on_string, 1)}
        eye = player.player_camera_manager.get_camera_location()
        fwd = player.player_camera_manager.get_camera_rotation().get_forward_vector()
        want_origin = eye + fwd * (B["loose"]["ahead"] * 100) - u.Vector(0, 0, B["loose"]["down"] * 100)
        row["originError"] = round((prop("LastArrowOrigin") - want_origin).length(), 2)
        result["play"].append(row)
        if not drawing or draw < 0.999 or row["nockFromGrip"] > 60 or row["shots"] != 1 or abs(row["speed"] - B["speed"][1] * 100) > 1 or row["originError"] > 3:
            raise RuntimeError(f"A full draw must loose one arrow at BOW.speed[1]: {row}")
        end = elapsed() + 2.0
        while prop("ArrowsStuck") == stuck and elapsed() < end:
            yield from wait("the arrow in flight")
        row["stuck"] = prop("ArrowsStuck") - stuck
        row["targetHits"] = prop("ArrowTargetHits") - target_hits
        row["scored"] = prop("TargetHits") - hits
        row["points"] = prop("LastPoints")
        arrow = prop("Arrows")[(prop("ArrowNext") - 1) % B["arrows"]]
        row["rides"] = arrow.get_attach_parent_actor() == prop("TargetRoot")
        row["hit"] = xyz(prop("LastArrowHit"))
        if row["stuck"] != 1 or row["targetHits"] != 1 or row["scored"] != 1 or row["points"] <= 0 or not row["rides"]:
            raise RuntimeError(f"The arrow must stick in the target, score and ride with it: {row}")
        yield from frames(.3)
        # close up: the arrow in the face
        at = prop("LastArrowHit")
        near = at + normal * 180
        yield from stand(u.Vector(near.x, near.y, ground_under(near.x, near.y, at.z + 200)), at)
        yield from photo("target")

        # 3. a click without holding looses nothing
        shots, duds = prop("BowShots"), prop("BowDud")
        u.SystemLibrary.execute_console_command(game, "Input.+key LeftMouseButton 1", player)
        yield
        yield from let_go(.3)
        row = {"step": "click", "shots": prop("BowShots") - shots, "duds": prop("BowDud") - duds, "loose": round(prop("LastLoose"), 3)}
        result["play"].append(row)
        if row["shots"] or row["duds"] != 1 or row["loose"] >= B["minDraw"]:
            raise RuntimeError(f"A click without a draw must loose nothing: {row}")

        # 3b. #2356: a right click looses one at BOW.tap (Bow.use); a second within BOW tapGuard s looses nothing
        def right():
            u.SystemLibrary.execute_console_command(game, "Input.+key RightMouseButton 1", player)
            yield
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key RightMouseButton", player)
            yield from frames(.05)

        yield from frames(B["tapGuard"] + .1)
        shots, taps = prop("BowShots"), prop("BowTaps")
        yield from right()
        row = {"step": "right click", "shots": prop("BowShots") - shots, "taps": prop("BowTaps") - taps, "loose": round(prop("LastLoose"), 3),
               "speed": round(prop("LastArrowSpeed"), 1), "drawing": prop("Drawing")}
        yield from right()
        row["again"] = prop("BowShots") - shots - row["shots"]
        result["play"].append(row)
        want_speed = (B["speed"][0] + (B["speed"][1] - B["speed"][0]) * B["tap"]) * 100
        if row["shots"] != 1 or row["taps"] != 1 or abs(row["loose"] - B["tap"]) > 1e-3 or abs(row["speed"] - want_speed) > 1 \
                or row["drawing"] or row["again"]:
            raise RuntimeError(f"A right click must loose one arrow at BOW.tap, and not again within BOW tapGuard: {row}")
        yield from frames(1.5)  # (the tapped arrow lands before the sky shot reuses the pool)

        # 4. into the open sky: stepArrow, then gone after BOW.flight s
        start = pawn.get_actor_location() + u.Vector(0, 0, 4000)
        vel = u.Vector(0.8, 0, 0.6) * (B["speed"][1] * 100)
        ctrl.call_method("FireArrow", (start, vel))
        i = (prop("ArrowNext") - 1) % B["arrows"]
        yield from frames(1.0)
        t = B["flight"] - prop("ALife")[i]
        pos = prop("APos")[i]
        want = start + vel * t - u.Vector(0, 0, 0.5 * B["gravity"] * 100 * t * t)
        row = {"step": "sky", "t": round(t, 3), "at": xyz(pos), "want": xyz(want), "error": round((pos - want).length(), 1),
               "flying": prop("AFlying")[i]}
        result["play"].append(row)
        # (a semi-implicit step lies under the analytic arc by g dt t / 2; the web's 20 ms frames and ours alike)
        if not row["flying"] or abs(pos.x - want.x) > 2 or abs(pos.y - want.y) > 1 or not (-40 < pos.z - want.z <= 1):
            raise RuntimeError(f"An arrow in the sky must follow stepArrow: {row}")
        yield from frames(B["flight"] - t + .3)
        row["gone"] = prop("ALife")[i] <= 0 and not prop("AFlying")[i]
        if not row["gone"]:
            raise RuntimeError(f"An arrow must be gone after BOW.flight s: {row}")

        # 5. a half draw at a wall of Hus C (west of the box): it sticks BOW.depth deep
        yield from stand(feet, home.translation + u.Vector(-500, 0, 120))
        eye = player.player_camera_manager.get_camera_location()
        wall = None
        for yaw in range(0, 360, 15):
            ahead = u.Rotator(yaw=yaw, pitch=0, roll=0).get_forward_vector()
            hit = u.SystemLibrary.line_trace_single(game, eye, eye + ahead * 1500, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                   [pawn, bow], u.DrawDebugTrace.NONE, True)
            hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
            h = hit.to_tuple() if hit else None
            if h and h[0] and h[9] and 300 < (h[4] - eye).length() < 1500 and abs(h[7].z) < 0.3:
                wall = (yaw, h[4], h[9].get_actor_label())
                break
        if not wall:
            raise RuntimeError("No wall within 3-15 m of the box")
        player.set_control_rotation(u.Rotator(yaw=wall[0], pitch=2, roll=0))
        yield from frames(.3)
        stuck = prop("ArrowsStuck")
        yield from hold(B["drawTime"] * 0.5)
        yield from let_go(.05)
        k = prop("LastLoose")
        end = elapsed() + 2.0
        while prop("ArrowsStuck") == stuck and elapsed() < end:
            yield from wait("the half-drawn arrow")
        i = (prop("ArrowNext") - 1) % B["arrows"]
        arrow = prop("Arrows")[i]
        point = arrow.get_actor_location() + arrow.get_actor_rotation().get_right_vector() * (B["len"] * 100)
        row = {"step": "wall", "wall": [wall[0], xyz(wall[1]), wall[2]], "loose": round(k, 3), "speed": round(prop("LastArrowSpeed"), 1),
               "stuck": prop("ArrowsStuck") - stuck, "life": round(prop("ALife")[i], 2), "depth": round((point - prop("LastArrowHit")).length(), 2)}
        result["play"].append(row)
        want_speed = (B["speed"][0] + (B["speed"][1] - B["speed"][0]) * k) * 100
        if row["stuck"] != 1 or not (0.3 < k < 0.8) or abs(row["speed"] - want_speed) > 1 or row["life"] < B["stick"] - 2.5 \
                or abs(row["depth"] - B["depth"] * 100) > 1.5:
            raise RuntimeError(f"A half draw must stick BOW.depth deep for BOW.stick s: {row}")
        yield from photo("wall")

        # 6. back into the open box
        yield from stand(feet, home.translation)
        yield from press_counted(game, player)
        yield from frames(.8)
        row = {"step": "back", "held": str(held()), "at": xyz(bow.get_actor_location()), "scale": round(bow.get_actor_scale3d().x, 3)}
        result["play"].append(row)
        if held() is not None or (bow.get_actor_location() - home.translation).length() > 1 or abs(row["scale"] - 1) > 1e-3:
            raise RuntimeError(f"E at the open box must put the bow back at its own size: {row}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_BOW_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
