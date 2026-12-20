"""#3013: PIE test of the home TVs' power LED, the TV remote's LED blink and the TV sounds; needs D3D12 (-WithRhi) for
the captures. Runs with -nosound: the sounds are checked through the controllers' counters (TvClicks, LastClickOn,
TvStatics, Presses), not AudioComponents.

The real remote is taken from the coffee table with E. A press aimed at no set blinks the remote's LED for 0.18 s and
counts one press but no TV sound; a second press inside REMOTE.cooldown is ignored. Then on each set (the living room,
Sovrum 1, Sovrum 3): the LED is red in standby; a click switches it on (a rising click, the LED white), a second click
changes programme (static), the power button switches it off (a falling click, the LED red again); each press blinks the
remote once and only the aimed set sounds. Captures: the living-room LED from close by in standby and on.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
DEST = PROJECT / "Saved/TvSignals3013"
DEST.mkdir(parents=True, exist_ok=True)
SETS = {"lounge": "tv:lounge", "bedroom1": "tv:bedroom1", "bedroom3": "tv:bedroom3"}
STAND = {"lounge": 175, "bedroom1": 150, "bedroom3": 110}
CLOSE = 70  # cm in front of the living-room screen for the LED captures
COOLDOWN = json.loads((REPO / "tools/unreal-engine/tv-contract.json").read_text(encoding="utf-8"))["remote"]["cooldown"]


def lin(hex_):
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return [channel(int(hex_[i:i + 2], 16)) for i in (0, 2, 4)]


RED, WHITE = lin("ff2a2a"), lin("f4f4f4")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "map": MAP, "checks": [], "views": []}
    deadline = time.monotonic() + 540
    isolation = save_isolation.isolate()

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("The TV signal PIE test timed out")
            yield

    def seconds(s):
        start = u.GameplayStatics.get_time_seconds(game)
        while u.GameplayStatics.get_time_seconds(game) < start + s:
            yield from frames(1)

    def press(key, down=2, after=2):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield from frames(down)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from frames(after)

    def capture(name, aim):
        target = DEST / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, pc)
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        viewport_capture.verify(target, expected)
        eye, rotation = camera.get_camera_location(), camera.get_camera_rotation()
        result["views"].append({"file": name, "eye": [eye.x, eye.y, eye.z], "aim": [aim.x, aim.y, aim.z],
                                "rotation": [rotation.pitch, rotation.yaw], "fov": camera.get_fov_angle()})

    def led(tv):
        """The LED's BaseColorFactor (the imported material's own red until the first refresh)."""
        face = tv.get_editor_property("Led")
        material = face.get_material(tv.get_editor_property("LedSlot"))
        if isinstance(material, u.MaterialInstanceDynamic):
            c = material.get_vector_parameter_value("BaseColorFactor")
            return [c.r, c.g, c.b]
        return "imported"

    def near(got, want):
        return got != "imported" and max(abs(a - b) for a, b in zip(got, want)) < 1e-3

    def counters(tv):
        return {k: tv.get_editor_property(k) for k in ("TvClicks", "TvStatics", "LastClickOn", "Powered", "LedLit")}

    def remote_glow():
        face = owner.get_editor_property("RemoteLed")
        material = face.get_material(owner.get_editor_property("RemoteLedSlot"))
        if not isinstance(material, u.MaterialInstanceDynamic):
            return 0.0
        return material.get_vector_parameter_value("EmissiveFactor").r

    try:
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        levels.editor_request_begin_play()
        pawn = hand = None
        while not hand or not hand.get_editor_property("HomeReady"):
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = next((c for c in pawn.get_components_by_class(u.ActorComponent)
                             if c.get_class().get_name() == "BPC_LundenHand_C"), None)
            yield from frames(1)
        pc = pawn.get_controller()
        camera = pc.player_camera_manager
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": 21.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        tvs = {}
        for name, tag in SETS.items():
            found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
            check(f"one {name} set", len(found) == 1, found=len(found))
            tvs[name] = found[0]
        owners = [n for n, tv in tvs.items() if tv.get_editor_property("OwnsRemote")]
        check("only the living-room controller owns the remote's LED", owners == ["lounge"], owners=owners)
        owner = tvs["lounge"]
        check("every set has its LED and sounds bound", all(
            tv.get_editor_property("Led") is not None and tv.get_editor_property("ClickOnSound") is not None
            and tv.get_editor_property("StaticSound") is not None for tv in tvs.values())
            and owner.get_editor_property("RemoteLed") is not None)
        check("every LED starts red", all(led(tv) == "imported" or near(led(tv), RED) for tv in tvs.values()),
              leds={n: led(tv) for n, tv in tvs.items()})

        # --- the living-room LED in standby, from close by -----------------------------------------------------------
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def go_to(name, distance):
            tv = tvs[name]
            panel = tv.get_editor_property("Screen")
            aim, extent = panel.get_owner().get_actor_bounds(False)
            housing = min((a for a in tv.get_editor_property("Parts") if a != panel.get_owner()),
                          key=lambda a: -a.get_actor_bounds(False)[1].z)
            back, _ = housing.get_actor_bounds(False)
            front = u.Vector(aim.x - back.x, aim.y - back.y, 0).normal()
            spot = aim + front * distance
            down = u.SystemLibrary.line_trace_single(game, u.Vector(spot.x, spot.y, aim.z + 40), u.Vector(spot.x, spot.y, aim.z - 400),
                                                     u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn, hand.get_editor_property("HeldActor")],
                                                     u.DrawDebugTrace.NONE, True)
            if isinstance(down, tuple):
                down = down[-1] if down[0] else None
            ground = down.to_tuple()[4].z if down else aim.z - 130
            pawn.set_actor_location(u.Vector(spot.x, spot.y, ground + half + 6), False, True)
            pawn.character_movement.stop_movement_immediately()
            return aim, extent

        def look(aim):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), aim))

        def led_aim():
            centre, extent = go_to("lounge", CLOSE)
            return u.Vector(centre.x, centre.y, centre.z - extent.z * 0.8)

        aim = led_aim()
        yield from frames(30)
        look(aim)
        yield from frames(10)
        yield from capture("unreal-lounge-led-standby", aim)

        # --- take the remote with E ------------------------------------------------------------------------------------
        remote_tag = str(owner.get_editor_property("RemoteTag"))
        box, = u.GameplayStatics.get_all_actors_with_tag(game, "carry:" + remote_tag)
        for position in ((365, 1000), (445, 1050), (365, 1135), (330, 1070)):
            pawn.set_actor_location(u.Vector(*position, half + 6), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(10)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), box.get_actor_location()))
            yield from frames(6)
            hand.call_method("Look")
            if hand.get_editor_property("HitActor") == box:
                yield from press("E", down=1, after=1)
                until = u.GameplayStatics.get_time_seconds(game) + 2.0
                while hand.get_editor_property("Held") < 0 and u.GameplayStatics.get_time_seconds(game) < until:
                    yield from frames(1)
                break
        else:
            raise RuntimeError("No hand trace hit the remote's grab box")
        held = hand.get_editor_property("HeldActor")
        check("ordinary E takes the remote", hand.get_editor_property("Held") >= 0 and held is not None
              and held.actor_has_tag(remote_tag))
        check("the remote's LED is dark while it rests", not owner.get_editor_property("RemoteLit") and remote_glow() < 1e-6)

        # --- a press at nothing: the remote blinks and clicks, no set sounds ---------------------------------------------
        yield from seconds(0.4)
        pc.set_control_rotation(u.Rotator(roll=0, pitch=85, yaw=0))  # at the ceiling
        yield from frames(4)
        before = {n: counters(tv) for n, tv in tvs.items()}
        presses = owner.get_editor_property("Presses")
        # (read in the frame the press lands: at PIE's offscreen frame rate a few frames can outlast the 0.18 s blink)
        u.SystemLibrary.execute_console_command(game, "Input.+key LeftMouseButton 1", pc)
        for _ in range(12):
            yield from frames(1)
            if owner.get_editor_property("Presses") != presses:
                break
        lit, glow, first = owner.get_editor_property("RemoteLit"), remote_glow(), owner.get_editor_property("Presses")
        blink = owner.get_editor_property("BlinkEnd") - owner.get_editor_property("LastPress")
        u.SystemLibrary.execute_console_command(game, "Input.-key LeftMouseButton", pc)
        yield from frames(1)
        # #3266: the second press is judged by when it was made against the first press's LastPress, not by the time
        # since `start` (at a fixed 20 fps the press could land inside the cooldown while `start` was 0.3 s back)
        first_at = owner.get_editor_property("LastPress")
        issued = u.GameplayStatics.get_time_seconds(game)
        yield from press("LeftMouseButton", down=2, after=1)
        after_quick = owner.get_editor_property("Presses")
        check("a press at nothing lights the remote's LED for 0.18 s", lit and glow > 2.0 and abs(blink - 0.18) < 1e-4,
              glow=glow, lit=lit, blink=blink, presses=first - presses,
              held=hand.get_editor_property("Held"), cursor=pc.get_editor_property("show_mouse_cursor"))
        gap = owner.get_editor_property("LastPress") - first_at
        if after_quick == presses + 1:
            check("a second press inside the cooldown is ignored", issued - first_at < COOLDOWN, made=issued - first_at)
        else:
            check("a second press outside the cooldown counts", after_quick == presses + 2 and gap >= COOLDOWN - 1e-4,
                  presses=after_quick - presses, gap=gap)
        # and a press clearly after the cooldown always counts
        counted = owner.get_editor_property("Presses")
        while u.GameplayStatics.get_time_seconds(game) < owner.get_editor_property("LastPress") + COOLDOWN + 0.05:
            yield from frames(1)
        yield from press("LeftMouseButton", down=2, after=1)
        check("a press after the cooldown counts", owner.get_editor_property("Presses") == counted + 1,
              presses=owner.get_editor_property("Presses") - counted)
        yield from seconds(0.3)
        check("the blink ends after 0.18 s", not owner.get_editor_property("RemoteLit") and remote_glow() < 1e-6,
              glow=remote_glow())
        check("a press at nothing sounds no set", {n: counters(tv) for n, tv in tvs.items()} == before,
              before=before, after={n: counters(tv) for n, tv in tvs.items()})

        # --- each set -----------------------------------------------------------------------------------------------------
        for name, tv in tvs.items():
            aim, _ = go_to(name, STAND[name])
            yield from frames(30)
            look(aim)
            yield from frames(8)
            yield from seconds(0.3)
            before = {n: counters(t) for n, t in tvs.items()}
            presses = owner.get_editor_property("Presses")
            yield from press("LeftMouseButton")
            now = counters(tv)
            check(f"{name}: a click switches it on with a rising click and a white LED", now["Powered"] and now["LedLit"]
                  and now["TvClicks"] == before[name]["TvClicks"] + 1 and now["LastClickOn"] and near(led(tv), WHITE)
                  and owner.get_editor_property("Presses") == presses + 1, now=now, led=led(tv))
            check(f"{name}: only the aimed set sounds", all(counters(t) == before[n] for n, t in tvs.items() if n != name))
            yield from seconds(0.4)
            yield from press("LeftMouseButton")
            now2 = counters(tv)
            check(f"{name}: a second click changes programme through static", now2["TvStatics"] == now["TvStatics"] + 1
                  and now2["TvClicks"] == now["TvClicks"] and owner.get_editor_property("Presses") == presses + 2, now=now2)
            yield from seconds(0.4)
            yield from press("RightMouseButton")
            now3 = counters(tv)
            check(f"{name}: the power button switches it off with a falling click and a red LED", not now3["Powered"]
                  and not now3["LedLit"] and now3["TvClicks"] == now2["TvClicks"] + 1 and not now3["LastClickOn"]
                  and near(led(tv), RED) and owner.get_editor_property("Presses") == presses + 3, now=now3, led=led(tv))
            check(f"{name}: the other sets stayed silent", all(counters(t) == before[n] for n, t in tvs.items() if n != name))

        # --- the living-room LED on, from close by ----------------------------------------------------------------------
        owner.call_method("Toggle")
        aim = led_aim()
        yield from frames(30)
        look(aim)
        yield from seconds(0.6)
        check("Toggle lights the LED white", near(led(owner), WHITE), led=led(owner))
        yield from capture("unreal-lounge-led-on", aim)
        # #3220: the remote aimed at the set shows no put-down ghost (src/main.js remoteAim); at the floor it does
        check("no ghost while the remote aims at the TV", hand.get_editor_property("Held") >= 0
              and not hand.get_editor_property("GhostOn"), ghost=hand.get_editor_property("GhostOn"))
        pc.set_control_rotation(u.Rotator(roll=0, pitch=-80, yaw=camera.get_camera_rotation().yaw))
        yield from frames(10)
        check("the ghost shows again at the floor", hand.get_editor_property("GhostOn"), ghost=hand.get_editor_property("GhostOn"))
        owner.call_method("Toggle")
        yield from frames(3)
        check("Toggle back gives the red LED", near(led(owner), RED), led=led(owner))
        u.log("LUNDEN_TV_SIGNALS_PIE_OK")
    finally:
        (DEST / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
