"""Use the clubhouse's disco light and chairs with ordinary controls, then leave by the exit (#2676).

PIE on L_Lunden: real E through the playhouse; E on the wall switch by the door turns the disco light off (BILJARD's
ceiling lamp and diffuser at their normal level, a dull ball) and E on the ball turns it on again (lamp x lampScale.on,
a shining ball), as src/playroom.js toggleDisco; E sits down on a BIO chair and on a computer chair (rest spots from
interaction.clubhouseUse, appended to BPC_LundenRest at play) and E gets up where the player stood; finally ordinary
W and E reach the exit and land outside. Pictures under Saved/Clubhouse2676 when rendering.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Clubhouse2676"
REST = u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C")
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(300)
SEATS = ("clubhouse:biostol 7", "clubhouse:datorstolen · Dator · Turkos")


def xyz(vector):
    return [round(vector.x, 3), round(vector.y, 3), round(vector.z, 3)]


@u.AutomationScheduler.add_latent_command
def clubhouse_use():
    everything = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    measured, use_move = everything["interaction"], float(everything["spawn"]["rest"]["move"])
    spec, use_spec = measured["clubhouse"], measured["clubhouseUse"]
    if not u.EditorLoadingAndSavingUtils.load_map(WORLD):
        raise RuntimeError("The composed map is required")
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 280
    result = {"engine": u.SystemLibrary.get_engine_version(), "walk": [], "shots": {}, "disco": [], "seats": []}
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
        press("E")
        yield
        release("E")
        yield from frames(.26)

    def verify_anchors():
        for key, proxy in (("entrance", entrance), ("exit", exit_box)):
            centre = u.Vector(*spec[key]["center"])
            if (proxy.get_actor_location() - centre).length() > 0.1:
                raise RuntimeError(f"Ordinary E moved the {key} trigger from {xyz(centre)} to {xyz(proxy.get_actor_location())}")

    def reach(target, label):
        start = feet()
        first = elapsed()
        flat = u.Vector(target.x, target.y, 0)
        # #3206: at a low PIE frame rate one frame carries the pawn 40-80 cm and it slides on after W is released, so
        # W is released early by the last frame's travel plus the braking distance, and a settled pawn still more than
        # 45 cm off walks again (towards the point, forwards or back) within the same 10 s.
        brake = max(float(pawn.character_movement.get_editor_property("braking_deceleration_walking")), 1.0)
        while True:
            try:
                press("W")
                last = feet()
                while True:
                    here = feet()
                    delta = flat - u.Vector(here.x, here.y, 0)
                    step = u.Vector(here.x - last.x, here.y - last.y, 0).length()
                    v = pawn.get_velocity()
                    speed = u.Vector(v.x, v.y, 0).length()
                    if delta.length() <= 22 + step + speed * speed / (2 * brake):
                        break
                    player.set_control_rotation(u.MathLibrary.find_look_at_rotation(u.Vector(), delta))
                    if elapsed() - first > 10:
                        raise RuntimeError(f"Ordinary W could not reach {label}: {xyz(here)} → {xyz(target)}")
                    last = here
                    yield from wait(label)
            finally:
                release("W")
            yield from frames(.22)
            end = feet()
            if u.Vector(end.x - flat.x, end.y - flat.y, 0).length() <= 45:
                break
            if elapsed() - first >= 10:
                raise RuntimeError(f"The pawn did not stay within the walking waypoint {label}: {xyz(end)}")
        result["walk"].append({"waypoint": label, "fromCm": xyz(start), "toCm": xyz(end)})
        return end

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

    def disco_state(label):
        lamp = receiver.get_editor_property("Lamp").get_component_by_class(u.PointLightComponent)
        state = {"step": label, "on": receiver.get_editor_property("DiscoOn"), "toggles": receiver.get_editor_property("Toggles"),
                 "lampLumens": round(lamp.get_editor_property("intensity"), 3),
                 "ball": receiver.get_editor_property("Ball").static_mesh_component.get_material(0).get_name(),
                 "panel": receiver.get_editor_property("Panel").static_mesh_component.get_material(0).get_name()}
        base, scale = receiver.get_editor_property("LampLumens"), receiver.get_editor_property("LampScaleOn")
        want = {"lampLumens": round(base * (scale if state["on"] else 1), 3),
                "ball": receiver.get_editor_property("BallOn" if state["on"] else "BallOff").get_name(),
                "panel": receiver.get_editor_property("PanelDim" if state["on"] else "PanelNormal").get_name()}
        spots = receiver.get_editor_property("Spots")  # #2988: the disco light spots shine only with the disco on
        if spots:
            state["spotsShown"] = not spots.get_editor_property("hidden")
            want["spotsShown"] = state["on"]
        for key, value in want.items():
            if (abs(state[key] - value) > 0.01) if key == "lampLumens" else state[key] != value:
                raise RuntimeError(f"Disco {label}: {key} is {state[key]}, expected {value}")
        result["disco"].append(state)
        return state

    def sit(item, approach, label):
        index = items.index(item)
        yield from reach(approach, label + " approach")
        entry = pawn.get_actor_location()
        yield from face(u.Vector(*rest.get_editor_property("SpotAim")[index].to_tuple()))
        chosen = rest.call_method("PickSpot")
        chosen = chosen[0] if isinstance(chosen, tuple) else chosen
        if chosen != index:
            raise RuntimeError(f"PickSpot chose {chosen} instead of {item} ({index}) from {xyz(entry)}")
        yield from use()
        yield from frames(use_move + .3)
        if rest.get_editor_property("Spot") != index:
            raise RuntimeError(f"E did not sit down on {item}: Spot {rest.get_editor_property('Spot')}")
        seated, _ = pawn.get_actor_eyes_view_point()
        eye = rest.get_editor_property("SpotEye")[index]
        if (seated - eye).length() > 15:
            raise RuntimeError(f"The seated eye {xyz(seated)} is not at {item}'s eye {xyz(eye)}")
        yield from photo("seated-" + label)
        yield from use()
        yield from frames(1.2)
        after = pawn.get_actor_location()
        if rest.get_editor_property("Spot") != -1 or not pawn.get_actor_enable_collision():
            raise RuntimeError(f"E did not get up from {item}")
        if not pawn.character_movement.is_moving_on_ground():
            raise RuntimeError(f"Not walking after getting up from {item}: {pawn.character_movement.movement_mode}")
        gap = (after - entry).length()
        if gap > 5:
            raise RuntimeError(f"Got up from {item} at {xyz(after)}, {gap:.1f} cm from where the player stood")
        result["seats"].append({"item": item, "index": index, "entryCm": xyz(entry), "seatedEyeCm": xyz(seated),
                                "spotEyeCm": xyz(eye), "standCm": xyz(after), "gapCm": round(gap, 3)})

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            receivers = tagged("clubhouse-use:receiver") if game else []
            if pawn and len(tagged("clubhouse:portal")) == 2 and receivers and \
                    receivers[0].get_editor_property("InjectedPawn") == pawn:
                break
            yield from wait("starting normal PIE and the clubhouse seats")
        receiver, = receivers
        player = pawn.get_controller()
        rest = pawn.get_component_by_class(REST)
        items = list(rest.get_editor_property("SpotItem"))
        for item in SEATS:
            if items.count(item) != 1:
                raise RuntimeError(f"{item} must be one of the player's rest spots, found {items.count(item)}")
        if sum(i.startswith("clubhouse:") for i in items) != len(use_spec["seats"]):
            raise RuntimeError("Every exported clubhouse seat must be appended exactly once")
        picks = {p.get_attach_parent_actor().get_editor_property("Id"): p for p in tagged("clubhouse-use:pick")}
        switch, ball = picks[use_spec["disco"]["picks"][0]["id"]], picks[use_spec["disco"]["picks"][1]["id"]]
        entrance, = tagged("clubhouse:pick:entrance")
        exit_box, = tagged("clubhouse:pick:exit")
        if not disco_state("start")["on"]:
            raise RuntimeError("The disco light starts on, as on the web")

        outside = u.Vector(*spec["outside"])
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(outside + u.Vector(0, 0, half + 20), False, True):
            raise RuntimeError("Could not place the fixture in front of the ordinary courtyard playhouse")
        yield from frames(.45)
        yield from face(entrance.get_actor_location())
        yield from use(entrance)
        check_landing(spec["arrived"], "entered")

        floor = next(row for row in spec["boxes"] if row["role"] == "floor")
        centre = (u.Vector(*floor["min"]) + u.Vector(*floor["max"])) / 2
        centre.z = 0
        pt = lambda dx, dy, dz=0: centre + u.Vector(dx, dy, dz)
        biljard_view = pt(60, -250, 115)

        # 1. BILJARD with the disco on (the web's start)
        for label, point in (("hall centre", pt(0, 330)), ("BILJARD passage", pt(0, 80)), ("BILJARD west view", pt(-160, 80))):
            yield from reach(point, label)
        yield from face(biljard_view)
        yield from frames(.3)
        yield from photo("biljard-disco-on")

        # 2. The wall switch by the door: off
        for label, point in (("BILJARD passage back", pt(0, 80)), ("hall centre back", pt(0, 330)), ("switch", pt(90, 430))):
            yield from reach(point, label)
        yield from face(switch.get_actor_location())
        yield from use(switch)
        if disco_state("switch off")["on"]:
            raise RuntimeError("E on the wall switch must switch the disco light off")
        for label, point in (("hall centre again", pt(0, 330)), ("BILJARD passage again", pt(0, 80)), ("BILJARD west view again", pt(-160, 80))):
            yield from reach(point, label)
        yield from face(biljard_view)
        yield from frames(.3)
        yield from photo("biljard-disco-off")

        # 3. The ball itself: on again
        for label, point in (("BILJARD passage east", pt(0, 80)), ("BILJARD east", pt(160, 80)), ("under the ball", pt(160, -340))):
            yield from reach(point, label)
        yield from face(ball.get_actor_location())
        yield from use(ball)
        if not disco_state("ball on")["on"]:
            raise RuntimeError("E on the disco ball must switch the light on again")

        # 4. A BIO chair
        for label, point in (("BILJARD east back", pt(160, 80)), ("BILJARD passage out", pt(0, 80)), ("hall to BIO", pt(0, 330)),
                             ("hall west", pt(-600, 330)), ("BIO passage", pt(-600, 95)), ("BIO south-east aisle", pt(-370, 95))):
            yield from reach(point, label)
        yield from sit(SEATS[0], pt(-370, -80), "bio")

        # 5. A computer chair in SPEL
        for label, point in (("BIO aisle back", pt(-370, 95)), ("BIO passage back", pt(-600, 95)), ("hall west back", pt(-600, 330)),
                             ("hall to SPEL", pt(0, 330)), ("hall east", pt(600, 330)), ("SPEL passage", pt(600, 80))):
            yield from reach(point, label)
        yield from sit(SEATS[1], pt(600, -30), "spel")

        # 6. The exit stays reachable with ordinary W and E
        for label, point in (("SPEL passage out", pt(600, 80)), ("hall east out", pt(600, 330)), ("hall centre out", pt(0, 330)),
                             ("exit", u.Vector(*spec["arrived"]))):
            yield from reach(point, label)
        yield from face(exit_box.get_actor_location())
        yield from use(exit_box)
        check_landing(spec["outside"], "exited")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_CLUBHOUSE_USE_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
