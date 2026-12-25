"""#2900: the dust tufts are visible and a bite's crumb lands on the top under the held food, in PIE on L_Lunden.

1. Dust: with the automatic dust stopped, one dust spot (the web's dust.amount) at a dust candidate on the entry level.
   With a GPU a fixed camera 120 cm over it takes the empty floor and the tuft; the tuft must change a clear patch of
   pixels round the spot (M_LundenMessDust was translucent and far too faint: no visible change from above).
2. Bites through BP_LundenMess.BiteCrumb (src/mess.js fromEvent 'bite'): held over the dining table the crumb lies on the
   table (Surf 2, the table's height, under the held point), over the kitchen worktop on the worktop (Surf 3), held more
   than 75 cm over the table or over open floor at the eater's feet (Surf 0); each is LIFE_MESS.per.bite.
3. The crumbs are saved with their surface.
Writes Saved/MessLook2900/result.json (+ PNGs with a GPU); logs LUNDEN_MESS_LOOK_TEST_OK.
"""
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

MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
SPEC = MEASURE["mess"]
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "MessLook2900"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
FLOOR = min(c["at"][2] for c in SPEC["candidates"])  # the entry level's floor
TOPS = [(s["min"]["unreal"], s["max"]["unreal"]) for s in MEASURE["carry"]["surfaces"]]
HOME = [t for t in TOPS if 0 <= t[0][0] and t[1][0] <= 575 and 0 <= t[0][1] and t[1][1] <= 1270]  # (src/mess.js box, cm)
BITE = SPEC["per"]["bite"]
W, H = 480, 300  # (the pixel check and the pictures: half the usual size is enough to see a 19 cm tuft)


def one(world, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(found) != 1:
        raise RuntimeError(f"Expected a single {tag}: {len(found)}")
    return found[0]


def need(condition, label):
    if not condition:
        raise RuntimeError(label)


def until(get, deadline, label):
    while time.monotonic() < deadline:
        outcome = get()
        if outcome:
            return outcome
        yield
    raise RuntimeError(label)


def seconds(world, duration):
    end = u.GameplayStatics.get_time_seconds(world) + duration
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= end, time.monotonic() + 60, "PIE clock stalled")


def photo(world, where, target, name):
    """A capture from `where` at `target`; returns its pixels (r, g, b) row by row."""
    view = one(world, "test:2900-look-camera")
    view.set_actor_location_and_rotation(where, u.MathLibrary.find_look_at_rotation(where, target), False, True)
    comp = view.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, W, H, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    comp.set_editor_properties({"texture_target": rt, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": [view, pawn], "fov_angle": 60.0})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, rt, OUT, name, W, H)
    return [(c.r, c.g, c.b) for c in u.RenderingLibrary.read_render_target(world, rt)]


def changed(before, after, box, threshold=18):
    """Pixels in box (x0, y0, x1, y1) whose summed channel change exceeds threshold, and the mean luminance change."""
    x0, y0, x1, y1 = box
    n, total, delta = 0, 0, 0.0
    for y in range(y0, y1):
        for x in range(x0, x1):
            a, b = before[y * W + x], after[y * W + x]
            d = sum(abs(p - q) for p, q in zip(a, b))
            total += 1
            delta += (sum(b) - sum(a)) / 3
            n += d > threshold
    return n, total, delta / total


def wall_gap(x, y, seg):
    """The distance (cm) from (x, y) to a wall segment [ax, ay, bx, by] (src/mess.js segDist)."""
    ax, ay, bx, by = seg[:4]
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy))) if dx or dy else 0.0
    return ((x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2) ** .5


def top_under(x, y, z):
    """The test's own reading of src/mess.js surfaceUnder(pos, 0.75): the highest top within 75 cm under (x, y, z)."""
    under = [lo[2] for lo, hi in TOPS if lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1] and z - 75 <= lo[2] <= z + 5]
    return max(under) if under else None


u.AutomationScheduler.set_latent_command_timeout(400)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Compose L_Lunden first")
    hand_cls = u.load_class(None, HAND)
    need(hand_cls, "Build the hand first")
    library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:2900-look-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    checked = []
    report = {"engine": u.SystemLibrary.get_engine_version(), "checks": checked}

    def check(label, condition, **more):
        need(condition, f"{label} {more}")
        checked.append(label)

    def profile_call(method, *args):
        return library.call_method(method, (*args, UWS.get_game_world() or source_world))

    def spots(mess):
        return [{"k": k, "a": round(a, 3), "s": s, "at": [round(v.x, 1), round(v.y, 1), round(v.z, 1)]}
                for k, a, s, v in zip(mess.get_editor_property("Kinds"), mess.get_editor_property("Amts"),
                                      mess.get_editor_property("Surfs"), mess.get_editor_property("Locs"))]

    try:
        prior = profile_call("LoadSave")
        prior.set_editor_property("KitchenValues", {"l1007.coffee.Water": .25})
        need(profile_call("WriteSave", prior), "Could not seed the profile")
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 90
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No production pawn")
        hand = pawn.get_component_by_class(hand_cls)
        mess = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:mess") or [None])[0],
                                deadline, "No mess actor (compose L_Lunden with Level_l1007_mess)")
        yield from until(lambda: hand.get_editor_property("HomeReady") and mess.get_editor_property("Loaded"),
                         deadline, "The hand or the mess did not initialize")
        if RHI:
            one(world, "lunden:sky").call_method("UpdateSky")
        mess.set_editor_property("DustEvery", 100000.0)
        mess.call_method("CleanUp", (True,))
        yield from seconds(world, .3)
        check("no mess at the start", spots(mess) == [])

        # 1. a dust tuft at an entry-level candidate, from a fixed camera 120 cm over it
        # (the entry-level candidate farthest from its walls with nothing over it: open floor, the tuft clear of a wall top)
        cands = [(c["at"], c["room"]) for c in SPEC["candidates"] if abs(c["at"][2] - FLOOR) < 1
                 and not any(lo[0] <= c["at"][0] <= hi[0] and lo[1] <= c["at"][1] <= hi[1] for lo, hi in TOPS)]
        at, room = max(cands, key=lambda c: min(wall_gap(c[0][0], c[0][1], w) for w in MEASURE["drawings"]["walls"][0]))
        spot = u.Vector(*at)
        eye, aim = spot + u.Vector(5, 5, 120), spot
        report["dust"] = {"at": list(at), "amount": SPEC["dust"]["amount"], "eye": [eye.x, eye.y, eye.z]}
        empty = photo(world, eye, aim, "dust-empty") if RHI else None
        made = mess.call_method("AddMess", (1, spot, SPEC["dust"]["amount"], room, 0))
        yield from seconds(world, .3)
        check("a dust spot is made", made >= 0 and [s["k"] for s in spots(mess)] == [1], spots=spots(mess))
        plane = mess.get_editor_property("Pool")[mess.get_editor_property("PoolStart")[1]]
        report["dustPlane"] = {"hidden": plane.get_editor_property("hidden"), "at": str(plane.get_actor_location()),
                               "scale": str(plane.get_actor_scale3d()),
                               "material": plane.static_mesh_component.get_material(0).get_path_name(),
                               "blend": str(plane.static_mesh_component.get_material(0).get_editor_property("blend_mode"))}
        check("the dust plane is drawn, masked (lit)", not report["dustPlane"]["hidden"]
              and "BLEND_MASKED" in report["dustPlane"]["blend"], plane=report["dustPlane"])
        if RHI:
            dusty = photo(world, eye, aim, "dust-floor")
            # the tuft is about 19 cm wide: at 120 cm with a 60-degree view that is ~ 0.13 of the width, ~ 62 px of 480
            centre = (W // 2 - 30, H // 2 - 30, W // 2 + 30, H // 2 + 30)
            n, total, shade = changed(empty, dusty, centre)
            far = changed(empty, dusty, (0, 0, 60, 60))
            report["dustPixels"] = {"changed": n, "of": total, "meanLuminanceChange": round(shade, 1), "corner": far[0]}
            check("the dust tuft is visible: a clear patch round the spot changes, darker; the corner does not",
                  n >= 0.2 * total and shade < -4 and far[0] <= 0.02 * far[1], pixels=report["dustPixels"])
        mess.call_method("CleanUp", (True,))
        yield from seconds(world, .3)

        # 2. bites: over the dining table, over the worktop, too high over the table, over open floor
        table = max((t for t in HOME if 70 < t[0][2] - FLOOR < 80), key=lambda t: (t[1][0] - t[0][0]) * (t[1][1] - t[0][1]))
        worktop = max((t for t in HOME if abs(t[0][2] - (FLOOR + 93)) < 3), key=lambda t: (t[1][0] - t[0][0]) * (t[1][1] - t[0][1]))
        feet = u.Vector(at[0], at[1], FLOOR)
        cases = []
        for label, (lo, hi), up, surf in (("table", table, 45, 2), ("worktop", worktop, 40, 3), ("too high", table, 80, 0)):
            cx, cy = (lo[0] + hi[0]) / 2 + (12 if surf == 3 else 0), (lo[1] + hi[1]) / 2
            cases.append((label, u.Vector(cx, cy, lo[2] + up), surf))
        cases.append(("over open floor", u.Vector(at[0], at[1], FLOOR + 120), 0))
        need(top_under(at[0], at[1], FLOOR + 120) is None, "The dust candidate has a top over it")
        report["bites"] = []
        for label, held, surf in cases:
            before = len(spots(mess))
            got = mess.call_method("BiteCrumb", (held, feet))
            s = spots(mess)
            new = s[got] if 0 <= got < len(s) else None
            report["bites"].append({"case": label, "held": [held.x, held.y, held.z], "spot": new})
            expect_z = top_under(held.x, held.y, held.z)
            if surf:
                check(f"#2900: a bite over the {label} drops its crumb there (Surf {surf}, the top's height, under the food)",
                      new is not None and len(s) == before + 1 and new["s"] == surf and expect_z is not None
                      and abs(new["at"][2] - expect_z) < .2 and abs(new["at"][0] - held.x) < .2
                      and abs(new["at"][1] - held.y) < .2 and abs(new["a"] - BITE) < .001, spot=new, expect=expect_z)
            else:
                check(f"#2900: a bite {label} drops its crumb at the feet (Surf 0)",
                      new is not None and new["s"] == 0 and abs(new["at"][2] - FLOOR) < .2
                      and abs(new["at"][0] - feet.x) < 17 and abs(new["at"][1] - feet.y) < 17, spot=new)
        saved = u.GameplayStatics.load_game_from_slot(profile_call("SlotName"), 0)
        values = dict(saved.get_editor_property("KitchenValues"))
        surfs = sorted(round(values.get(f"l1007.mess.{i}.s", -1)) for i in range(int(values.get("l1007.mess.n", 0))))
        check("#2900: the crumbs are saved with their surface", surfs == sorted(s["s"] for s in spots(mess)), saved=surfs)
        if RHI:
            lo, hi = table
            c = u.Vector((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])
            photo(world, c + u.Vector(-55, 55, 60), c, "bite-crumb-table")
        report["tableView"] = {"eye": [c.x - 55, c.y + 55, c.z + 60], "at": [c.x, c.y, c.z]}
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_MESS_LOOK_TEST " + json.dumps(report))
        u.log("LUNDEN_MESS_LOOK_TEST_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
