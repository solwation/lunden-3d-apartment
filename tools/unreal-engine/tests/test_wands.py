"""Take a star wand off its hook in Sovrum 3, do magic at a wall and at the Nerf target, hang it back (#3063).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_wands.

PIE on L_Lunden, real input:
1. E on wand 0's hook takes it (the take pling at 1.4); the Nerf target rises while it is held (`hitsTarget`).
2. A left click at a wall 1.5-4 m away: the pling at a pitch 1-1.6, 18 sparkles from the star in the wand's colour mixed
   with white that rise, fall and fade (Sparkles.burst / update), the wave (Wand.tick), the magic: star decals of the
   magic colours at MARKS.kinds.star size on the wall round the hit (Marks.magic), the statistics counter `magic`.
   A second click inside TOYS.wands.cooldown does nothing new. #3245: 2-3 magic butterflies in the magic colours
   flutter round the hit (Flutter.spawn / update), fading in; the ones at the target go when it sinks.
3. Looking round faster than TOYS.wands.swing rad/s waves it with 27 sparkles (Holdable.update, burst k 1.5).
4. A click at the target's face scores (Target.hit from the eye), its star rides with the target.
5. E on the empty hook hangs it back (the put pling at 0.9); the target sinks and its stars go.
Pictures under Saved/Wands3063 when rendering.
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
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Wands3063"
P = json.loads((REPO / "tools/unreal-engine/nerf-params.json").read_text(encoding="utf-8"))
W = P["wands"]
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(480)


def xyz(v):
    return [round(v.x, 3), round(v.y, 3), round(v.z, 3)]


def lin(c):
    x = c / 255
    return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4


def rgb(h):
    return (lin(h >> 16 & 255), lin(h >> 8 & 255), lin(h & 255))


@u.AutomationScheduler.add_latent_command
def wands():
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed map is required")
    for sky in u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")):
        for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
            sky.set_editor_property(name, value)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 460
    result = {"engine": u.SystemLibrary.get_engine_version(), "play": [], "shots": {}}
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

    def key(name, settle=.25):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", player)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", player)
        yield from frames(settle)

    def prop(name):
        return ctrl.get_editor_property(name)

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
            "location": xyz(cam.get_camera_location()), "rotation": [round(cam.get_camera_rotation().pitch, 3), round(cam.get_camera_rotation().yaw, 3)],
            "fov": cam.get_fov_angle()}}

    def ground_under(x, y, top):
        hit = u.SystemLibrary.line_trace_single(game, u.Vector(x, y, top), u.Vector(x, y, top - 600), u.TraceTypeQuery.ECC_VISIBILITY, False,
                                               [pawn], u.DrawDebugTrace.NONE, True)
        hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
        parts = hit.to_tuple() if hit else None
        return parts[4].z if parts and parts[0] else top - 600

    def stand(feet, look_at):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(feet + u.Vector(0, 0, half + 3), False, True):
            raise RuntimeError(f"Could not stand at {xyz(feet)}")
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), look_at))
        yield from frames(.3)

    def held():
        return hand.get_editor_property("Held")

    def click(settle):
        asked = prop("Asks")
        yield from key("LeftMouseButton", settle)
        if prop("Asks") == asked:
            result["injectedClickRetries"] = result.get("injectedClickRetries", 0) + 1
            yield from key("LeftMouseButton", settle)

    def live_sparks():
        return [i for i, life in enumerate(prop("SparkLife")) if life > 0]

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller") if game else []
            if pawn and ctrls and len(ctrls[0].get_editor_property("Wands")) == 3 and len(ctrls[0].get_editor_property("SparkMids")) == 80:
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        player = pawn.get_controller()
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        while not hand.get_editor_property("HomeReady"):
            yield from wait("the hand's homes")
        pc = player
        stats = next((x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C"), None)
        counted = lambda: int(stats.call_method("LoadStats").get_editor_property("Counters").get("magic", 0)) if stats else -1  # noqa: E731
        magic0 = counted()
        wand = prop("Wands")[0]
        index = list(hand.get_editor_property("ItemTags")).index("furn_wand_0")
        home = wand.get_actor_transform()
        star_home = home.transform_location(prop("StarLocal"))
        result["wand"] = {"at": xyz(home.translation), "star": xyz(star_home)}
        # the star (wandModel: y 0.33 m) straight above the wand's foot: on its hook the web's wand hangs upright (home rot y only)
        if abs(star_home.z - home.translation.z - 33) > 0.5 or abs(star_home.x - home.translation.x) + abs(star_home.y - home.translation.y) > 0.5:
            raise RuntimeError(f"StarLocal must be the wand's star: {result['wand']}")

        # 1. E takes wand 0
        at = wand.get_actor_location() + u.Vector(0, 0, 20)  # (mid-stick)
        feet = u.Vector(at.x - 90, at.y, ground_under(at.x - 90, at.y, at.z + 30))
        yield from stand(feet, at)
        yield from photo("hook")
        plings = prop("WandPlings")
        yield from key("E")
        if held() != index:
            eye = player.player_camera_manager.get_camera_location()
            hit = u.SystemLibrary.line_trace_single(game, eye, eye + (at - eye) * 2, u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn],
                                                   u.DrawDebugTrace.NONE, True)
            hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
            t = hit.to_tuple() if hit else None
            raise RuntimeError(f"E must take wand 0: held {held()} (wand {index}), eye {xyz(eye)}, at {xyz(at)}, "
                               f"looked at {t[9].get_actor_label() if t and t[9] else None} {xyz(t[4]) if t else None}, "
                               f"wand {wand.get_actor_label()} {wand.get_class().get_name()} at {xyz(wand.get_actor_location())}, "
                               f"aimed {hand.get_editor_property('Aimed') if 'Aimed' in str(hand.get_class()) else None}")
        yield from frames(.8)
        if prop("WandPlings") != plings + 1 or prop("K") < 0.999:
            raise RuntimeError(f"Taking a wand must pling and raise the target: plings {prop('WandPlings') - plings}, K {prop('K')}")
        result["play"].append({"step": "take", "held": held(), "K": prop("K")})

        # 2. a click at a wall
        eye = player.player_camera_manager.get_camera_location()
        wall = None
        for yaw in range(0, 360, 30):
            ahead = u.Rotator(yaw=yaw, pitch=0, roll=0).get_forward_vector()
            hit = u.SystemLibrary.line_trace_single(game, eye, eye + ahead * 400, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                   [pawn, wand], u.DrawDebugTrace.NONE, True)
            hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
            t = hit.to_tuple() if hit else None
            if t and t[0] and t[9] and 150 < (t[4] - eye).length() < 400 and abs(t[7].z) < 0.2 and \
                    t[9].root_component.get_editor_property("mobility") != u.ComponentMobility.MOVABLE:
                wall = (yaw, t[4], t[9].get_actor_label())
                break
        if not wall:
            raise RuntimeError("No wall of the room in reach for the magic")
        player.set_control_rotation(u.Rotator(yaw=wall[0], pitch=-5, roll=0))
        yield from frames(1.6)  # (turning there at once is a fast look: its wave's sparkles die first)
        before = {k: prop(k) for k in ("Waved", "Sparkled", "Magics", "StarsMade", "Flutters")}
        magic0 = counted()
        marks0 = len(prop("Marks"))
        yield from click(.05)
        yield from frames(.12)
        sparks = live_sparks()
        cols = prop("SparkCol")
        want = rgb(W["colors"][0])
        spark_rows = []
        for i in sparks[:5]:
            c = cols[i]
            spark_rows.append([round(c.r, 3), round(c.g, 3), round(c.b, 3)])
        tones = prop("LastPlingPitch")
        made = prop("StarsMade") - before["StarsMade"]
        stars = list(prop("Marks"))[marks0:]
        star_rows = []
        magic_cols = [rgb(h) for h in P["wands"]["magic"]["colors"]]
        for m in stars:
            mid = m.get_decal_material()
            c = mid.get_vector_parameter_value("Color")
            size = m.get_editor_property("decal_size")
            star_rows.append({"at": xyz(m.get_world_location()), "side": round(size.y * 2, 2),
                              "colour": min(range(4), key=lambda k: sum(abs(a - b) for a, b in zip((c.r, c.g, c.b), magic_cols[k])))})
        row = {"step": "magic", "wall": [wall[0], xyz(wall[1]), wall[2]], "waved": prop("Waved") - before["Waved"],
               "sparkled": prop("Sparkled") - before["Sparkled"], "liveSparks": len(sparks), "sparkColours": spark_rows,
               "pitch": round(tones, 3), "magics": prop("Magics") - before["Magics"], "stars": made, "starRows": star_rows,
               "waveK": round(prop("WaveK"), 3), "magicCounter": counted() - magic0}
        result["play"].append(row)
        side = W["star"]["size"] * 100
        if row["waved"] != 1 or row["sparkled"] != 18 or not (14 <= len(sparks) <= 18) or not (1 <= tones <= 1.6) or row["magics"] != 1 \
                or not (1 <= made <= W["magic"]["stars"]) or not all(0.75 * side - 0.05 <= s["side"] <= 1.25 * side + 0.05 for s in star_rows) \
                or row["waveK"] <= 0 or row["magicCounter"] != 1 \
                or any(not all(w - 2e-3 <= x <= 1.001 for w, x in zip(want, c)) for c in spark_rows):
            raise RuntimeError(f"A click with a wand must do magic: {row}")
        # #3245: the magic butterflies round the hit
        row["flutters"] = prop("Flutters") - before["Flutters"]
        pool = len(prop("FlyActors"))  # (the newest slots: an earlier fast look may have done magic too)
        flies = [(prop("FlyNext") - 1 - k) % pool for k in range(max(0, row["flutters"]))]
        hidden = [i for i in flies if prop("FlyActors")[i].get_editor_property("hidden")]
        fly_cols = [prop("FlyMids")[i].get_vector_parameter_value("Color") for i in flies]
        fly_rows = [{"off": round((prop("FlyActors")[i].get_actor_location() - wall[1]).length(), 1),
                     "fade": round(prop("FlyMids")[i].get_scalar_parameter_value("Fade"), 3),
                     "colour": min(range(4), key=lambda k, c=c: sum(abs(a - b) for a, b in zip((c.r, c.g, c.b), magic_cols[k])))}
                    for i, c in zip(flies, fly_cols)]
        row["flies"] = fly_rows
        if not (2 <= row["flutters"] <= 3) or hidden or any(not (2 <= f["off"] <= 32) or not (0 < f["fade"] <= 1)
                                                                                 for f in fly_rows):
            raise RuntimeError(f"Magic must send 2-3 butterflies fluttering round the hit: {row['flutters']} {fly_rows}")
        fly_at = [prop("FlyActors")[i].get_actor_location() for i in flies]
        # sparkles rise and fall: one followed for a while
        first = sparks[0]
        p0 = prop("SparkPos")[first]
        yield from photo("magic")
        yield from frames(.3)
        p1 = prop("SparkPos")[first]
        row["sparkMoved"] = round((p1 - p0).length(), 2)
        row["flyMoved"] = [round((prop("FlyActors")[i].get_actor_location() - a).length(), 2) for i, a in zip(flies, fly_at)]
        if not all(d > 0.5 for d in row["flyMoved"]):
            raise RuntimeError(f"The butterflies must circle the spot: {row['flyMoved']}")
        # inside the cooldown: nothing new
        yield from frames(.4)
        waved = prop("Waved")
        ctrl.call_method("FireHeld", (wand, True))
        inside = ctrl.call_method("FireHeld", (wand, True))
        if prop("Waved") != waved + 1 or not inside:
            raise RuntimeError(f"A second click inside the cooldown must do nothing new: waved {prop('Waved') - waved}")
        yield from frames(1.6)
        if live_sparks():
            raise RuntimeError(f"The sparkles must be gone after their life: {len(live_sparks())}")
        result["play"].append({"step": "cooldown", "waved": prop("Waved") - waved, "sparkMoved": row["sparkMoved"]})
        # #3245: a close look at the butterflies, 70 cm off the wall
        away = u.Vector(eye.x - wall[1].x, eye.y - wall[1].y, 0)
        away = away * (70 / max(away.length(), 1e-3))
        near = wall[1] + away
        yield from stand(u.Vector(near.x, near.y, ground_under(near.x, near.y, wall[1].z + 50)), wall[1])
        yield from photo("butterflies")

        # 3. a fast look waves it
        waved, sparkled = prop("Waved"), prop("Sparkled")
        rot = player.get_control_rotation()
        for k in range(1, 4):
            player.set_control_rotation(u.Rotator(yaw=rot.yaw + 40 * k, pitch=rot.pitch, roll=0))
            yield
        yield from frames(.2)
        result["play"].append({"step": "swing", "waved": prop("Waved") - waved, "sparkled": prop("Sparkled") - sparkled})
        if prop("Waved") - waved < 1 or (prop("Sparkled") - sparkled) % 27:
            raise RuntimeError(f"Looking round fast must wave the wand with 27 sparkles: {result['play'][-1]}")

        # 4. magic at the target's face
        centre, normal = prop("FaceCentre"), prop("FaceNormal")
        spot = centre + normal * 300
        yield from stand(u.Vector(spot.x, spot.y, ground_under(spot.x, spot.y, centre.z + 200)), centre)
        yield from frames(.5)
        hits = prop("TargetHits")
        tm = len(prop("TargetMarks"))
        yield from click(.3)
        row = {"step": "target", "hits": prop("TargetHits") - hits, "points": prop("LastPoints"), "targetMarks": len(prop("TargetMarks")) - tm}
        result["play"].append(row)
        if row["hits"] != 1 or row["points"] <= 0 or row["targetMarks"] < 1:
            raise RuntimeError(f"Magic at the target must score and leave a star on it: {row}")
        yield from photo("target")
        riding = [i for i, r in enumerate(prop("FlyRide")) if r]
        row["ridingFlies"] = len(riding)
        if len(riding) < 2:
            raise RuntimeError(f"Magic at the target must send its butterflies there: {row}")

        # 5. back to the hook
        yield from stand(feet, home.translation)
        plings = prop("WandPlings")
        yield from key("E")
        if held() != -1 or (wand.get_actor_location() - home.translation).length() > 0.5:
            raise RuntimeError(f"E must hang the wand back: held {held()}, at {xyz(wand.get_actor_location())} vs {xyz(home.translation)}")
        yield from frames(.8)
        if prop("WandPlings") != plings + 1 or prop("K") > 0.001 or prop("TargetMarks"):
            raise RuntimeError(f"Hanging it back must pling, sink the target and drop its stars: plings {prop('WandPlings') - plings}, "
                               f"K {prop('K')}, marks {len(prop('TargetMarks'))}")
        gone = [i for i in riding if prop("FlyLife")[i] > 0 or prop("FlyRide")[i] or not prop("FlyActors")[i].get_editor_property("hidden")]
        if gone:
            raise RuntimeError(f"The target's butterflies must go as it sinks: {gone}")
        result["play"].append({"step": "back", "K": prop("K")})
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_WANDS_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
