"""#2659: pet a paddock pony with the ordinary E key, and the ponies' hay under the shelter roof.

PIE on L_Lunden at a fixed summer noon. The player stands beside Zoey and every pat is the real E press (Input.+key E,
the same press the keyboard gives) aimed with the player's view at the pony (BPC_LundenHand.TryUse -> pony_hand.py):
1. While she walks her sampled day, E pats her: the patrol waits (cursor and position held), the pet clip plays, her body
   turns to the visitor at the web's turn rate, a fresh pat counts once, discovers her (`pony:Zoey`), whinnies and sends
   the hearts up; a second E during the pat renews it without counting again. When it runs out she turns back to the
   sample's heading and walks on.
2. At the shelter's hay (her sampled walk to her own box, src/paddockfeed.js): she stands at her box facing it with the
   graze clip while the hay goes down at PADDOCK.feed.rate a second and the hay actor's height follows it; a pat pauses
   the eating, which goes on after it; run empty, the box is refilled refillSeconds later.
Pictures (with an RHI) of the pat with its hearts and of the ponies at the hay, from the player's own view.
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

HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
MAP = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/PaddockPetting2659"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
PET_GAIT, GRAZE_GAIT = 3, 2
u.AutomationScheduler.set_latent_command_timeout(900)


def xyz(p):
    return [round(p.x, 1), round(p.y, 1), round(p.z, 1)]


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


@u.AutomationScheduler.add_latent_command
def paddock_petting():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["paddockPonies"]
    feed, pat = spec["feed"], spec["pet"]
    rows = {row["name"]: row for row in spec["ponies"]}
    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not world:
        raise RuntimeError("Could not load the normal player map")
    sky = one(world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    saved = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "pet": pat, "feedRules": {k: feed[k] for k in
              ("rate", "empty", "refillSeconds")}, "checks": {}, "shots": {}}
    until = time.monotonic() + 840

    def wait(reason="the paddock petting test"):
        if time.monotonic() > until:
            raise RuntimeError("Timed out in " + reason)
        yield

    def check(name, ok, detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        u.log(f"LUNDEN_PADDOCK_PET {name} {json.dumps(result['checks'][name])}")
        if not ok:
            raise RuntimeError(f"{name}: {detail}")

    try:
        LEVELS.editor_request_begin_play()
        first = rows["Zoey"]["frames"][0]["cm"]
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and pawn.get_controller():
                break
            yield from wait("starting the game")
        pawn.set_actor_location(u.Vector(first[0], first[1] - 1500, first[2] + 200), False, True)
        while True:
            hand = pawn.get_component_by_class(u.load_class(None, HAND))
            patrol = one(game, "paddock-pony-patrol:Zoey")
            if hand and hand.get_editor_property("HomeReady") and patrol and patrol.get_editor_property("Hay"):
                break
            yield from wait("the paddock and its hay streaming in")
        control = pawn.get_controller()
        camera = control.player_camera_manager
        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", control)
        pony = patrol.get_editor_property("Bird")
        other = one(game, "paddock-pony-patrol:Princess")
        for each in (patrol, other):  # #2660: the pats and the hay are checked on the local cursor and hay clock
            each.set_editor_property("ClockDriven", False)
            each.set_editor_property("Curiosity", False)  # #2950: the pats are checked on the baked day
        hay = patrol.get_editor_property("Hay")
        frames = rows["Zoey"]["frames"]

        def get(name):
            return patrol.get_editor_property(name)

        def clock():
            return u.GameplayStatics.get_time_seconds(game)

        def seconds(count):
            end = clock() + count
            while clock() < end:
                yield from wait()

        def press(key="E"):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", control)
            yield from wait()
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", control)
            yield from wait()

        def ground(x, y, z):
            hit = u.SystemLibrary.line_trace_single(game, u.Vector(x, y, z + 300), u.Vector(x, y, z - 300),
                                                    u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn, patrol, other],
                                                    u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            parts = hit.to_tuple() if hit else None
            return parts[5].z if parts and parts[0] else z

        def nose(actor):
            yaw = math.radians(actor.get_actor_rotation().yaw + 90)  # Interchange: the web's nose is local +Y
            return u.Vector(math.cos(yaw), math.sin(yaw), 0)

        def stand_beside(distance=165, side=1):
            """Beside the pony (its right with side 1, its left with -1, then round it) where the view reaches its
            pick box with nothing in between."""
            at, n = pony.get_actor_location(), nose(pony)
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            for turn in (0, 30, -30, 60, -60, 120, -120, 180):
                a = math.atan2(n.x * side, -n.y * side) + math.radians(turn)
                x, y = at.x + distance * math.cos(a), at.y + distance * math.sin(a)
                z = ground(x, y, at.z)
                eye = u.Vector(x, y, z + 160)
                hit = u.SystemLibrary.line_trace_single(game, eye, pick_centre(), u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                        [pawn], u.DrawDebugTrace.NONE, True)
                if isinstance(hit, tuple):
                    hit = hit[-1] if hit[0] else None
                parts = hit.to_tuple() if hit else None
                if abs(z - at.z) < 60 and parts and parts[0] and parts[9] == patrol:
                    pawn.set_actor_location(u.Vector(x, y, z + half + 3), False, True)
                    pawn.character_movement.stop_movement_immediately()
                    result.setdefault("stands", []).append({"turn": turn, "side": side, "cm": [round(x), round(y), round(z)]})
                    return
            raise RuntimeError(f"No clear place beside the pony at {xyz(at)}")

        def step_back(extra):
            """For a picture: the player a little further back from the pony (the pat is already given), where the
            view still reaches the pony; returns where it stood."""
            was = pawn.get_actor_location()
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            centre = pony.get_actor_location()
            away = was - centre
            base = math.atan2(away.y, away.x)
            for distance in (extra, extra * 0.6):
                for turn in (0, 20, -20, 40, -40):
                    a = base + math.radians(turn)
                    r = math.hypot(away.x, away.y) + distance
                    x, y = centre.x + r * math.cos(a), centre.y + r * math.sin(a)
                    z = ground(x, y, was.z - half)
                    eye = u.Vector(x, y, z + 160)
                    hit = u.SystemLibrary.line_trace_single(game, eye, centre + u.Vector(0, 0, 90),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn],
                                                            u.DrawDebugTrace.NONE, True)
                    if isinstance(hit, tuple):
                        hit = hit[-1] if hit[0] else None
                    parts = hit.to_tuple() if hit else None
                    if parts and parts[0] and parts[9] == patrol and abs(z - (was.z - half)) < 60:
                        pawn.set_actor_location(u.Vector(x, y, z + half + 3), False, True)
                        return was
            return was

        def aim(target):
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))

        def pick_centre():
            return pony.get_actor_location() + nose(pony) * pat["pickAheadCm"] + u.Vector(0, 0, pat["pickLiftCm"])

        def facing(target):
            d = target - pony.get_actor_location()
            d.z = 0
            return u.Vector.dot(nose(pony), d) / max(d.length(), 1)

        def photograph(name):
            yield from seconds(0.1)
            if not RHI:
                return
            RESULTS.mkdir(parents=True, exist_ok=True)
            path = RESULTS / (name + ".png")
            path.unlink(missing_ok=True)
            # #2950: the game clock (nearly) stands while the viewport is captured, so a slow capture does not eat the pat
            u.GameplayStatics.set_global_time_dilation(game, 0.0001)
            expected = viewport_capture.request(game, path, control)
            while not path.is_file() or path.stat().st_size < 32:
                yield from wait("capturing " + name)
            u.GameplayStatics.set_global_time_dilation(game, 1.0)
            view = camera.get_camera_rotation()
            result["shots"][name] = {"size": viewport_capture.verify(path, expected), "eyeCm": xyz(camera.get_camera_location()),
                                     "yaw": round(view.yaw, 2), "pitch": round(view.pitch, 2), "fov": round(camera.get_fov_angle(), 2),
                                     "ponyCm": xyz(pony.get_actor_location())}

        # 1. a pat while she walks her sampled day
        shelter = feed["slots"][0]["cm"]  # (out in the field, clear of the shelter's walls for the pictures)
        walk = next(i for i in range(10, len(frames) - 20) if all(f["gait"] == "walk" for f in frames[i:i + 20])
                    and math.hypot(frames[i]["cm"][0] - shelter[0], frames[i]["cm"][1] - shelter[1]) > 1500)
        other.set_editor_property("Rate", 0.0)
        patrol.set_editor_property("Cursor", float(walk))
        yield from seconds(0.5)
        stand_beside()
        yield from seconds(0.2)
        aim(pick_centre())
        start = {"cursor": get("Cursor"), "at": pony.get_actor_location()}
        eye = camera.get_camera_location()
        yield from press()
        yield from seconds(0.25)
        hearts = [h for h in get("Hearts") if not h.get_editor_property("hidden")]
        check("pat-starts", get("PetT") > 0 and get("Pets") == 1 and get("Discovered") and get("ActiveGait") == PET_GAIT
              and get("HeartsLive") and hearts,
              {"petT": get("PetT"), "pets": get("Pets"), "discovered": get("Discovered"), "id": get("DiscoveryId"),
               "gait": get("ActiveGait"), "heartsShown": len(hearts), "from": xyz(eye)})
        result["hearts"] = [{"cm": xyz(h.get_actor_location()), "scale": round(h.get_actor_scale3d().x, 4),
                             "material": h.static_mesh_component.get_material(0).get_name(),
                             "mesh": h.static_mesh_component.static_mesh.get_name() if h.static_mesh_component.static_mesh else None,
                             "visible": h.static_mesh_component.is_visible()} for h in hearts]
        result["heartVars"] = {k: get(k) for k in ("HeartCm", "HeartLife", "HeartStagger", "HeartScale", "HeartStart", "HeartFade", "HeartT")}
        result["heartVars"]["now"] = clock()
        was = step_back(130)
        aim(pony.get_actor_location() + u.Vector(0, 0, pat["headCm"]["up"] + 10))
        yield from photograph("pet-hearts")
        pawn.set_actor_location(was, False, True)
        held = get("Cursor")
        yield from seconds(0.8)
        moved = (pony.get_actor_location() - start["at"]).length()
        check("patrol-waits", abs(get("Cursor") - held) < 1e-6 and moved < 30,
              {"cursorAtPat": held, "cursorNow": get("Cursor"), "movedCm": round(moved, 1)})
        before = get("PetT")
        aim(pick_centre())
        yield from press()
        yield from seconds(0.05)
        check("second-pat-renews", get("Pets") == 1 and get("PetT") > before,
              {"pets": get("Pets"), "petTBefore": before, "petTAfter": get("PetT")})
        yield from seconds(min(1.6, pat["seconds"] - 0.3))
        check("turned-to-visitor", facing(eye) > 0.9 and get("ActiveGait") == PET_GAIT,
              {"dot": round(facing(eye), 3), "gait": get("ActiveGait")})
        was = step_back(130)
        aim(pony.get_actor_location() + u.Vector(0, 0, 90))
        yield from photograph("pet-turned")
        pawn.set_actor_location(was, False, True)
        end = clock() + pat["seconds"] + 180 / pat["turnDegrees"] + 2
        while (get("PetT") > 0 or get("Returning")) and clock() < end:
            yield from wait("the pat ending")
        resumed = get("Cursor")
        yield from seconds(1.0)
        check("walks-on", get("PetT") <= 0 and not get("Returning") and get("Cursor") > resumed + 3
              and get("ActiveGait") != PET_GAIT,
              {"cursorAfter": resumed, "cursorNow": get("Cursor"), "gait": get("ActiveGait")})

        # 2. her sampled walk to her own hay box under the shelter roof
        # (#2961: the first sample that eats on the built patrol: a sampled portion at a box the shared clock's hay has
        # left empty stands idle there instead)
        feeds = list(get("Feeds"))
        meal = next(i for i in range(len(feeds) - 10) if all(f >= 0 for f in feeds[i:i + 10]))
        slot = feed["slots"][feeds[meal]]
        hay_at = u.Vector(*slot["cm"])
        check("hay-in-place", (hay.get_actor_location() - hay_at).length() < 2,
              {"tag": slot["id"], "actorCm": xyz(hay.get_actor_location()), "exportCm": slot["cm"]})
        patrol.set_editor_properties({"HayAmount": 1.0, "HayRefillAt": -1.0, "Cursor": float(meal + 5)})
        yield from seconds(0.3)
        stand_beside(165, -1)
        yield from seconds(0.2)
        aim(hay_at + u.Vector(0, 0, 20))
        a0, t0 = get("HayAmount"), clock()
        yield from seconds(3.0)
        a1, t1 = get("HayAmount"), clock()
        rate = (a0 - a1) / (t1 - t0)
        reach = (pony.get_actor_location() - hay_at)
        reach.z = 0
        check("eats-at-its-box", abs(rate - feed["rate"]) < 0.15 * feed["rate"] and get("ActiveGait") == GRAZE_GAIT
              and facing(hay_at) > 0.9 and 60 < reach.length() < 150
              and abs(hay.get_actor_scale3d().z - a1) < 0.02,
              {"ratePerS": round(rate, 4), "webRate": feed["rate"], "gait": get("ActiveGait"), "dot": round(facing(hay_at), 3),
               "hayDistanceCm": round(reach.length(), 1), "amount": round(a1, 3), "hayScaleZ": round(hay.get_actor_scale3d().z, 3)})
        yield from photograph("feeding")
        aim(pick_centre())
        yield from press()
        a2 = get("HayAmount")
        yield from seconds(1.0)
        stats = u.GameplayStatics.get_player_controller(EDITOR.get_game_world(), 0).get_component_by_class(
            u.load_class(None, "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"))
        counted = {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()}
        check("pats-count", counted.get("ponyPets") == 2, {"ponyPets": counted.get("ponyPets")})  # (#2876: not the renewed one)
        check("pat-pauses-eating", get("PetT") > 0 and abs(get("HayAmount") - a2) < 1e-6 and get("Pets") == 2,
              {"amountAtPat": round(a2, 4), "amountNow": round(get("HayAmount"), 4), "pets": get("Pets")})
        end = clock() + pat["seconds"] + 180 / pat["turnDegrees"] + 2
        while (get("PetT") > 0 or get("Returning")) and clock() < end:
            yield from wait("the pat at the hay ending")
        patrol.set_editor_property("HayAmount", feed["empty"] + 0.005)
        a3 = get("HayAmount")
        end = clock() + 6
        while get("HayRefillAt") < 0 and clock() < end:
            yield from wait("the hay running empty")
        refill_in = get("HayRefillAt") - clock()
        check("eats-on-and-runs-empty", get("HayAmount") <= feed["empty"] and abs(refill_in - feed["refillSeconds"]) < 2,
              {"amountBefore": round(a3, 4), "amount": round(get("HayAmount"), 4), "refillInS": round(refill_in, 2)})
        patrol.set_editor_property("HayRefillAt", clock() + 0.5)  # (fast-forward the 120 s wait)
        yield from seconds(0.8)
        # (refilled to 1; she is still at her sampled portion, so she eats on from the full box)
        check("refilled", get("HayAmount") > 0.9 and get("HayRefillAt") < 0 and abs(hay.get_actor_scale3d().z - get("HayAmount")) < 0.02,
              {"amount": get("HayAmount"), "hayScaleZ": round(hay.get_actor_scale3d().z, 3)})
        # #2961: on the baked day (the retraced way back and the shared clock's laps) no pony grazes at a box the
        # previous sample left empty; it stands there (idle) until the refill
        starved = {}
        for name, each in (("Zoey", patrol), ("Princess", other)):
            gaits, eats, hay_day = (list(each.get_editor_property(k)) for k in ("Gaits", "Feeds", "HayAt"))
            starved[name] = {"eatingAtEmpty": sum(1 for i, f in enumerate(eats) if f >= 0 and hay_day[i - 1] <= feed["empty"]),
                             "grazingSamples": sum(1 for i, f in enumerate(eats) if f >= 0 and gaits[i] == GRAZE_GAIT),
                             "standingAtEmpty": sum(1 for i in range(len(eats)) if gaits[i] == 0 and hay_day[i - 1] <= feed["empty"])}
        check("no-eating-from-empty-box", all(r["eatingAtEmpty"] == 0 and r["grazingSamples"] > 0 for r in starved.values()),
              starved)
        # ... and in play: Zoey at such a sample stands at her empty box with the idle clip, the hay not going down
        gaits, hay_day, pony_points = list(get("Gaits")), list(get("HayAt")), list(get("Positions"))
        stand = next(i for i in range(len(gaits) - 5) if all(gaits[k] == 0 and hay_day[k - 1] <= feed["empty"]
                                                               and (pony_points[k] - hay_at).length() < 200 for k in range(i, i + 5)))
        patrol.set_editor_properties({"HayAmount": 0.0, "HayRefillAt": clock() + 100.0, "Cursor": float(stand)})
        yield from seconds(0.4)
        stand_beside(165, -1)
        yield from seconds(0.2)
        aim(hay_at + u.Vector(0, 0, 20))
        yield from seconds(0.4)
        check("stands-at-empty-box", get("ActiveGait") == 0 and get("HayAmount") == 0.0
              and (pony.get_actor_location() - hay_at).length() < 200,
              {"sample": stand, "gait": get("ActiveGait"), "amount": get("HayAmount"),
               "hayDistanceCm": round((pony.get_actor_location() - hay_at).length(), 1)})
        yield from photograph("empty-box-stands")
        other_patrol_hay = other.get_editor_property("Hay")
        result["hay"] = {"zoey": {"tag": str(get("HayTag")), "cm": xyz(hay.get_actor_location())},
                         "princess": {"tag": str(other.get_editor_property("HayTag")),
                                      "cm": xyz(other_patrol_hay.get_actor_location()) if other_patrol_hay else None}}
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_PADDOCK_PETTING_OK " + json.dumps(sorted(result["checks"])))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
