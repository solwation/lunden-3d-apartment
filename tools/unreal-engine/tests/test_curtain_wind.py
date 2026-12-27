"""#2752: the L1007 curtains billow in an open window's draught (src/curtainwind.js), in Play In Editor on L_Lunden.

1. Six BP_LundenCurtainDraught controllers (one per curtain); every panel wears a cloth instance on
   M_LundenCurtainWind (World Position Offset) and carries its rail, drop and room direction as custom primitive data;
   with every window and exterior door closed every curtain's openness (slot 0) is 0: a still curtain.
2. Opening Sovrum 1's window (window_l1_x385_z7, OpenDoor) eases only Sovrum 1's curtain to 1 within the sash's time,
   at the web's linear Openable rate; closing it brings it back to 0.
3. Pictures of the drawn Sovrum 1 curtain from the side (tests/curtain-wind-views.json, paired with the web): window
   closed at two moments and open at two moments, with the web's hem offset at those moments (curtain_wind.sway from
   the game time, MPC_LundenWeather WindX/Y and the openness).

Stage as Content/Python/test_curtain_wind.py; run-tests.ps1 -Filter Editor.Python.Lunden.test_curtain_wind with a GPU and
-RenderOffScreen. Writes Saved/Automation/curtain-wind-<id>/result.json and PNGs; logs LUNDEN_CURTAIN_WIND_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time
import uuid

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
TESTS = REPO / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
import save_isolation  # noqa: E402
import player_view  # noqa: E402
import viewport_capture  # noqa: E402
import curtain_wind  # noqa: E402

u.AutomationScheduler.set_latent_command_timeout(900)
MAP = "/Game/Lunden/Maps/L_Lunden"
P = curtain_wind.params()
CURTAINS = {c["id"]: c for c in P["curtains"]}
VIEWS = json.loads((TESTS / "curtain-wind-views.json").read_text(encoding="utf-8"))
OUTPUT = PROJECT / "Saved/Automation" / ("curtain-wind-" + uuid.uuid4().hex)
OUTPUT.mkdir(parents=True)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map(MAP):
    raise RuntimeError("The composed L_Lunden is required")
template = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.CameraActor, u.Vector(0, 0, 100))
template.root_component.set_mobility(u.ComponentMobility.MOVABLE)
template.tags = [u.Name("curtain-wind-camera")]
player_view.keep_horizontal(template.camera_component)
saved_slot = save_isolation.isolate()


def data(comp):
    """The panel's saved custom primitive data defaults (rail, drop, room direction)."""
    return list(comp.get_editor_property("custom_primitive_data").get_editor_property("data"))


def live(comp):
    """The running custom primitive data (slot 0, the openness), when Python can read it; else None."""
    try:
        return list(comp.get_editor_property("custom_primitive_data_internal").get_editor_property("data"))
    except Exception:
        return None


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "curtains": {}, "shots": {}}
    problems = []
    state = {}
    try:
        def session():
            levels.editor_request_begin_play()
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                game = editor.get_game_world()
                pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
                drivers = u.GameplayStatics.get_all_actors_with_tag(game, curtain_wind.TAG) if game else []
                motion = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:window-covering:motion") if game else []
                if pc and pc.get_controlled_pawn() and len(drivers) == len(CURTAINS) and motion and all(
                        m.get_editor_property("Restored") for m in motion):
                    state.update(game=game, pc=pc, drivers={str(d.tags[1]).split(":", 1)[1]: d for d in drivers},
                                 motion={str(m.tags[1]): m for m in motion})
                    return
                yield
            raise RuntimeError(f"PIE did not start the player and the {len(CURTAINS)} curtain draughts")

        def tick(seconds, minimum=2):
            game = state["game"]
            end = u.GameplayStatics.get_time_seconds(game) + seconds
            limit = time.monotonic() + 120
            while minimum > 0 or u.GameplayStatics.get_time_seconds(game) < end:
                if time.monotonic() > limit:
                    raise RuntimeError("Timed out waiting for PIE time")
                yield
                minimum -= 1

        def opens():
            out = {}
            for ident, d in state["drivers"].items():
                panels = d.get_editor_property("Panels")
                slots = [live(p.static_mesh_component) for p in panels]
                out[ident] = {"open": round(d.get_editor_property("Open"), 4), "applied": round(d.get_editor_property("Applied"), 4),
                              "slot0": [round(x[0], 4) for x in slots if x]}
            return out

        def expect(label, wanted):
            now = opens()
            result.setdefault("states", {})[label] = now
            for ident, v in now.items():
                want = wanted.get(ident, 0.0)
                if (abs(v["open"] - want) > 1e-3 or abs(v["applied"] - want) > 1e-3
                        or any(abs(s - want) > 1e-3 for s in v["slot0"])):
                    problems.append(f"{label}: {ident} open {v}, expected {want}")

        yield from session()
        game, pc, drivers = state["game"], state["pc"], state["drivers"]
        # 1. the build: material, primitive data and the closed state
        for ident, d in drivers.items():
            spec = CURTAINS[ident]
            panels = d.get_editor_property("Panels")
            openings = [str(o.tags[0]) for o in d.get_editor_property("Openings")]
            row = {"panels": len(panels), "openings": openings, "rate": d.get_editor_property("Rate")}
            if openings != ["interact:" + i for i in spec["openings"]]:
                problems.append(f"{ident}: openings {openings}, web {spec['openings']}")
            for p in panels:
                comp = p.static_mesh_component
                base = comp.get_material(0).get_base_material().get_path_name()
                slots = data(comp)
                want = [spec["railY"] * 100, spec["drop"] * 100, float(spec["room"])]
                if not base.startswith(curtain_wind.MASTER + "."):
                    problems.append(f"{ident} {p.get_actor_label()}: master {base}")
                if len(slots) < 4 or max(abs(a - b) for a, b in zip(slots[1:4], want)) > 1e-3:
                    problems.append(f"{ident} {p.get_actor_label()}: primitive data {slots}, want {want}")
                row.setdefault("bounds", []).append(comp.get_editor_property("bounds_scale"))
            result["curtains"][ident] = row
        expect("closed", {})
        # 2. Sovrum 1's window eases its own curtain open and back
        view = VIEWS["views"][0]
        window, = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + view["window"])
        seconds = window.get_editor_property("Seconds")
        window.call_method("OpenDoor")
        yield from tick(seconds * 0.4, 1)
        mid = drivers[view["curtain"]].get_editor_property("Open")
        result["midway"] = {"open": mid, "after": seconds * 0.4}
        if not 0.05 < mid < 0.95:
            problems.append(f"{view['curtain']} at {mid} after 0.4 of the sash's {seconds} s (not eased)")
        yield from tick(seconds + 0.2)
        expect("window open", {view["curtain"]: 1.0})
        window.call_method("CloseDoor")
        yield from tick(seconds + 0.2)
        expect("window closed again", {})
        # 3. pictures from the paired web view
        camera, = u.GameplayStatics.get_all_actors_with_tag(game, "curtain-wind-camera")
        pc.set_view_target_with_blend(camera, 0)
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        for prop, val in (("UseClock", False), ("TimeScale", 0.0), ("Year", VIEWS["date"]["year"]),
                          ("Month", VIEWS["date"]["month"]), ("Day", VIEWS["date"]["day"]), ("Hour", float(VIEWS["hour"])),
                          ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0)):
            sky.set_editor_property(prop, val, u.PropertyAccessChangeNotifyMode.NEVER)
        sky.call_method("UpdateSky")
        aspect = VIEWS["viewport"]["width"] / VIEWS["viewport"]["height"]
        hfov = math.degrees(2 * math.atan(math.tan(math.radians(VIEWS["verticalFovDeg"] / 2)) * aspect))
        camera.camera_component.set_field_of_view(hfov)
        camera.camera_component.set_editor_property("constrain_aspect_ratio", True)
        camera.camera_component.set_editor_property("aspect_ratio", aspect)
        eye = u.Vector(view["x"] * 100, view["z"] * 100, (view["feetY"] + VIEWS["standingEyeHeightM"]) * 100)
        camera.set_actor_location_and_rotation(eye, u.Rotator(roll=0, pitch=view["pitchDeg"], yaw=-90 - view["yawDeg"]), False, True)
        state["motion"][view["covering"]].call_method("SetPosition", (1.0,))
        mpc = u.load_asset(curtain_wind.WEATHER)
        spec = CURTAINS[view["curtain"]]
        driver = drivers[view["curtain"]]
        for opened in (False, True):
            window.call_method("OpenDoor" if opened else "CloseDoor")
            yield from tick(seconds + 0.5, 12)
            for k in range(2):
                name = f"{view['id']}-{'open' if opened else 'closed'}-{k}"
                wind = [u.MaterialLibrary.get_scalar_parameter_value(game, mpc, n) for n in ("WindX", "WindY")]
                t = u.GameplayStatics.get_time_seconds(game)
                o = driver.get_editor_property("Open")
                s = curtain_wind.strength(P["wind"], P["power"], o, math.hypot(*wind))
                hem = [curtain_wind.sway(P["wind"], t, s, 1.0, x, spec["drop"])[0] * 100 for x in view["hemX"]]
                size = viewport_capture.request(game, OUTPUT / (name + ".png"), pc)
                yield from tick(0.3, 6)
                result["shots"][name] = {"time": t, "open": o, "wind": wind, "strength": s,
                                         "hemOffsetCm": [round(h, 2) for h in hem], "hemX": view["hemX"],
                                         "png": viewport_capture.verify(OUTPUT / (name + ".png"), size)}
                yield from tick(0.7, 6)
        window.call_method("CloseDoor")
        result["problems"] = problems
        (OUTPUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        if problems:
            raise RuntimeError(f"{len(problems)} problems, see {OUTPUT / 'result.json'}: {problems[:6]}")
        u.log(f"LUNDEN_CURTAIN_WIND_TEST_OK {OUTPUT}")
    finally:
        if problems or "problems" not in result:
            (OUTPUT / "result.json").write_text(json.dumps({**result, "problems": problems}, indent=2, default=str) + "\n",
                                                encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
