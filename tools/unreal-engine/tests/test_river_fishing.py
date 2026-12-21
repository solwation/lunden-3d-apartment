"""#2355, #2696: river fishing in Höje å through real local E and mouse input, by the web's rules (src/fishing.js).

Under the road bridge: E takes the rod (not while measuring), a click casts into the river; no fish swims within the bite
radius there, so nothing bites (the web's distance rule) and the idle hint comes. Then, with the rod in the hand, along the
river to a lone fish of each of three species, the fish frozen at a moment of the loop (the sky clock stopped): the cast,
the game's appetite against the web's formula (species appetite x (1 - distance / radius), tools/unreal-engine/
fishing-contract.json), a missed bite and the fish's shyness, a struck bite, the catch with its own species model at the
caught length of that fish (catchCm), put down and taken again, released into the river; and the line reeled in by walking
past the reach. `RateScale` (a test hook, 1 in the game) shortens the waits; the bite is still the web's random draw.
Writes Saved/RiverFishing2696/result.json and pictures; logs LUNDEN_RIVER_FISHING_TEST_OK.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
UI = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
OUT = PROJECT / "Saved/RiverFishing2696"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
HOME, ROD, FLIGHT, WAIT, BITE, FISH = range(6)
TARGETS = ("abborre", "mört", "gädda")
BASE_HOUR = 14.0
RATE_SCALE = 30.0
OFFSET = 350.0  # cm between the float and the fish
u.AutomationScheduler.set_latent_command_timeout(600)


def until(get, wait, name):
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        value = get()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out: {name}")


def at_time(world, seconds):
    deadline = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= deadline, seconds * 2 + 45, "game time")


def press(world, pc, key):
    bound = u.Key()
    bound.import_text(key)
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield from until(lambda: pc.is_input_key_down(bound), 10, key + " down")
    yield
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from until(lambda: not pc.is_input_key_down(bound), 10, key + " up")
    yield


def trace_down(world, pawn, point, up=300, down=600):
    hit = u.SystemLibrary.line_trace_single(world, point + u.Vector(0, 0, up), point - u.Vector(0, 0, down),
                                          u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    return parts[5] if parts and parts[0] else None


def place(world, pawn, floor):
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(u.Vector(floor.x, floor.y, floor.z + half + 3), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from at_time(world, .3)


def look(world, pc, point):
    origin = pc.player_camera_manager.get_camera_location()
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(origin, point))
    yield from at_time(world, .12)


def shot(world, pc, name):
    picture = OUT / (name + ".png")
    picture.unlink(missing_ok=True)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
    yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 12, name)
    return viewport_capture.verify(picture, None)


def actor(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def hand_of(pawn):
    return next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C")


def keyed(keys, clock):
    times = keys["times"]
    lo, hi = 0, len(times) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if times[mid] <= clock else (lo, mid - 1)
    after = min(lo + 1, len(times) - 1)
    a = 0 if after == lo else min(1, max(0, (clock - times[lo]) / (times[after] - times[lo])))
    return [keys["cm"][lo][n] + (keys["cm"][after][n] - keys["cm"][lo][n]) * a for n in range(3)]


def project(river, x, y):
    """riverProject over the exported line: (distance from the line, half width, water line, foot, unit normal)."""
    points, halves, best = river["pointsCm"], river["halfCm"], None
    for i in range(1, len(points)):
        (ax, ay, az), (bx, by, bz) = points[i - 1], points[i]
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        dx, dy = dx / length, dy / length
        k = max(0, min(length, (x - ax) * dx + (y - ay) * dy))
        px, py = ax + dx * k, ay + dy * k
        d = math.hypot(x - px, y - py)
        if best is None or d < best[0]:
            f = k / length
            best = (d, halves[i - 1] + (halves[i] - halves[i - 1]) * f, az + (bz - az) * f, (px, py), (-dy, dx))
    return best


def lone_fish(site, spec, species, radius):
    """The first moment of the loop when a fish of `species` swims in open water with no other fish within the radius."""
    names = [s["name"] for s in spec["species"]]
    for row in site["fish"]:
        if row["species"] != species:
            continue
        for clock in range(0, int(site["length"]), 10):
            p = keyed(row["keys"], clock)
            if any(math.dist(keyed(o["keys"], clock)[:2], p[:2]) < radius + 500 for o in site["fish"] if o is not row):
                continue
            d, half, water, foot, normal = project(spec["river"], p[0], p[1])
            if d <= half - 150:
                assert names[spec["fish"][row["id"]]["species"]] == species
                return {"id": row["id"], "clock": clock, "fishCm": p, "half": half, "water": water, "foot": foot, "normal": normal}
    raise AssertionError(f"No lone {species} in the loop")


@u.AutomationScheduler.add_latent_command
def run():
    assert '-nullrhi' not in u.SystemLibrary.get_command_line().lower(), 'Run with -WithRhi'
    OUT.mkdir(parents=True, exist_ok=True)
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec, site = measurements["interaction"]["riverFishing"], measurements["site"]["riverFish"]
    contract = json.loads((TOOLS / "fishing-contract.json").read_text(encoding="utf-8"))
    radius, bite = spec["bite"]["radiusCm"], spec["bite"]
    assert radius == contract["wait"]["radiusCm"] and bite["rate"] == contract["wait"]["rate"]
    appetite = {s["name"]: s["bite"] for s in contract["species"]}
    home, spot = u.Vector(*spec["homeCm"]), u.Vector(*spec["castSpotCm"])
    targets = [lone_fish(site, spec, name, radius) for name in TARGETS]
    map_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(map_world, u.load_class(None, SKY))
    base = math.floor(BASE_HOUR * 3600 / site["length"]) * site["length"]
    sky.set_editor_properties({"UseClock": False, "Hour": BASE_HOUR, "Month": 6, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    saved_slot = save_isolation.isolate()
    LEVELS.editor_request_begin_play()
    world = None
    result = {"engine": u.SystemLibrary.get_engine_version(), "catches": []}
    try:
        world = yield from until(WORLDS.get_game_world, 35, "ordinary game map")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "local player")
        pc = pawn.get_controller()
        station = yield from until(lambda: actor(world, "river-fishing:station"), 8, "stock fishing level")
        # #2697: a landed fish goes into the hand, which takes things once its saved home is restored
        yield from until(lambda: hand_of(pawn).get_editor_property("HomeReady") and station.get_editor_property("KeepLoaded"), 120,
                         "the hand and the kept catches restored")
        rod, bobber = (actor(world, "river-fishing:" + role) for role in ("rod", "float"))
        assert all(prop and not prop.get_actor_enable_collision() for prop in (rod, bobber))
        assert (rod.get_actor_location() - home).length() < 1
        get = station.get_editor_property
        sky_live = actor(world, "lunden:sky")
        station.set_editor_property("RateScale", RATE_SCALE)

        def phase():
            return get("Phase")

        def notice():
            return get("Notice") if get("NoticeUntil") > u.GameplayStatics.get_time_seconds(world) else ""

        # 1. under the bridge: take the rod, cast; no fish within the radius there
        under_bridge = trace_down(world, pawn, home + u.Vector(0, 110, 0), 120, 400)  # (below the deck)
        assert under_bridge and abs(under_bridge.z - home.z) < 12, f"Expected the path below the bridge, got {under_bridge}"
        yield from place(world, pawn, under_bridge)
        yield from look(world, pc, rod.get_actor_bounds(False)[0])
        menus = pc.get_component_by_class(u.load_class(None, UI))
        menus.call_method("SetMeasuring", (True,))
        yield from press(world, pc, "E")
        assert phase() == HOME, "Measuring must keep the ordinary E priority"
        menus.call_method("SetMeasuring", (False,))
        yield from press(world, pc, "E")
        assert phase() == ROD, f"Ordinary E did not take the rod (phase {phase()})"
        stance = trace_down(world, pawn, spot - u.Vector(0, 435, -65), 120, 400)
        yield from place(world, pawn, stance)
        yield from look(world, pc, spot)
        yield from press(world, pc, "LeftMouseButton")
        assert phase() in (FLIGHT, WAIT), f"Ordinary click did not cast into the actual water (phase {phase()})"
        cast_at = get("CastTime")
        yield from until(lambda: phase() == WAIT, 5, "float reaches the river")
        landed = get("StateSince")
        assert spec["cast"]["flightSeconds"] <= landed - cast_at < spec["cast"]["flightSeconds"] + .5
        u.GameplayStatics.set_global_time_dilation(world, 8.)
        yield from until(lambda: "Inga fiskar i närheten" in notice(), 40, "the idle hint")
        u.GameplayStatics.set_global_time_dilation(world, 1.)
        bridge = {"near": get("Near"), "sum": get("AppetiteSum"), "phase": phase(), "hint": notice(),
                  "nearestFishCm": min((f.get_actor_location() - get("WaterPoint")).length()
                                       for f in station.get_editor_property("FishActors"))}
        assert bridge["near"] == 0 and bridge["sum"] == 0 and phase() == WAIT and bridge["nearestFishCm"] > radius, bridge
        result["bridge"] = bridge
        yield from shot(world, pc, "unreal-bridge-no-fish")
        yield from press(world, pc, "E")
        assert phase() == ROD, "E reels the line in"

        for n, t in enumerate(targets):
            name = TARGETS[n]
            sky_live.set_editor_properties({"Hour": (base + t["clock"]) / 3600})
            sky_live.call_method("UpdateSky")
            yield from at_time(world, .3)
            row = {"species": name, "fish": t["id"], "clock": t["clock"]}
            # stand on the bank on the fish's side, look at the water over the fish and cast
            side = 1 if (t["fishCm"][0] - t["foot"][0]) * t["normal"][0] + (t["fishCm"][1] - t["foot"][1]) * t["normal"][1] >= 0 else -1
            cast = False
            for out in (side, -side):
                for back in (t["half"] + 250, t["half"] + 450):
                    p = u.Vector(t["foot"][0] + t["normal"][0] * out * back, t["foot"][1] + t["normal"][1] * out * back, t["water"])
                    floor = trace_down(world, pawn, p, 600, 300)
                    if not floor or floor.z < t["water"] + 20:
                        continue
                    yield from place(world, pawn, floor)
                    # 3.5 m downstream of the fish's place in the loop (its actor follows once the eye is near), so the
                    # weight's (1 - distance / radius) is not 1
                    target = u.Vector(t["fishCm"][0] + t["normal"][1] * OFFSET, t["fishCm"][1] - t["normal"][0] * OFFSET, t["water"])
                    yield from look(world, pc, target)
                    yield from press(world, pc, "LeftMouseButton")
                    u.log(f"LUNDEN_FISHING_TRY {name} side={out} back={back:.0f} floor={floor.z:.0f} phase={phase()}")
                    if phase() in (FLIGHT, WAIT):
                        cast = True
                        break
                if cast:
                    break
            assert cast, f"No bank to cast to the {name} from"
            row["standCm"] = list(pawn.get_actor_location().to_tuple())
            yield from until(lambda: phase() == WAIT, 5, "float on the water")
            yield from at_time(world, bite["minSeconds"] + .3)
            point, swim = get("WaterPoint"), actor(world, f"river-fish:{t['id']}").get_actor_location()
            distance = math.hypot(swim.x - point.x, swim.y - point.y)
            expected = appetite[name] * max(0, 1 - distance / radius)
            row.update({"floatToFishCm": distance, "appetiteSum": get("AppetiteSum"), "expectedSum": expected,
                        "rate": get("AppetiteRate"), "near": get("Near")})
            assert OFFSET - 60 < distance < radius and abs(get("AppetiteSum") - expected) < 1e-3 and get("Near") == 1, row
            assert abs(get("AppetiteRate") - bite["rate"] * expected) < 1e-4, row
            if n == 0:  # a missed bite: the fish is shy for shySeconds and nothing else is near
                yield from until(lambda: phase() == BITE, 90, f"a bite of the {name}")
                assert get("Hooked") == t["id"]
                first = get("StateSince")
                yield from until(lambda: get("Misses") >= 1, 6, "the unstruck bite escapes")
                missed = get("StateSince")
                shy = station.get_editor_property("FishShy")[t["id"]]
                row.update({"missSeconds": missed - first, "shyUntil": shy - missed, "missNotice": notice()})
                assert bite["windowSeconds"] <= missed - first < bite["windowSeconds"] + max(.3, 1.5 * u.GameplayStatics.get_world_delta_seconds(world)) and abs(shy - missed - bite["shySeconds"]) < .1, row
                assert "Fisken simmade iväg" in notice() and phase() == WAIT
                yield from at_time(world, bite["minSeconds"] + .5)  # (the appetite is asked again after minSeconds)
                assert get("Picked") == -1 and get("AppetiteSum") == 0, "a shy fish does not bite"
                u.GameplayStatics.set_global_time_dilation(world, 6.)
            yield from until(lambda: phase() == BITE, 120, f"a bite of the {name}")
            u.GameplayStatics.set_global_time_dilation(world, 1.)
            assert get("Hooked") == t["id"]
            yield from press(world, pc, "E")  # (a press over several frames: the hand must not also use the new catch)
            yield from at_time(world, .5)
            # #2697: the landed fish is a kept catch in the ordinary hand
            hand = hand_of(pawn)
            kept = station.get_editor_property("Kept")
            held = hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None
            assert phase() == HOME and held in kept, (
                f"E did not land the {name} in the hand (phase {phase()}, held {held}, used {list(get('KeptUsed'))}, pending {list(get('KeptPending'))}, ids {list(get('KeptId'))} next {get('NextKeptId')}, "
                f"hidden {[k.get_editor_property('hidden') for k in kept]}, at {[str(k.get_actor_location()) for k in kept][:2]}, "
                f"slots {list(hand.get_editor_property('SlotItems'))}, notice {notice()!r})")
            k = list(kept).index(held)
            fish = held
            want = contract["fish"][t["id"]]
            meshes = station.get_editor_property("SpeciesMeshes")
            index = [s["name"] for s in spec["species"]].index(name)
            body = fish.static_mesh_component
            row.update({"kept": k, "cm": station.get_editor_property("KeptCm")[k], "contractCm": want["cm"], "mesh": body.static_mesh.get_name(),
                        "scale": fish.get_actor_scale3d().y, "notice": notice()})
            assert want["species"] == name and row["cm"] == want["cm"] and station.get_editor_property("KeptSpecies")[k] == index, row
            assert body.static_mesh == meshes[index] and abs(fish.get_actor_scale3d().y - want["cm"] / 100) < 1e-4, row
            assert f"Du fick en {name}, {want['cm']} cm!" in notice(), row
            counted = {str(key): int(value) for key, value in pc.get_component_by_class(u.load_class(None, "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C")).call_method("LoadStats").get_editor_property("Counters").items()}
            row["stats"] = {key: value for key, value in counted.items() if key.startswith("fish")}
            assert counted.get("fishCaught") == n + 1 and counted.get("fishBySpecies." + name) == 1, row  # (#2876)
            assert (fish.get_actor_location() - pc.player_camera_manager.get_camera_location()).length() < 90
            yield from shot(world, pc, f"unreal-catch-{['perch', 'roach', 'pike'][n]}")
            if n == 1:  # put it down on the bank and take it again (the hand's own E)
                yield from look(world, pc, pawn.get_actor_location() + pawn.get_actor_forward_vector() * -150 - u.Vector(0, 0, 80))
                yield from press(world, pc, "E")
                assert hand.get_editor_property("Held") < 0 and (fish.get_actor_location() - pawn.get_actor_location()).length() < 200, {
                    "held": hand.get_editor_property("Held"), "spot": hand.get_editor_property("SpotDistance"),
                    "ahead": str(hand.get_editor_property("Ahead")), "notice": notice(),
                    "distance": (fish.get_actor_location() - pawn.get_actor_location()).length()}
                # (laid in front of the feet, too close to look at: step back from it first)
                away = pawn.get_actor_location() - fish.get_actor_location()
                away.z = 0
                yield from place(world, pawn, fish.get_actor_location() + away.normal() * 110)
                tries = []
                for lift in (0, 6, 12):  # (on the bank's slope the ground may hide the middle of a small fish)
                    yield from look(world, pc, fish.get_actor_location() + u.Vector(0, 0, lift))
                    yield from press(world, pc, "E")
                    tries.append((str(hand.get_editor_property("HitActor")).split("PersistentLevel.")[-1][:30], round(hand.get_editor_property("HitDistance"), 1)))
                    if hand.get_editor_property("Held") >= 0:
                        break
                assert hand.get_editor_property("HeldActor") == fish and hand.get_editor_property("Held") >= 0, ("E takes the catch again", tries)
                row["putDownAndTaken"] = True
                yield from at_time(world, .6)  # (a catch just taken ignores a use for river_fishing_keep.SETTLE s)
            # release it into the river where the eye meets the water
            yield from look(world, pc, u.Vector(target.x, target.y, t["water"]))
            yield from at_time(world, .1)
            yield from press(world, pc, "E")
            yield from at_time(world, .2)
            row["releaseNotice"] = notice()
            assert hand.get_editor_property("Held") < 0 and not station.get_editor_property("KeptUsed")[k] and fish.get_editor_property("hidden"), row
            assert f"Du släppte tillbaka en {name} i ån." in notice(), row
            if n == 2:
                yield from shot(world, pc, "unreal-released")
            result["catches"].append(row)
            # the rod lies beside you after the catch: take it for the next fish
            for attempt in range(3):
                # the middle of the rod, or its grip when the middle lies in the bank's slope (AimedAt takes either)
                yield from look(world, pc, rod.get_actor_bounds(False)[0] if attempt == 0 else rod.get_actor_location())
                yield from press(world, pc, "E")
                yield from at_time(world, .1)
                if phase() == ROD:
                    break
                eye = pc.player_camera_manager.get_camera_location()
                centre = rod.get_actor_bounds(False)[0] + u.Vector(0, 0, 12)
                hit = u.SystemLibrary.line_trace_single(world, eye, centre, u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn],
                                                       u.DrawDebugTrace.NONE, True)
                parts = (hit[-1] if isinstance(hit, tuple) else hit)
                parts = parts.to_tuple() if parts else None
                blocker = parts[9].get_name() if parts and parts[0] and parts[9] else None
                try:
                    aimed = station.call_method("AimedAt", (rod, 27.0))
                except Exception as error:  # noqa: BLE001
                    aimed = repr(error)
                u.log(f"LUNDEN_FISHING_ROD_RETRY {attempt} rod={rod.get_actor_location()} centre={centre} eye={eye} "
                      f"distance={(centre - eye).length():.0f} blocker={blocker} aimed={aimed} prompt={get('LastPrompt')!r}")
                # (the rod may lie on the slope out of reach: step next to it)
                floor = trace_down(world, pawn, rod.get_actor_location() + pawn.get_actor_forward_vector() * -120, 300, 300)
                if floor:
                    yield from place(world, pawn, floor)
            assert phase() == ROD, f"E did not take the rod again (phase {phase()})"

        # the reach: walking past it from the float reels the line in
        yield from look(world, pc, u.Vector(target.x, target.y, t["water"]))
        yield from press(world, pc, "LeftMouseButton")
        yield from until(lambda: phase() == WAIT, 5, "float for the reach")
        point = get("WaterPoint")
        away = pawn.get_actor_location() - point
        away.z = 0
        far = point + away * ((spec["cast"]["reachCm"] + 150) / away.length())
        floor = trace_down(world, pawn, u.Vector(far.x, far.y, t["water"]), 1200, 300)
        yield from place(world, pawn, floor)
        yield from at_time(world, .2)
        result["reach"] = {"phase": phase(), "notice": notice()}
        assert phase() == ROD and "Linan vevades in" in notice(), result["reach"]
        # the rod laid down away from home goes back under the bridge after the web's respawn time
        yield from look(world, pc, pawn.get_actor_location() + u.Vector(0, 0, -150) + pawn.get_actor_forward_vector() * 60)
        yield from press(world, pc, "E")
        yield from at_time(world, .2)
        if phase() == ROD:  # (aimed at the water: lay it down away from the river instead)
            station.call_method("PutRod")
        assert phase() == HOME and (rod.get_actor_location() - home).length() > 1000
        u.GameplayStatics.set_global_time_dilation(world, 20.)
        yield from until(lambda: (rod.get_actor_location() - home).length() < 1, 150, "the rod back under the bridge")
        u.GameplayStatics.set_global_time_dilation(world, 1.)
        result["respawn"] = True
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_FISHING_TEST_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if world:
            u.GameplayStatics.set_global_time_dilation(world, 1.)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, WORLDS)
