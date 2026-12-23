"""#2965: the weekly shark in Höje å (river_shark.py, the web's #1769) on the sky's civil clock.

1. In the first daytime window on winter time, twice (300 s and 700 s into it), and in the first on summer time: the fin
   where the web's sharkAt has it (site.riverFish.shark.checks, from src/sharkswim.js; within TOL_CM), its base under the
   water line and its tip above it, the water surface over the bed there, the body under the water, the wake and a ring
   showing; pictures of the fin in the river (winter and summer).
2. Three hours before that window: no shark.
3. The launcher's rows (unreal/Launcher/SharedRiverFish.cs) say it was caught in this window: `rf-landed ... body` lays the
   carcass on the bank at the landing pose and the swimming shark is gone; the same row in the bones phase (the launcher's
   clock past SHARK.body s) shows the skeleton instead; picture of the skeleton; without the row it swims again.
4. The bite (river_shark_bite.py, the web's #1947 shared bite): in a window whose shark passes the local swim reach, the shark's
   controller stands at the fin; a swimmer 6.5 m from it is not bitten, one at its place is bitten once (the splash and chew, the
   death's cover: BlackoutT), stays bitten while in the water, wakes on land with the notice; picture of the bite moment.
5. The catch with the rod (river_fishing_shark.py, the web's #1769): with the launcher's `rf-shark` row injected, a float at the
   shark gets the shark's bite (Hooked -1, its weight SHARK.bite), the strike sends `shared rf sc x y z yaw` (captured as
   LastSharkCommand) with the landing SHARK.landOff from the feet, away from the river, and Phase FISH; the injected `ok` answer
   with its `rf-landed` row lands it (the rod down, SharkLanded, the carcass at the pose; picture); a slip (SHARK.strike.slip) asks
   nothing; a refused (`no`) request lands nothing.
6. The swimmer's own attacking shark (river_shark_attack.py, the web's #1947 sharkattack.js) with the web's test rates
   (`&shark=attack`), outside the weekly window: off under automation by default; it surfaces after `calm` s about
   speed x warn m away, makes for the swimmer with its fin up in open water (picture), bites (the weekly shark's bite) and
   sinks with the pause `again`; no new shark during the pause, one after it; a swimmer ashore makes it give up after
   `linger` s. The bestiary: the rod's catch records fish:shark (section 5); both sharks' fins are watched as fish:shark and
   the book's sight rule (Visible) sees the attacking one.

Run with run-tests.ps1 -WithRhi -FixedFps 20 -ExtraArgs -d3d12 (#3291), as test_river_dive and test_river_swim. At real time
a whole-map frame (0.24-0.4 s) is longer than the attacking shark's timing allows (`linger` within 0.3 s), so the test stops
at once on a frame over MAX_FRAME_S. Its waits count game time as well as wall time (the fixed-step game clock runs slower
than the wall clock), and the calm is measured on the game clock with one frame's slack (the frame the swimmer is seen in
the water and the frame the shark is seen surfacing).
"""

import datetime
import math

import json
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

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "RiverShark2965"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
W, H, FOV = 640, 400, 40
TOL_CM = 5.0  # the fin against the web's sharkAt (the export's numbers are rounded to 1e-4; the node test finds < 0.5 cm)
HEADER = "1\tX\t10\t10\t7\t"
ZEROS = "\t".join(["0"] * 18)  # an `rfg` row: every fish in the river
EPOCH_MS = 1793491200000  # RIVER_FISH.epoch (s) in ms: the room's clock for the injected rows
SURFACE, DRY = 1, 0  # river_swim.py phases
WAIT, BITE, FISH, HOME = 3, 4, 5, 0  # river_fishing_play.py phases
BITE_S = 339.5  # m along the river: inside the local swim reach (s ~331-341), near its downstream end
MAX_FRAME_S = 0.1  # #3291: the longest frame the timing checks allow (run with -FixedFps 20: 0.05 s)

u.AutomationScheduler.set_latent_command_timeout(900)


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def game_time():
    world = EDITOR.get_game_world()
    return u.GameplayStatics.get_time_seconds(world) if world else None


def await_value(action, timeout, message):
    # #3289, #3291: with -FixedFps the game clock runs slower than the wall clock on a slow GPU, so a wait times out only
    # once `timeout` seconds have passed on both clocks (the wall clock alone outside the game).
    end, started = time.monotonic() + timeout, game_time()
    while True:
        value = action()
        if value:
            return value
        played = game_time()
        if time.monotonic() >= end and (started is None or played is None or played - started >= timeout):
            break
        yield
    raise RuntimeError(message)


def seconds(world, count):
    end = u.GameplayStatics.get_time_seconds(world) + count
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 30, "The PIE world clock stalled")


IGNORE = []  # the player: the ground traces look past it


def ground(world, x, y, top):
    hit = u.SystemLibrary.line_trace_single(world, u.Vector(x, y, top), u.Vector(x, y, top - 5000), u.TraceTypeQuery.ECC_VISIBILITY,
                                            True, IGNORE, u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    return parts[5].z if parts and parts[0] else None


def bite_moment(spec):
    """(window, u) of a window whose shark passes BITE_S with its fin up (the web's sharkAt base(), as river_shark.py): the first
    one in daylight (for the pictures), else the first one."""
    w, found = spec["windows"], []
    for k in range(len(w["c"])):
        length = w["end"][k] - w["start"][k]
        uu = 12.0
        while uu < length - 12:
            if abs(w["c"][k] + w["half"][k] * math.sin(2 * math.pi * uu / spec["passS"] + w["ph"][k]) - BITE_S) < 0.25:
                found.append((k, uu))
                break
            uu += 0.5
    day = [m for m in found if 9 <= civil_sky(spec["windows"]["start"][m[0]] + m[1])["hour"] <= 15]
    return (day or found or [None])[0]


def civil_sky(seconds):
    t = datetime.datetime(2026, 11, 1) + datetime.timedelta(seconds=seconds)
    return {"year": t.year, "month": t.month, "day": t.day, "hour": t.hour + t.minute / 60 + (t.second + t.microsecond / 1e6) / 3600}


def capture(world, eye, look, name, hidden):
    view = one(world, "test:2965-camera")
    angle = u.MathLibrary.find_look_at_rotation(eye, look)
    view.set_actor_location_and_rotation(eye, angle, False, True)
    target = u.RenderingLibrary.create_render_target2d(world, W, H, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    component.set_editor_properties({"texture_target": target, "fov_angle": FOV, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view] + hidden, "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, W, H)
    return {"eyeCm": [eye.x, eye.y, eye.z], "lookCm": [look.x, look.y, look.z], "fov": FOV}


@u.AutomationScheduler.add_latent_command
def run():
    fish = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverFish"]
    spec = fish.get("shark")
    need(spec and spec.get("version") == 1, "Export site.riverFish.shark first (#2965)")
    first = spec["checks"][0]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    need(sky, "The sky is missing from the normal player map")
    sky.set_editor_properties({"UseClock": False, "Year": first["year"], "Month": first["month"], "Day": first["day"],
                               "Hour": first["hour"], "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2965-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "toleranceCm": TOL_CM, "checks": [], "pictures": {}}
    problems = []

    def say(name, ok, **extra):
        result["checks"].append({"check": name, "ok": bool(ok), **extra})
        u.log(f"LUNDEN_RIVER_SHARK {'ok' if ok else 'FAIL'} {name} {json.dumps(extra)}")
        if not ok:
            problems.append(name)

    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        shark = yield from await_value(lambda: one(world, "river-shark:controller"), 40, "The shark's controller did not stream")
        sky = one(world, "lunden:sky")
        parts = {k: shark.get_editor_property(k) for k in ("Fin", "Body", "Wake", "CarcassLeft", "CarcassRight", "Bones")}
        need(all(parts.values()), f"The shark lacks parts: {[k for k, v in parts.items() if not v]}")
        need(len(shark.get_editor_property("Starts")) == len(spec["windows"]["start"]), "The shark lost windows")
        for key, want in (("Fin", "M_LundenRiverShark"), ("Body", "M_LundenRiverFish"), ("Wake", "M_LundenRiverSharkWake"),
                          ("Bones", "M_LundenRiverShark")):
            material = parts[key].static_mesh.get_material(0)
            need(material and material.get_name() == want, f"The shark's {key} carries {material and material.get_name()}")

        def set_sky(c):
            sky.set_editor_properties({"Year": c["year"], "Month": c["month"], "Day": c["day"], "Hour": c["hour"]})
            sky.call_method("UpdateSky")

        def stand(at):
            pawn.set_actor_location(at, False, True)
            pawn.character_movement.stop_movement_immediately()

        hidden = [pawn] + list(pawn.get_attached_actors())  # (the player's figure out of the pictures)
        IGNORE[:] = hidden
        comps = list(pawn.get_components_by_class(u.ActorComponent))
        room = next(c for c in comps if c.get_class().get_name() == "BPC_LundenSharedRoom_C")
        u.SystemLibrary.clear_timer(room, "RefreshShared")  # this script is the launcher's table now

        pc0 = u.GameplayStatics.get_player_controller(world, 0)
        book = pc0.get_component_by_class(u.load_class(None, "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"))
        need(book, "The player controller has no bestiary")
        yield from await_value(lambda: book.get_editor_property("Book"), 10, "The bestiary's book did not open")
        frame = u.GameplayStatics.get_world_delta_seconds(world)
        if frame > MAX_FRAME_S:
            raise RuntimeError(f"A frame of {frame:.3f} s is longer than the shark's timing checks allow ({MAX_FRAME_S} s): "
                               "run with -FixedFps 20")
        result["frameSeconds"] = round(frame, 4)

        def packet(text):
            room.call_method("ReceiveShared", (HEADER + "\n" + text,))
            need(room.get_editor_property("Joined"), "The room component did not take the packet")

        # 1. the fin where the web has it
        for c in spec["checks"]:
            centre = u.Vector(*c["centreCm"])
            stand(u.Vector(centre.x, centre.y, centre.z + 900))
            set_sky(c)
            yield from seconds(world, .4)
            fin = parts["Fin"]
            at = fin.get_world_location()
            off = (at - u.Vector(*c["cm"])).length()
            water = shark.get_editor_property("Water")
            top = at.z + spec["finTopCm"]
            say(f"window {c['k']} at {c['u']} s: the fin at the web's place", shark.get_editor_property("Window") == c["k"]
                and shark.get_editor_property("Swimming") and fin.is_visible() and off < TOL_CM, offCm=round(off, 2),
                window=shark.get_editor_property("Window"), civil=shark.get_editor_property("Civil"))
            say(f"window {c['k']} at {c['u']} s: base under and tip over the water", abs(water - c["waterCm"]) < 1 and at.z < water < top - 30,
                baseCm=round(at.z, 1), waterCm=round(water, 1), tipCm=round(top, 1))
            body = parts["Body"]
            say(f"window {c['k']} at {c['u']} s: the body under the water", body.is_visible()
                and body.get_world_location().z + spec["bodyTopCm"] <= water, bodyCm=round(body.get_world_location().z, 1))
            yaw = fin.get_world_rotation().yaw + 90
            turn = abs(((yaw - c["headingDeg"]) % 360 + 540) % 360 - 180)
            say(f"window {c['k']} at {c['u']} s: heading as the web's (within its sway)", turn < 5, turnDeg=round(turn, 2))
            surface, bed = ground(world, at.x, at.y, water + 300), ground(world, at.x, at.y, water - 2)
            say(f"window {c['k']} at {c['u']} s: open water at the fin (the water surface over it, the bed under it)", surface is not None
                and abs(surface - water) < 3 and bed is not None and bed < water - 20, surfaceCm=surface and round(surface, 1), bedCm=bed and round(bed, 1))
            rings = [r for r in shark.get_editor_property("Rings") if r.is_visible()]
            say(f"window {c['k']} at {c['u']} s: the wake and a ring", parts["Wake"].is_visible() and len(rings) >= 1, rings=len(rings))
            if RHI and c is not first:  # (the second winter instant and the summer one, from the water ahead of the shark)
                look = u.Vector(at.x, at.y, water)
                heading = u.MathLibrary.get_forward_vector(u.Rotator(0, 0, c["headingDeg"]))
                eye = look + heading * 700 + u.Vector(0, 0, 160) + u.Vector(-heading.y, heading.x, 0) * 250
                stand(u.Vector(at.x - heading.x * 3000, at.y - heading.y * 3000, water + 900))  # (the player out of the picture)
                yield from seconds(world, .3)
                name = "shark-fin-summer" if c["month"] in (5, 6, 7, 8) else "shark-fin-winter"
                result["pictures"][name] = capture(world, eye, look, name, hidden)
        # 2. outside every window
        o = spec["outside"]
        set_sky(o)
        yield from seconds(world, .3)
        say("three hours before the window: no shark", shark.get_editor_property("Window") == -1 and not parts["Fin"].is_visible()
            and not parts["Body"].is_visible(), window=shark.get_editor_property("Window"))
        # 3. caught in this window: the carcass, then the skeleton, on the bank
        set_sky(first)
        centre, n, hw = u.Vector(*first["centreCm"]), first["normal"], first["halfWidthM"]
        x, y = centre.x + n[0] * (hw + 4.0) * 100, centre.y + n[1] * (hw + 4.0) * 100
        z = ground(world, x, y, centre.z + 1500)
        need(z is not None, "No ground on the bank for the landing")
        yaw = 35.0
        stand(u.Vector(x, y, z + 900))
        caught_ms = EPOCH_MS + 1000 * (7 * 24 * 3600 * first["k"])  # (only the window number and the phase matter to the game)
        landing = f"{x:.2f}\t{y:.2f}\t{z:.2f}\t{yaw:.2f}"
        packet(f"rfg\t{ZEROS}\nrf-shark\t1754\t0\t{caught_ms + 60000}\t1\tok\nrf-landed\t{first['k']}\t{caught_ms}\tbody\t{landing}")
        yield from seconds(world, .8)
        left, right = parts["CarcassLeft"], parts["CarcassRight"]
        carcass = right if right.is_visible() else left
        off = (carcass.get_world_location() - u.Vector(x, y, z)).length()
        say("caught: the carcass on the bank", carcass.is_visible() and not (left.is_visible() and right.is_visible())
            and not parts["Bones"].is_visible() and off < 1 and abs(carcass.get_world_rotation().yaw - yaw) < 0.5,
            offCm=round(off, 2), side="right" if carcass is right else "left", away=shark.get_editor_property("Away"))
        say("caught: the swimming shark is gone for the window", not shark.get_editor_property("Swimming") and not parts["Fin"].is_visible()
            and not parts["Body"].is_visible() and shark.get_editor_property("Window") == first["k"])
        bones_ms = caught_ms + (spec["bodyS"] + 60) * 1000
        packet(f"rfg\t{ZEROS}\nrf-shark\t1754\t0\t{bones_ms}\t1\tok\nrf-landed\t{first['k']}\t{caught_ms}\tbones\t{landing}")
        yield from seconds(world, .8)
        bones = parts["Bones"]
        off = (bones.get_world_location() - u.Vector(x, y, z)).length()
        say("past the body phase: the skeleton instead", bones.is_visible() and not left.is_visible() and not right.is_visible() and off < 1,
            offCm=round(off, 2))
        if RHI:
            look = u.Vector(x, y, z + 20)
            stand(u.Vector(x + 3000, y, z + 900))
            yield from seconds(world, .3)
            result["pictures"]["bones"] = capture(world, look + u.Vector(-260, -180, 230), look, "shark-skeleton", hidden)
        packet(f"rfg\t{ZEROS}\nrf-shark\t1754\t0\t{bones_ms}\t1\tok")
        yield from seconds(world, .8)
        say("without the row: nothing on the bank, the shark swims again", not bones.is_visible() and not left.is_visible()
            and not right.is_visible() and shark.get_editor_property("Swimming") and parts["Fin"].is_visible())
        # 4. the bite on a swimmer
        site = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]
        reach = site["riverSwim"]
        swim = one(world, "river-swim:local")
        need(swim, "The local swim station is missing")
        # (a fall from the pictures' standpoints above may have killed the player: wait for that wake first)
        yield from await_value(lambda: pawn.get_editor_property("BlackoutT") < 0, 20, "The player is still in a death's blackout")
        stand(u.Vector(x, y, z + pawn.capsule_component.get_scaled_capsule_half_height() + 5))
        yield from seconds(world, 1.0)
        moment = bite_moment(spec)
        need(moment, "No window passes the swim reach")
        k, uu = moment
        set_sky(civil_sky(spec["windows"]["start"][k] + uu))
        yield from seconds(world, .5)
        at = shark.get_actor_location()
        fin = parts["Fin"].get_world_location()
        water = shark.get_editor_property("Water")
        say("a window through the swim reach: the controller stands at the fin on the water", shark.get_editor_property("Window") == k
            and shark.get_editor_property("Swimming") and shark.get_editor_property("Show") > 0.5
            and math.hypot(at.x - fin.x, at.y - fin.y) < 1 and abs(at.z - water) < 1, window=k, u=uu, atCm=[round(at.x), round(at.y), round(at.z)])
        down = u.Vector(*reach["downstream"])
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def swim_at(point):
            pawn.set_actor_location(u.Vector(point.x, point.y, water - 40 + half), False, True)
            pawn.character_movement.stop_movement_immediately()

        bites0 = swim.get_editor_property("SharkBites")
        swim_at(at - down * 650)
        yield from await_value(lambda: swim.get_editor_property("Phase") == SURFACE, 5, "The swimmer did not enter the river")
        yield from seconds(world, .6)
        say("6.5 m from the shark: swimming, not bitten", swim.get_editor_property("Phase") == SURFACE
            and swim.get_editor_property("SharkBites") == bites0 and swim.get_editor_property("SharkDistCm") > 300,
            distCm=round(swim.get_editor_property("SharkDistCm"), 1))
        woke0 = swim.get_editor_property("SharkWoke")
        swim_at(at)
        yield from await_value(lambda: swim.get_editor_property("SharkBites") > bites0, 3, "The shark did not bite the swimmer at its head")
        say("at the shark's head: bitten (the death's cover starts)", swim.get_editor_property("SharkBites") == bites0 + 1
            and swim.get_editor_property("SharkBitten") and pawn.get_editor_property("BlackoutT") >= 0,
            distCm=round(swim.get_editor_property("SharkDistCm"), 1), blackout=pawn.get_editor_property("BlackoutT"))
        if RHI:
            look = u.Vector(at.x, at.y, water + 10)
            side = u.Vector(-down.y, down.x, 0)
            result["pictures"]["bite"] = capture(world, look - down * 420 + side * 160 + u.Vector(0, 0, 150), look, "shark-bite", [])
        swim_at(at)
        yield from seconds(world, 1.0)
        say("still in the water: bitten once", swim.get_editor_property("SharkBites") == bites0 + 1)
        yield from await_value(lambda: swim.get_editor_property("SharkWoke") > woke0, 20, "The bitten swimmer did not wake")
        yield from seconds(world, .3)
        say("woke on land: out of the water, ready for the next swim", swim.get_editor_property("Phase") == DRY
            and not swim.get_editor_property("SharkBitten") and swim.get_editor_property("SharkWoke") == woke0 + 1)
        # 5. the catch with the rod (the launcher's rows injected; the room's clock as above)
        station = one(world, "river-fishing:station")
        need(station, "The fishing station is missing")
        ms = EPOCH_MS + 1000 * (7 * 24 * 3600 * k)
        packet(f"rfg\t{ZEROS}\nrf-shark\t1754\t0\t{ms}\t0\t-")
        cross = u.Vector(*reach["crossStream"])
        bank = at + cross * (reach["bankOffsetCm"][1] + 120)
        gz = ground(world, bank.x, bank.y, water + 1500)
        need(gz is not None, "No ground on the bank by the shark")
        stand(u.Vector(bank.x, bank.y, gz + half + 5))
        yield from seconds(world, 1.0)
        station.set_editor_properties({"WaterPoint": u.Vector(at.x, at.y, water), "RateScale": 1.0e4, "SharkSlip": 0.0})
        hooked = False
        for _ in range(4):
            station.call_method("SetPhase", (WAIT,))
            yield from await_value(lambda: station.get_editor_property("Phase") == BITE, 8, "No bite at the float by the shark")
            if station.get_editor_property("Hooked") == -1:
                hooked = True
                break
        weights = list(station.get_editor_property("Weights"))
        say("a float at the shark: the shark bites (Hooked -1, its weight SHARK.bite x (1 - d / radius))", hooked
            and weights and 3.9 < weights[-1] <= 4.0, weight=weights[-1] if weights else None)
        asks = station.get_editor_property("SharkAsks")
        station.call_method("StrikeShark")
        command = station.get_editor_property("LastSharkCommand")
        f = command.split("\t")
        spot = station.get_editor_property("SharkAt")
        feet = pawn.get_actor_location() - u.Vector(0, 0, half)
        off = math.hypot(spot.x - feet.x, spot.y - feet.y)
        farther = math.hypot(spot.x - at.x, spot.y - at.y) > math.hypot(feet.x - at.x, feet.y - at.y)
        say("struck: the catch request sent, the landing 1.6 m from the feet away from the river", station.get_editor_property("Phase") == FISH
            and station.get_editor_property("SharkAsks") == asks + 1 and f[:3] == ["shared", "rf", "sc"] and len(f) == 7
            and abs(float(f[3]) - spot.x) < 0.01 and abs(off - 160) < 1 and farther and abs(spot.z - feet.z) < 150,
            command=command, offCm=round(off, 2), feetZ=round(feet.z, 1), spotZ=round(spot.z, 1))
        landing = "\t".join(f[3:7])
        packet(f"rfg\t{ZEROS}\nrf-shark\t1754\t0\t{ms + 2000}\t1\tok\nrf-landed\t{k}\t{ms + 1000}\tbody\t{landing}")
        yield from seconds(world, .8)
        carcass = right if right.is_visible() else left
        off = (carcass.get_world_location() - spot).length()
        say("the room's ok: landed (the rod down, counted, the carcass at the pose, no swimming shark)", station.get_editor_property("Phase") == HOME
            and station.get_editor_property("SharkLanded") == 1 and carcass.is_visible() and off < 1
            and not parts["Fin"].is_visible() and shark.get_actor_location().z < -50000, offCm=round(off, 2))
        found = [str(i) for i in book.get_editor_property("Book").get_editor_property("FoundIds")] if book else []
        say("the catch records the bestiary's fish:shark card (main.js onSharkCatch: catch)", "fish:shark" in found, found=found[-3:])
        if RHI:
            look = spot + u.Vector(0, 0, 20)  # (from over the river; the player stays on the bank, hidden: a fall would kill)
            result["pictures"]["landed"] = capture(world, look - cross * 380 + down * 260 + u.Vector(0, 0, 260), look, "shark-landed", hidden)
        # a slip asks nothing; a refused request lands nothing (the shark swims again: the landed row gone)
        packet(f"rfg\t{ZEROS}\nrf-shark\t1754\t0\t{ms + 3000}\t1\tok")
        yield from seconds(world, .8)
        station.set_editor_properties({"SharkSlip": 1.0, "Hooked": -1})
        station.call_method("SetPhase", (BITE,))
        station.call_method("StrikeShark")
        say("it tears loose (slip): back to waiting, nothing asked", station.get_editor_property("Phase") == WAIT
            and station.get_editor_property("SharkSlips") == 1 and station.get_editor_property("SharkAsks") == asks + 1)
        station.set_editor_properties({"SharkSlip": 0.0, "Hooked": -1})
        station.call_method("SetPhase", (BITE,))
        station.call_method("StrikeShark")
        need(station.get_editor_property("Phase") == FISH, "The second strike did not ask the room")
        packet(f"rfg\t{ZEROS}\nrf-shark\t1754\t0\t{ms + 4000}\t2\tno")
        yield from seconds(world, .8)
        say("the room's no: nothing lands", station.get_editor_property("Phase") == WAIT and station.get_editor_property("SharkRefused") == 1
            and station.get_editor_property("SharkLanded") == 1 and not left.is_visible() and not right.is_visible()
            and shark.get_editor_property("Swimming"))
        station.set_editor_properties({"RateScale": 1.0, "SharkSlip": 0.35})
        # 6. the swimmer's own attacking shark (river_shark_attack.py, the web's #1947 sharkattack.js), outside the weekly window
        attack = json.loads((TOOLS / "shark-contract.json").read_text(encoding="utf-8"))["attack"]
        noon = civil_sky(spec["windows"]["start"][1] - 2 * 86400)  # (two days before a window, at noon: daylight for the picture)
        set_sky(dict(noon, hour=12.0))
        yield from seconds(world, .5)
        need(shark.get_editor_property("Window") == -1, "Noon two days before a window is inside one")
        hunter = {k: swim.get_editor_property(k) for k in ("AttackFin", "AttackBody", "AttackWake")}
        need(all(hunter.values()), "The swim station lacks the attacking shark's parts")
        say("under automation the attacking shark is off by default", not swim.get_editor_property("AttackOn")
            and swim.get_editor_property("AttackPhase") == 0 and all(c.get_owner().get_editor_property("hidden") for c in hunter.values()))
        swim.set_editor_properties({"AttackOn": True, "AttackTest": True})
        middle = u.Vector(*reach["startCm"]) + down * 450
        starts0, bites0, given0 = (swim.get_editor_property(k) for k in ("AttackStarts", "AttackBites", "AttackGiven"))
        bitten0, woke0 = swim.get_editor_property("SharkBites"), swim.get_editor_property("SharkWoke")
        swim_at(middle)
        yield from await_value(lambda: swim.get_editor_property("Phase") == SURFACE, 5, "The swimmer did not enter the river for the attack")
        # #3291: both moments are the game time of the frame the state is first seen in (the waits poll every frame); the
        # swim counts the entry frame's own delta into the calm, so the shark may surface one frame before `calm` has passed
        entered = u.GameplayStatics.get_time_seconds(world)
        yield from await_value(lambda: swim.get_editor_property("AttackStarts") > starts0, 12, "No attacking shark surfaced")
        after = u.GameplayStatics.get_time_seconds(world) - entered
        frame = u.GameplayStatics.get_world_delta_seconds(world)
        gap = swim.get_editor_property("AttackPos") - pawn.get_actor_location()
        d0 = math.hypot(gap.x, gap.y) / 100.0  # (AttackDist is measured from the next frame on)
        reach_m = attack["speed"] * attack["warn"]
        say("a shark surfaces after the calm, the warning's distance up or down the river", swim.get_editor_property("AttackPhase") == 1
            and after >= attack["test"]["calm"] - frame - 1e-3 and reach_m * 0.7 - 2.5 < d0 < reach_m + 2.5
            and not hunter["AttackFin"].get_owner().get_editor_property("hidden"), afterS=round(after, 3), frameS=round(frame, 4),
            distM=round(d0, 2))
        yield from seconds(world, 1.5)
        fin = hunter["AttackFin"].get_world_location()
        wl = swim.get_editor_property("AttackPos").z
        d1 = swim.get_editor_property("AttackDist")
        surface, bed = ground(world, fin.x, fin.y, wl + 300), ground(world, fin.x, fin.y, wl - 2)
        say("it makes for the swimmer, its fin up through the surface of open water", swim.get_editor_property("AttackPhase") == 1
            and d1 < d0 - 1.5 and swim.get_editor_property("AttackShow") == 1.0 and fin.z < wl < fin.z + spec["finTopCm"] - 30
            and surface is not None and abs(surface - wl) < 5 and bed is not None and bed < wl - 20,
            distM=round(d1, 2), speed=round(swim.get_editor_property("AttackSpeed"), 2), finCm=round(fin.z, 1), waterCm=round(wl, 1),
            surfaceCm=surface and round(surface, 1), bedCm=bed and round(bed, 1))
        # the bestiary watches the attacking shark's fin (and the weekly shark's controller) for fish:shark and sees it
        pc = u.GameplayStatics.get_player_controller(world, 0)
        rows = dict(zip([str(t) for t in book.get_editor_property("WatchTags")], [str(i) for i in book.get_editor_property("WatchIds")]))
        fin_actor = hunter["AttackFin"].get_owner()
        aim_cm = float(book.get_editor_property("WatchAims")[list(rows).index("river-shark:hunter-fin")]) if "river-shark:hunter-fin" in rows else 0.0
        sight = (False, False)
        for _ in range(30):
            aim = hunter["AttackFin"].get_world_location() + u.Vector(0, 0, aim_cm)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), aim))
            yield
            sight = book.call_method("Visible", (fin_actor, aim_cm))
            if sight[0]:
                break
        say("the bestiary watches both sharks' fins as fish:shark and its sight rule sees the attacking one",
            rows.get("river-shark:hunter-fin") == "fish:shark" and rows.get("river-shark:controller") == "fish:shark" and sight[0],
            visible=bool(sight[0]), traced=bool(sight[1]), aimCm=aim_cm)

        def close():  # (the picture once the fin is a few metres off, from just behind and above the swimmer)
            if RHI and "attack" not in result["pictures"] and swim.get_editor_property("AttackDist") < 6:
                p, fin = pawn.get_actor_location(), hunter["AttackFin"].get_world_location()
                look = u.Vector(fin.x, fin.y, wl + 15)
                way = (look - u.Vector(p.x, p.y, look.z)).normal()
                result["pictures"]["attack"] = capture(world, u.Vector(p.x, p.y, wl + 120) - way * 220, look, "shark-attack", hidden)
            return swim.get_editor_property("AttackBites") > bites0
        yield from await_value(close, 15, "The attacking shark did not reach the swimmer")
        say("within SHARK.attack.bite of the swimmer: bitten (the weekly shark's bite, the death's cover), then it sinks with the pause",
            swim.get_editor_property("SharkBites") == bitten0 + 1 and swim.get_editor_property("AttackPhase") == 2
            and abs(swim.get_editor_property("AttackCool") - attack["test"]["again"]) < 1e-3 and pawn.get_editor_property("BlackoutT") >= 0,
            distM=round(swim.get_editor_property("AttackDist"), 2), cool=swim.get_editor_property("AttackCool"))
        yield from await_value(lambda: swim.get_editor_property("SharkWoke") > woke0, 20, "The swimmer bitten by the attacking shark did not wake")
        yield from await_value(lambda: swim.get_editor_property("AttackPhase") == 0, 6, "The attacking shark did not sink")
        say("woke on land; the shark sank and is hidden", swim.get_editor_property("Phase") == DRY
            and hunter["AttackFin"].get_owner().get_editor_property("hidden"))
        # the pause (the wake may outlast the test's 4 s, so it is set again): no new shark while AttackCool runs, though the
        # test rates start one within about a second after the calm
        swim_at(middle)
        yield from await_value(lambda: swim.get_editor_property("Phase") == SURFACE, 5, "The swimmer did not get back in")
        swim.set_editor_property("AttackCool", 5.0)
        yield from seconds(world, 4.0)
        say("during the pause no new shark", swim.get_editor_property("AttackStarts") == starts0 + 1
            and 0 < swim.get_editor_property("AttackCool") < 1.5, cool=round(swim.get_editor_property("AttackCool"), 2))
        yield from await_value(lambda: swim.get_editor_property("AttackStarts") > starts0 + 1, 15, "No shark after the pause")
        say("after the pause a shark surfaces again", swim.get_editor_property("AttackPhase") == 1
            and swim.get_editor_property("AttackCool") == 0)
        # out of the water: it waits `linger` s where the swimmer went ashore and gives up
        stand(u.Vector(bank.x, bank.y, gz + half + 5))
        yield from await_value(lambda: swim.get_editor_property("Phase") == DRY, 5, "The swimmer did not leave the water")
        left_at = u.GameplayStatics.get_time_seconds(world)
        yield from await_value(lambda: swim.get_editor_property("AttackGiven") > given0, attack["linger"] + 6, "The shark did not give up")
        waited = u.GameplayStatics.get_time_seconds(world) - left_at
        say("ashore: it gives up after linger s, no bite", swim.get_editor_property("AttackBites") == bites0 + 1
            and attack["linger"] - 0.3 < waited < attack["linger"] + 1.0 and swim.get_editor_property("AttackPhase") == 2,
            waitedS=round(waited, 2))
        yield from await_value(lambda: swim.get_editor_property("AttackPhase") == 0, 6, "The given-up shark did not sink")
        swim.set_editor_properties({"AttackOn": False, "AttackTest": False})
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_SHARK_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_RIVER_SHARK_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_RIVER_SHARK_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
