"""#2751: Blinds.update's light in Play In Editor on the composed L_Lunden (BP_LundenBlindLight).

1. The player in Sovrum 3 with its blackout blind drawn: RoomDim eases towards BLINDS.dim.dark (not at once, within
   BLINDS.fade), the sky's fill light drops to (1 - RoomDim) of the open value (daycycle.js inDay), and
   WindowCovers0..3 carry every covering's Cover.
2. Sovrum 1 with its curtain drawn: the curtains' share on top of the open blind (cc / w).
3. Outside any covering room (the hall): RoomDim returns to 0.
4. The kitchen's white blind glows by day (BLINDS.glow.day x daylight) on its fabric's EmissiveFactor.
5. A restart (a second PIE session) restores the drawn covers into WindowCovers before any movement.

Stage as Content/Python/test_blind_light.py; run-tests.ps1 -Filter Editor.Python.Lunden.test_blind_light.
Writes Saved/Automation/blind-light-<id>/result.json; logs LUNDEN_BLIND_LIGHT_TEST_OK.
"""
import json
from pathlib import Path
import sys
import time
import uuid

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

u.AutomationScheduler.set_latent_command_timeout(600)
MAP = "/Game/Lunden/Maps/L_Lunden"
WEATHER = "/Game/Lunden/Lighting/MPC_LundenWeather"
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
LIGHT = M["interaction"]["windowCoveringLight"]
ROWS = {row["webId"]: row for row in M["interaction"]["windowCoverings"]}
IDS = [b["id"] for b in LIGHT["blinds"]] + [c["id"] for c in LIGHT["curtains"]]
OUTPUT = PROJECT / "Saved/Automation" / ("blind-light-" + uuid.uuid4().hex)
OUTPUT.mkdir(parents=True)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map(MAP):
    raise RuntimeError("The composed L_Lunden is required")
saved_slot = save_isolation.isolate()


def goal(room, covers):
    """Blinds.update's goal for the room index (0-based) and covers by web id."""
    w = cut = cc = 0.0
    for b in LIGHT["blinds"]:
        if b["room"] == room:
            w += b["width"]
            cut += b["width"] * covers[b["id"]] * (LIGHT["dim"]["dark"] if b["dark"] else LIGHT["dim"]["light"])
    g = cut / w if w else 0.0
    for c in LIGHT["curtains"]:
        if c["room"] == room:
            cc += covers[c["id"]] * c["daylightCut"] * c["glass"] / (w or 1)
    return 1 - (1 - g) * (1 - min(1.0, cc))


def room_index(name, level):
    return next(i for i, r in enumerate(LIGHT["rooms"]) if r["room"] == name and r["level"] == level)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "export": M.get("sourceCommit")}
    problems = []
    state = {}
    weather = u.load_asset(WEATHER)
    try:
        def session():
            levels.editor_request_begin_play()
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                game = editor.get_game_world()
                pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
                motion = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:window-covering:motion") if game else []
                light = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:blind-light") if game else []
                if pc and pc.get_controlled_pawn() and len(light) == 1 and len(motion) == len(IDS) and all(
                        m.get_editor_property("Restored") for m in motion):
                    state.update(game=game, pc=pc, light=light[0],
                                 motion={str(m.tags[1])[len("window-covering-"):]: m for m in motion})
                    return
                yield
            raise RuntimeError("PIE did not start the player, the blind light and the covering controllers")

        def tick(seconds, minimum=2):
            game = state["game"]
            end = u.GameplayStatics.get_time_seconds(game) + seconds
            limit = time.monotonic() + 120
            while minimum > 0 or u.GameplayStatics.get_time_seconds(game) < end:
                if time.monotonic() > limit:
                    raise RuntimeError("Timed out waiting for PIE time")
                yield
                minimum -= 1

        def scalar(name):
            return u.MaterialLibrary.get_scalar_parameter_value(state["game"], weather, name)

        def covers_mpc():
            out = []
            for i in range(4):
                c = u.MaterialLibrary.get_vector_parameter_value(state["game"], weather, f"WindowCovers{i}")
                out += [c.r, c.g, c.b, c.a]
            return out

        def stand(x, z, feet):
            pawn = state["pc"].get_controlled_pawn()
            pawn.set_actor_location(u.Vector(x * 100, z * 100, feet * 100 + 100), False, True)

        def set_covers(values):
            for ident in IDS:
                state["motion"][ident].call_method("SetPosition", (float(values.get(ident, 0.0)),))

        def fill():
            sky, = u.GameplayStatics.get_all_actors_with_tag(state["game"], "lunden:sky")
            comp = [c for c in sky.get_components_by_class(u.DirectionalLightComponent) if c.get_name() == "Fill"][0]
            return comp.intensity

        yield from session()
        sky, = u.GameplayStatics.get_all_actors_with_tag(state["game"], "lunden:sky")
        for prop, val in (("UseClock", False), ("TimeScale", 0.0), ("Year", 2026), ("Month", 11), ("Day", 15), ("Hour", 14.0),
                          ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0)):
            sky.set_editor_property(prop, val, u.PropertyAccessChangeNotifyMode.NEVER)
        floor1 = 3.25
        # 1. Sovrum 3, blackout blind
        set_covers({})
        stand(1.35, 2.5, floor1)
        yield from tick(2.0)
        open_fill = fill()
        open_dim = scalar("RoomDim")
        set_covers({"blind3": 1.0})
        t0 = u.GameplayStatics.get_time_seconds(state["game"])
        yield from tick(0.15, 2)
        early, early_dt = scalar("RoomDim"), u.GameplayStatics.get_time_seconds(state["game"]) - t0
        yield from tick(LIGHT["fade"] * 3, 2)
        want = goal(room_index("Sovrum 3", 1), {**{i: 0.0 for i in IDS}, "blind3": 1.0})
        drawn = {"room": state["light"].get_editor_property("Room"), "open": open_dim, "early": early, "earlySeconds": early_dt,
                 "dim": scalar("RoomDim"),
                 "want": want, "fillOpen": open_fill, "fillDrawn": fill(), "covers": covers_mpc()}
        result["sovrum3"] = drawn
        # the fade: at most min(1, 3 dt / fade) of the way per update, so well short of the goal within 0.15 s of game time
        # (an editor frame can be longer than that: then only an upper bound from the elapsed time is checked)
        eased = want * min(1.0, 3 * early_dt / LIGHT["fade"] + 0.13)
        if abs(drawn["dim"] - want) > 1e-3 or not 0 < early <= eased + 1e-3 or open_dim > 1e-3 \
                or abs(drawn["fillDrawn"] - open_fill * (1 - drawn["dim"])) > 1e-3 * max(1.0, open_fill) \
                or abs(drawn["covers"][IDS.index("blind3")] - 1.0) > 1e-6:
            problems.append(f"Sovrum 3: {drawn}")
        # 2. Sovrum 1, curtain over an open blackout blind
        set_covers({"curtain0": 1.0})
        stand(4.1, 2.5, floor1)
        yield from tick(LIGHT["fade"] * 3, 2)
        want = goal(room_index("Sovrum 1", 1), {**{i: 0.0 for i in IDS}, "curtain0": 1.0})
        result["sovrum1"] = {"room": state["light"].get_editor_property("Room"), "dim": scalar("RoomDim"), "want": want}
        if abs(result["sovrum1"]["dim"] - want) > 1e-3:
            problems.append(f"Sovrum 1: {result['sovrum1']}")
        # 3. the upper hall (no covering room)
        stand(3.0, 6.3, floor1)
        yield from tick(LIGHT["fade"] * 3, 2)
        result["hall"] = {"room": state["light"].get_editor_property("Room"), "dim": scalar("RoomDim")}
        if result["hall"]["room"] != 0 or result["hall"]["dim"] > 1e-3:
            problems.append(f"hall: {result['hall']}")
        # 4. the kitchen's white blind glows by day
        part = ROWS["blind0"]["parts"][0]
        fabric = [a for key in ("original", "alternate") for a in u.GameplayStatics.get_all_actors_with_tag(state["game"], part[key])
                  if isinstance(a, u.StaticMeshActor) and not a.get_editor_property("hidden")]
        material = fabric[0].static_mesh_component.get_material(0) if fabric else None
        glow = material.get_vector_parameter_value("EmissiveFactor") if isinstance(material, u.MaterialInstanceDynamic) else None
        daylight = max(0.0, scalar("Daylight"))
        day = daylight * (1 - 0.5 * scalar("Overcast"))
        result["glow"] = {"emissive": [glow.r, glow.g, glow.b] if glow else None, "daylight": daylight,
                          "expectedRedAtLeast": LIGHT["colors"]["day"][0] * 22.6 * LIGHT["glow"]["day"] * day}
        if not glow or glow.r < result["glow"]["expectedRedAtLeast"] - 1e-3 or day <= 0:
            problems.append(f"glow: {result['glow']}")
        # leave Sovrum 3's blind drawn for the restart
        set_covers({"blind3": 1.0})
        for ident in IDS:
            state["motion"][ident].call_method("SavePosition")
        yield from tick(0.2)
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield
        # 5. restart: the restored cover reaches the window material's covers at once
        yield from session()
        yield from tick(0.3)
        result["restart"] = {"covers": covers_mpc(), "t": state["motion"]["blind3"].get_editor_property("T")}
        if abs(result["restart"]["covers"][IDS.index("blind3")] - 1.0) > 1e-6:
            problems.append(f"restart: {result['restart']}")
        result["problems"] = problems
        (OUTPUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if problems:
            raise RuntimeError(f"{len(problems)} problems, see {OUTPUT / 'result.json'}: {problems[:4]}")
        u.log(f"LUNDEN_BLIND_LIGHT_TEST_OK {OUTPUT}")
    finally:
        if problems or "restart" not in result:
            (OUTPUT / "result.json").write_text(json.dumps({**result, "problems": problems}, indent=2, default=str) + "\n",
                                                encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
