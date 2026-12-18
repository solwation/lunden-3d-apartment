"""#2687: PIE test of the three L1007 home TVs with the TV remote's ordinary input; needs D3D12 (-WithRhi) for captures.

The web's rules first (tv-contract.json): GlowAt and Colour give every sampled programme glow, Tune the web's next channel.
Then the real remote is taken from the coffee table with E and, for each set in turn (the living room, Sovrum 1, Sovrum 3),
a click switches the set on, a second click changes the programme through snow, and the right button switches it off
again: each time only the set the remote points at changes. Finally each set shows two fixed programmes for the capture
pairs (the web side: docs/verification/2687, captured with the same eye and aim).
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
DEST = PROJECT / "Saved/HomeTV2687"
DEST.mkdir(parents=True, exist_ok=True)
CONTRACT = json.loads((REPO / "tools/unreal-engine/tv-contract.json").read_text(encoding="utf-8"))
SETS = {"lounge": "tv:lounge", "bedroom1": "tv:bedroom1", "bedroom3": "tv:bedroom3"}
# where the player stands, cm out from the screen along its facing (Sovrum 3: clear of the bunk; Sovrum 1: on the bed)
STAND = {"lounge": 175, "bedroom1": 150, "bedroom3": 110}
SHOWS = {"lounge": ((2, 12.0), (6, 40.0)), "bedroom1": ((3, 8.5), (5, 20.0)), "bedroom3": ((4, 6.0), (0, 30.0))}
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
                raise RuntimeError("The home TV PIE test timed out")
            yield

    def seconds(s):
        start = u.GameplayStatics.get_time_seconds(game)
        while u.GameplayStatics.get_time_seconds(game) < start + s:
            yield from frames(1)

    def press(key, down=3, after=6):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield from frames(down)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from frames(after)

    def capture(name):
        target = DEST / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, pc)
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        viewport_capture.verify(target, expected)

    def state(tv):
        panel = tv.get_editor_property("Screen")
        return {"powered": tv.get_editor_property("Powered"), "channel": tv.get_editor_property("Channel"),
                "standby": panel.get_material(tv.get_editor_property("ScreenSlot")) == tv.get_editor_property("OffMaterial"),
                "lit": all(light.is_visible() for light in tv.get_editor_property("Lights"))}

    def everyone():
        return {name: state(tv) for name, tv in tvs.items()}

    def hit_under_crosshair(reach=900):
        eye = camera.get_camera_location()
        end = eye + camera.get_camera_rotation().get_forward_vector() * reach
        hit = u.SystemLibrary.line_trace_single(game, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, True,
                                                [pawn, hand.get_editor_property("HeldActor")], u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        return hit.to_tuple()[9] if hit else None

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
                                   "Hour": 13.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        tvs = {}
        for name, tag in SETS.items():
            found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
            check(f"one {name} set", len(found) == 1, found=len(found))
            tvs[name] = found[0]
            check(f"{name} has its canvas and Ambilight", len(found[0].get_editor_property("Lights")) == 3
                  and found[0].get_editor_property("Width") == next(t for t in CONTRACT["tvs"] if t["id"] == name)["px"][0])
        check("all sets start in standby", all(s["standby"] and not s["powered"] and not s["lit"] for s in everyone().values()),
              sets=everyone())

        # --- the web's rules ---------------------------------------------------------------------------------------
        probe = tvs["lounge"]
        worst = 0.0
        for sample in CONTRACT["glow"]["samples"]:
            hsl = probe.call_method("GlowAt", (sample["channel"], sample["t"]))
            colour = probe.call_method("Colour", (hsl,))
            got = [hsl.x, hsl.y, hsl.z, colour.r, colour.g, colour.b]
            want = sample["hsl"] + sample["srgb"]
            worst = max(worst, max(abs(a - b) for a, b in zip(got, want)))
        check("GlowAt and Colour match the web's glow samples", worst < 2e-3, worst=worst, samples=len(CONTRACT["glow"]["samples"]))
        wrong = []
        for fx in CONTRACT["tune"]["fixtures"]:
            probe.set_editor_property("Channel", fx["from"])
            probe.call_method("Tune", (False, 0, fx["r"], fx["t"]))
            now = u.GameplayStatics.get_time_seconds(game)
            snow = probe.get_editor_property("SnowEnd") - now
            if probe.get_editor_property("Channel") != fx["channel"] or abs(snow - fx["snow"]) > 0.05:
                wrong.append({**fx, "got": probe.get_editor_property("Channel"), "snowLeft": snow})
        check("Tune picks the web's next channel with its snow", not wrong, wrong=wrong)
        probe.set_editor_properties({"Channel": 0, "Powered": False})
        probe.call_method("RefreshScreen")
        check("standby restored after the rule checks", state(probe)["standby"])

        # --- take the remote with E --------------------------------------------------------------------------------
        remote_tag = str(probe.get_editor_property("RemoteTag"))
        box, = u.GameplayStatics.get_all_actors_with_tag(game, "carry:" + remote_tag)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        for position in ((365, 1000), (445, 1050), (365, 1135), (330, 1070)):
            pawn.set_actor_location(u.Vector(*position, half + 6), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(10)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), box.get_actor_location()))
            yield from frames(6)
            hand.call_method("Look")
            if hand.get_editor_property("HitActor") == box:
                # #3126: tap once. HeldActor can still name the remote after Release clears Held.
                yield from press("E", down=1, after=1)
                until = u.GameplayStatics.get_time_seconds(game) + 2.0
                while hand.get_editor_property("Held") < 0 and u.GameplayStatics.get_time_seconds(game) < until:
                    yield from frames(1)
                break
        else:
            raise RuntimeError("No hand trace hit the remote's grab box")
        index = hand.get_editor_property("Held")
        held = hand.get_editor_property("HeldActor")
        check("ordinary E takes the remote", index >= 0 and held is not None and held.actor_has_tag(remote_tag),
              index=index, held=held.get_name() if held else None, expected=remote_tag)

        # --- the remote on each set --------------------------------------------------------------------------------
        def go_to(name):
            tv = tvs[name]
            panel = tv.get_editor_property("Screen")
            aim, _ = panel.get_owner().get_actor_bounds(False)
            housing = min((a for a in tv.get_editor_property("Parts") if a != panel.get_owner()),
                          key=lambda a: -a.get_actor_bounds(False)[1].z)
            back, _ = housing.get_actor_bounds(False)
            front = u.Vector(aim.x - back.x, aim.y - back.y, 0).normal()
            spot = aim + front * STAND[name]
            down = u.SystemLibrary.line_trace_single(game, u.Vector(spot.x, spot.y, aim.z + 40), u.Vector(spot.x, spot.y, aim.z - 400),
                                                     u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn, hand.get_editor_property("HeldActor")],
                                                     u.DrawDebugTrace.NONE, True)
            if isinstance(down, tuple):
                down = down[-1] if down[0] else None
            ground = down.to_tuple()[4].z if down else aim.z - 130
            pawn.set_actor_location(u.Vector(spot.x, spot.y, ground + half + 6), False, True)
            pawn.character_movement.stop_movement_immediately()
            return aim

        def look(aim):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), aim))

        for name, tv in tvs.items():
            aim = go_to(name)
            yield from frames(30)
            look(aim)
            yield from frames(8)
            target = hit_under_crosshair()
            check(f"{name}: the remote points at the set", target in list(tv.get_editor_property("Parts")),
                  hit=target.get_name() if target else None)
            before = everyone()
            yield from press("LeftMouseButton")
            after = everyone()
            others = all(after[k] == before[k] for k in tvs if k != name)
            check(f"{name}: a click switches it on", after[name]["powered"] and not after[name]["standby"] and others
                  and hand.get_editor_property("Held") >= 0, before=before, after=after)
            first = after[name]["channel"]
            yield from seconds(0.6)
            check(f"{name}: the Ambilight follows the programme", state(tv)["lit"]
                  and max(tv.get_editor_property("Glow").r, tv.get_editor_property("Glow").g, tv.get_editor_property("Glow").b) > 0.02,
                  glow=str(tv.get_editor_property("Glow")))
            pressed = u.GameplayStatics.get_time_seconds(game)
            yield from press("LeftMouseButton")
            after = everyone()
            tuned = tv.get_editor_property("SnowEnd") - CONTRACT["tune"]["snowSeconds"]  # when the snow began
            check(f"{name}: a second click changes the programme through snow", after[name]["powered"]
                  and after[name]["channel"] != first and tuned >= pressed - 1e-3
                  and all(after[k] == before[k] for k in tvs if k != name), first=first, after=after)
            if name == "lounge":
                yield from capture("unreal-lounge-snow")
            yield from seconds(0.6)
            yield from capture(f"unreal-{name}-on")
            yield from press("RightMouseButton")
            after = everyone()
            check(f"{name}: the power button switches off the right screen", after[name]["standby"] and not after[name]["powered"]
                  and not after[name]["lit"] and all(after[k] == before[k] for k in tvs if k != name), after=after)
            yield from capture(f"unreal-{name}-off")
            check(f"{name}: the remote stays in the hand", hand.get_editor_property("Held") >= 0)

        # --- capture pairs -----------------------------------------------------------------------------------------
        for name, tv in tvs.items():
            aim = go_to(name)
            yield from frames(30)
            look(aim)
            yield from frames(8)
            tv.call_method("Toggle")
            for channel, join in SHOWS[name]:
                tv.call_method("Tune", (True, channel, 0.0, join))
                yield from seconds(0.8)
                fps = tv.get_editor_property("Fps")
                t = int(u.GameplayStatics.get_time_seconds(game) * fps) / fps + tv.get_editor_property("Shift")
                eye, rotation = camera.get_camera_location(), camera.get_camera_rotation()
                file = f"unreal-{name}-{CONTRACT['programmes'][channel]['name']}"
                yield from capture(file)
                result["views"].append({"set": name, "file": file, "channel": channel, "t": t, "eye": [eye.x, eye.y, eye.z],
                                        "aim": [aim.x, aim.y, aim.z], "rotation": [rotation.pitch, rotation.yaw],
                                        "fov": camera.get_fov_angle(), "glow": [tv.get_editor_property("Glow").r,
                                                                                 tv.get_editor_property("Glow").g,
                                                                                 tv.get_editor_property("Glow").b]})
            tv.call_method("Toggle")
            yield from frames(3)
            check(f"{name}: back in standby", state(tv)["standby"])
        u.log("LUNDEN_HOME_TV_PIE_OK")
    finally:
        (DEST / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
