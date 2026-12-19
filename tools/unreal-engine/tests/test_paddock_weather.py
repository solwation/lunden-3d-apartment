"""#2660: the paddock ponies on the shared clock, in rain and in winter (PIE on L_Lunden, BP_LundenPaddockPony).

1. Dry summer day, the sky's clock running: each pony stands where its baked day is at the sky's hour (the cursor is
   Hour x 3600 x Rate, wrapped), and its hay is the day's amount there; so does a client that reconnects later (the sky's
   hour jumps to the room time it reads back). No rug, no winter decor.
2. Rain (the sky's Rain 1): the web's RainWatch starts a shower, at least one pony seeks cover and walks along the route
   grid (every recorded place on clear cells: inside the fence, off the trunks, the shelter walls and the trough) to a
   sheltered place, where it stands; two ponies never take places within PADDOCK.pony.gap. Dry again: after
   PADDOCK.rain.dry s it walks out and rejoins its day.
3. Winter (snow lying, BP_LundenRealWeather ForceCover 1): both ponies walk into their stalls under the shelter roof and
   stand facing out; the rugs hang on them and the shelter's straw, garland and bulbs show.
Pictures (with an RHI) of dry, rain and winter from fixed places by the shelter, and the measurements, in
Saved/PaddockWeather2660.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
WEATHER = "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C"
VEGETATION = "/Game/Lunden/Seasons/MPC_LundenVegetation.MPC_LundenVegetation"
RESULTS = PROJECT / "Saved/PaddockWeather2660"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
PATROL, COVER, IN_COVER, BACK = range(4)
FAST = 4.0  # time dilation while the ponies walk (their walk, the rain watch and the sky's clock all run on it)
u.AutomationScheduler.set_latent_command_timeout(1500)


def xyz(p):
    return [round(p.x, 1), round(p.y, 1), round(p.z, 1)]


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


@u.AutomationScheduler.add_latent_command
def paddock_weather():
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["site"]["paddockPonies"]
    weather, shelter = spec["weather"], measurements["site"]["paddock"]["shelter"]
    grid = weather["grid"]
    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not world:
        raise RuntimeError("Could not load the normal player map")
    sky = one(world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13.0,
                               "TimeScale": 1.0, "Rain": 0, "Snow": 0, "Wet": 0})
    saved = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "rain": weather["rain"], "gapCm": weather["gapCm"],
              "grid": {k: grid[k] for k in ("cellCm", "nx", "ny", "clearCells", "mostLegs")}, "checks": {}, "shots": {}}
    until = time.monotonic() + 1400

    def wait(reason="the paddock weather test"):
        if time.monotonic() > until:
            raise RuntimeError("Timed out in " + reason)
        yield

    def check(name, ok, detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        u.log(f"LUNDEN_PADDOCK_WEATHER {name} {json.dumps(result['checks'][name])}")
        if not ok:
            raise RuntimeError(f"{name}: {detail}")

    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and pawn.get_controller():
                break
            yield from wait("starting the game")
        front = shelter["unreal"]
        pawn.set_actor_location(u.Vector(front[0], front[1] - 1500, front[2] + 200), False, True)
        names = [row["name"] for row in spec["ponies"]]
        while True:
            patrols = [one(game, f"paddock-pony-patrol:{name}") for name in names]
            if all(p and p.get_editor_property("Hay") and p.get_editor_property("Rug")
                   and len(p.get_editor_property("Decor")) == len(weather["decor"]) for p in patrols):
                break
            yield from wait("the paddock, its hay, rugs and winter decor streaming in")
        for p in patrols:
            p.set_editor_property("Curiosity", False)  # #2950: the player stands near; the weather walks are checked alone
        control = pawn.get_controller()
        camera = control.player_camera_manager
        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", control)
        game_sky = one(game, "lunden:sky")
        weathers = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, WEATHER))
        vegetation = u.load_object(None, VEGETATION)
        ponies = [p.get_editor_property("Bird") for p in patrols]

        def lying(cover):
            if weathers:
                weathers[0].set_editor_property("ForceCover", cover)
            else:
                u.MaterialLibrary.set_scalar_parameter_value(game, vegetation, "SnowLies", 1.0 if cover >= 0.3 else 0.0)

        lying(0.0)

        def clock():
            return u.GameplayStatics.get_time_seconds(game)

        def seconds(count):
            end = clock() + count
            while clock() < end:
                yield from wait()

        def get(patrol, name):
            return patrol.get_editor_property(name)

        def at_cursor(patrol, cursor):
            points = get(patrol, "Positions")
            n = len(points)
            c = cursor % n
            i = int(math.floor(c))
            a, b = points[i], points[(i + 1) % n]
            f = c - i
            return u.Vector(a.x + (b.x - a.x) * f, a.y + (b.y - a.y) * f, a.z + (b.z - a.z) * f)

        def clock_cursor(patrol):
            return game_sky.get_editor_property("Hour") * 3600 * get(patrol, "Rate") - get(patrol, "Lag")

        def flat(a, b):
            return math.hypot(a.x - b.x, a.y - b.y)

        clear = grid["clear"]

        def on_clear_ground(p):
            i = min(grid["nx"] - 1, max(0, int((p.x - grid["x0Cm"]) // grid["cellCm"])))
            j = min(grid["ny"] - 1, max(0, int((p.y - grid["y0Cm"]) // grid["cellCm"])))
            return clear[j * grid["nx"] + i] == "1"

        def photograph(name, eye, target):
            pawn.set_actor_location(eye, False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from seconds(0.3)
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
            yield from seconds(0.3)
            if not RHI:
                return
            RESULTS.mkdir(parents=True, exist_ok=True)
            path = RESULTS / (name + ".png")
            path.unlink(missing_ok=True)
            expected = viewport_capture.request(game, path, control)
            while not path.is_file() or path.stat().st_size < 32:
                yield from wait("capturing " + name)
            view = camera.get_camera_rotation()
            result["shots"][name] = {"size": viewport_capture.verify(path, expected), "eyeCm": xyz(camera.get_camera_location()),
                                     "yaw": round(view.yaw, 2), "pitch": round(view.pitch, 2), "fov": round(camera.get_fov_angle(), 2),
                                     "hour": game_sky.get_editor_property("Hour"),
                                     "ponies": {n: xyz(p.get_actor_location()) + [round(p.get_actor_rotation().yaw, 1),
                                                                                    p_.get_editor_property("ActiveGait")]
                                                for n, p, p_ in zip(names, ponies, patrols)}}

        # The camera places: in front of the shelter's open side, looking in; and from further out over the field.
        stall_spot = weather["spots"][weather["stalls"][0]]
        sy = math.radians(stall_spot["yaw"])  # Unreal yaw of the shelter's open side (a stall's facing)
        out = u.Vector(math.cos(sy), math.sin(sy), 0)
        roof = u.Vector(*front)
        near_eye = roof + out * 900 + u.Vector(0, 0, 180)
        far_eye = roof + out * 2600 + u.Vector(0, 0, 400)

        # 1. dry, the shared clock
        yield from seconds(1.5)
        rows = {}
        for name, patrol, pony in zip(names, patrols, ponies):
            n = len(get(patrol, "Positions"))
            want = clock_cursor(patrol) % n
            have = get(patrol, "Cursor")
            off = abs((have - want + n / 2) % n - n / 2)
            gap = flat(pony.get_actor_location(), at_cursor(patrol, have))
            hay = get(patrol, "HayAmount")
            rows[name] = {"cursor": round(have, 2), "clockCursor": round(want, 2), "samplesOff": round(off, 3),
                          "ponyFromSampleCm": round(gap, 1), "hay": round(hay, 4),
                          "hayAt": get(patrol, "HayAt")[int(math.floor(have))], "mode": get(patrol, "Mode")}
        check("dry-on-the-shared-clock", all(r["samplesOff"] < 0.5 and r["ponyFromSampleCm"] < 15 and r["mode"] == PATROL
                                              and abs(r["hay"] - r["hayAt"]) < 1e-4 for r in rows.values()), rows)
        check("no-winter-things", all(get(p, "Rug").get_editor_property("hidden") for p in patrols)
              and all(d.get_editor_property("hidden") for d in get(patrols[0], "Decor")),
              {"rugsHidden": [get(p, "Rug").get_editor_property("hidden") for p in patrols]})
        # A client that reconnects reads the room's time back: the sky's hour jumps, the ponies are at that hour's place.
        game_sky.set_editor_property("Hour", 13.5)
        yield from seconds(0.4)
        rows = {}
        for name, patrol, pony in zip(names, patrols, ponies):
            n = len(get(patrol, "Positions"))
            want = clock_cursor(patrol) % n
            rows[name] = {"hour": round(game_sky.get_editor_property("Hour"), 5), "cursor": round(get(patrol, "Cursor"), 2),
                          "clockCursor": round(want, 2),
                          "ponyFromClockPlaceCm": round(flat(pony.get_actor_location(), at_cursor(patrol, want)), 1),
                          "hay": round(get(patrol, "HayAmount"), 4),
                          "hayAt": get(patrol, "HayAt")[int(math.floor(get(patrol, "Cursor")))]}
        check("reconnect-reads-back", all(r["ponyFromClockPlaceCm"] < 15 and abs(r["hay"] - r["hayAt"]) < 1e-4
                                          for r in rows.values()), rows)
        result["dry"] = {n: xyz(p.get_actor_location()) for n, p in zip(names, ponies)}
        # 2. rain, begun while both ponies are out in the field (at least 30 m from the shelter): the hour whose cursor is
        # such a sample (the patrols share one length and rate)
        positions = [get(p, "Positions") for p in patrols]
        n, rate = len(positions[0]), get(patrols[0], "Rate")
        field = next(c for c in range(0, n, 5) if all(flat(ps[c], roof) > 3000 for ps in positions))
        whole = round((13.0 * 3600 * rate - field) / n)
        game_sky.set_editor_property("Hour", (field + whole * n) / (3600 * rate) + 1e-6)
        yield from seconds(0.5)
        zoey = ponies[0].get_actor_location()
        towards = u.Vector(roof.x - zoey.x, roof.y - zoey.y, 0)
        towards = towards * (1.0 / max(towards.length(), 1))
        patrols[0].set_editor_properties({"ClockDriven": False, "Rate": 0.0})  # (held for the picture; the clock gives it back)
        yield from photograph("unreal-torrt", zoey + towards * 1100 + u.Vector(0, 0, 250), zoey + u.Vector(0, 0, 80))
        patrols[0].set_editor_properties({"ClockDriven": True, "Rate": float(spec["sampleHz"])})

        result["rainStart"] = {"cursor": field, "hour": game_sky.get_editor_property("Hour"),
                               "fromShelterCm": [round(flat(p.get_actor_location(), roof)) for p in ponies]}
        u.GameplayStatics.set_global_time_dilation(game, FAST)
        game_sky.set_editor_property("Rain", 1.0)
        start = clock()
        while not all(get(p, "Decided") for p in patrols) and clock() < start + 10:
            yield from wait("the shower's decision")
        seekers = [p for p in patrols if get(p, "Seek")]
        check("shower-sends-one-at-least", get(patrols[0], "Wanted") and len(seekers) >= 1
              and all(get(p, "Mode") in (COVER, IN_COVER) for p in seekers),
              {"seek": [get(p, "Seek") for p in patrols], "modes": [get(p, "Mode") for p in patrols],
               "rainNow": get(patrols[0], "RainNow")})
        path, off_ground = {get(p, "Index"): [] for p in seekers}, []
        while any(get(p, "Mode") == COVER for p in seekers) and clock() < start + 600:
            for p in seekers:
                here = get(p, "Bird").get_actor_location()
                path[get(p, "Index")].append(xyz(here))
                if get(p, "Mode") == COVER and not on_clear_ground(here):
                    off_ground.append(xyz(here))
            yield from seconds(0.5 * FAST)
        spots = [get(p, "Spot") for p in seekers]
        points = get(patrols[0], "SpotPoints")
        rows = {}
        for p, s in zip(seekers, spots):
            pony = get(p, "Bird")
            rows[names[get(p, "Index")]] = {"spot": s, "kind": weather["spots"][s]["kind"], "mode": get(p, "Mode"),
                                            "fromPlaceCm": round(flat(pony.get_actor_location(), points[s]), 1),
                                            "walkSamples": len(path[get(p, "Index")]), "gait": get(p, "ActiveGait")}
        apart = len(spots) < 2 or flat(points[spots[0]], points[spots[1]]) >= weather["gapCm"] - 1
        check("rain-cover", all(r["mode"] == IN_COVER and r["fromPlaceCm"] < weather["arriveCm"] + 5 and r["gait"] == 0
                                and r["walkSamples"] >= 4
                                for r in rows.values()) and apart and len(off_ground) <= 2,
              {"ponies": rows, "apart": apart, "offClearGround": off_ground[:6]})
        result["rainWalks"] = path
        sheltered = seekers[0]
        target = get(sheltered, "Bird").get_actor_location()
        u.GameplayStatics.set_global_time_dilation(game, 1.0)
        if weather["spots"][spots[0]]["kind"] == "shed":
            yield from photograph("unreal-regn", near_eye, roof + u.Vector(0, 0, 80))
        else:
            side = u.Vector(target.x - roof.x, target.y - roof.y, 0)
            side = side * (1.0 / max(side.length(), 1))
            yield from photograph("unreal-regn", target - side * 1200 + u.Vector(0, 0, 250), target + u.Vector(0, 0, 80))
        u.GameplayStatics.set_global_time_dilation(game, FAST)
        # Dry again: released after the rain's dry spell and its delay, back to the patrol.
        game_sky.set_editor_property("Rain", 0.0)
        start = clock()
        while any(get(p, "Mode") != PATROL for p in patrols) and clock() < start + weather["rain"]["dry"] + 600:
            for p in seekers:
                here = get(p, "Bird").get_actor_location()
                if get(p, "Mode") == BACK and not on_clear_ground(here):
                    off_ground.append(xyz(here))
            yield from seconds(0.5 * FAST)
        took = clock() - start
        check("dry-again-rejoins", all(get(p, "Mode") == PATROL for p in patrols) and took >= weather["rain"]["dry"]
              and len(off_ground) <= 4,
              {"seconds": round(took, 1), "lags": [round(get(p, "Lag"), 2) for p in patrols], "offClearGround": off_ground[:6]})

        # 3. winter
        lying(1.0)
        start = clock()
        while not all(get(p, "Mode") == IN_COVER for p in patrols) and clock() < start + 600:
            yield from seconds(0.5 * FAST)
        u.GameplayStatics.set_global_time_dilation(game, 1.0)
        yield from seconds(3.0)
        rows = {}
        for name, patrol, pony in zip(names, patrols, ponies):
            stall = get(patrol, "Stall")
            rug = get(patrol, "Rug")
            facing = (pony.get_actor_rotation().yaw - get(patrol, "SpotYaws")[stall] + 180) % 360 - 180
            rug_turn = (rug.get_actor_rotation().yaw - pony.get_actor_rotation().yaw - get(patrol, "RugYaw") + 180) % 360 - 180
            rows[name] = {"mode": get(patrol, "Mode"), "spot": get(patrol, "Spot"), "stall": stall,
                          "fromStallCm": round(flat(pony.get_actor_location(), get(patrol, "SpotPoints")[stall]), 1),
                          "facingOffDeg": round(facing, 1), "rugShown": not rug.get_editor_property("hidden"),
                          "rugFromPonyCm": round((rug.get_actor_location() - pony.get_actor_location()).length(), 1),
                          "rugTurnOffDeg": round(rug_turn, 1), "snowNow": get(patrol, "SnowNow")}
        decor = [not d.get_editor_property("hidden") for d in get(patrols[0], "Decor")]
        check("winter-stalls-rugs-decor", all(r["mode"] == IN_COVER and r["spot"] == r["stall"] and r["fromStallCm"] < weather["arriveCm"] + 5
                                              and abs(r["facingOffDeg"]) < 3 and r["rugShown"] and r["rugFromPonyCm"] < 1
                                              and abs(r["rugTurnOffDeg"]) < 1 for r in rows.values()) and all(decor),
              {"ponies": rows, "decorShown": decor})
        game_sky.set_editor_properties({"Month": 12, "Day": 15, "Hour": 13.0})  # a winter noon for the picture
        game_sky.call_method("UpdateSky")
        yield from photograph("unreal-vinter", near_eye, roof + u.Vector(0, 0, 80))
        lying(0.0)
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_PADDOCK_WEATHER_OK " + json.dumps(sorted(result["checks"])))
    finally:
        u.GameplayStatics.set_global_time_dilation(EDITOR.get_game_world() or world, 1.0) if EDITOR.get_game_world() else None
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
