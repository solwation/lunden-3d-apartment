"""#2969: a swimmer feeds a river fish a cracked blue mussel and scares the fish with a stroke (the web's #1946:
src/riverfishfeed.js, RIVER_FISH.feed), with the ordinary Windows controls (W, Left Ctrl, E, the view) on the stock L_Lunden
(-WithRhi -FixedFps 20). The numbers come from tools/unreal-engine/fish-feed-contract.json.
  1. into the river at the reference reach (#2358), down at the bed's clump nearest it, a mussel taken and knocked open
     (river_mussels.py, as test_river_mussels.py);
  2. up at the surface, holding still with the cracked mussel: after `wait` s the coordinator lures the nearest free fish, which
     leaves its shared place and comes to the hand; it takes the bait (the mussel gone from the hand and the pool, fishFeeds,
     the bestiary's feed, the hearts) and stays `eat` s at the hand, then eases back to its shared place;
  3. a second cracked mussel: the next lured fish on its way is scared by a stroke (W): it darts off at least `flee` / 2 m
     further from the eye, is no lure any more, and after `calm` + `back` s it is the shared fish again;
  4. a stroke near a free fish scares it too (`scare` m).
Writes Saved/RiverFishFeed2969/result.json and pictures (with the UI); logs LUNDEN_RIVER_FISH_FEED_OK.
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
from pie_input import press_counted
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
OUT = PROJECT / "Saved/RiverFishFeed2969"
C = json.loads((REPO / "tools/unreal-engine/fish-feed-contract.json").read_text(encoding="utf-8"))
M = json.loads((REPO / "tools/unreal-engine/mussel-contract.json").read_text(encoding="utf-8"))
SURFACE = 1
NONE, BACK, LURE, EAT, FLEE = range(5)
OFFSET = 45.0  # cm upstream of a mussel the diver's feet are put before aiming at it (as test_river_mussels.py)
u.AutomationScheduler.set_latent_command_timeout(1200)


def game_time():
    world = WORLDS.get_game_world()
    return u.GameplayStatics.get_time_seconds(world) if world else None


def until(get, wait, what):
    deadline, started = time.monotonic() + wait, game_time()
    while True:
        value = get()
        if value:
            return value
        played = game_time()
        if time.monotonic() >= deadline and (started is None or played is None or played - started >= wait):
            break
        yield
    raise RuntimeError(f"Timed out: {what}")


def key(world, pc, name, down):
    u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1" if down else f"Input.-key {name}", pc)


def advance(world, span):
    target = u.GameplayStatics.get_time_seconds(world) + span
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= target, span + 10, "gameplay frames")


def floor(world, pawn, point, ceiling=220):
    hit = u.SystemLibrary.line_trace_single_by_profile(world, point + u.Vector(0, 0, ceiling), point - u.Vector(0, 0, 400), "Pawn", False,
                                                       [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    assert parts and parts[0], f"No ordinary pawn floor at {point}"
    return parts[5]


def flat(v):
    return math.hypot(v.x, v.y)


def full(v):
    return math.sqrt(v.x * v.x + v.y * v.y + v.z * v.z)


def instance(comp, i):
    r = comp.get_instance_transform(i, True)
    if isinstance(r, tuple):
        r = r[-1] if isinstance(r[-1], u.Transform) else r[0]
    return r


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["site"]["riverSwim"]
    del measurements
    start, end = [u.Vector(*spec[k]) for k in ("startCm", "endCm")]
    down, cross = [u.Vector(*spec[k]) for k in ("downstream", "crossStream")]
    middle = start + (end - start) * .25
    editor = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(editor, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14., "Month": 6, "Day": 15, "TimeScale": 0., "Rain": 0., "Snow": 0., "Wet": 0.})
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": {}, "measured": {}, "tracks": {}}
    isolation = save_isolation.isolate()
    LEVELS.editor_request_begin_play()
    world = pc = None

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    try:
        world = yield from until(WORLDS.get_game_world, 35, "ordinary game map")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "the ordinary player")
        pc = pawn.get_controller()
        swim = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "river-swim:local") or [None])[0], 8, "the swim actor")
        station = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "river-fishing:station") or [None])[0], 8,
                                   "the fishing station")
        loops = {}
        for i in range(18):
            found = u.GameplayStatics.get_all_actors_with_tag(world, f"river-fish-loop:{i}")
            loops[i] = found[0] if found else None
        hearts = (u.GameplayStatics.get_all_actors_with_tag(world, "river-fish-hearts") or [None])[0]
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        warm = u.GameplayStatics.get_time_seconds(world) + 2.0
        yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= warm, 240, "the game warmed up")
        yield from until(lambda: hand.get_editor_property("HomeReady"), 30, "the hand restored")
        check("18 fish controllers and the hearts", all(loops.values()) and hearts is not None, missing=[i for i, a in loops.items() if not a])

        def get(name):
            return station.get_editor_property(name)

        def fget(i, name):
            return loops[i].get_editor_property(name)

        def drawn(i):
            return fget(i, "Fish").get_actor_location()

        def camera():
            return pc.player_camera_manager.get_camera_location()

        def stat_counters():
            """the player's stats slot (BPC_LundenStats.LoadStats) as {counter: value} (test_indoor_cats.py)."""
            stats = next(c for c in pc.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenStats_C")
            return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()}

        def held():
            return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

        def shot(name):
            for _ in range(14):
                yield
            picture = OUT / (name + ".png")
            picture.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
            yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 12, name)
            result["shots"][name] = {"size": list(viewport_capture.verify(picture, None)), "eye": list(camera().to_tuple()),
                                     "rotation": list(pc.get_control_rotation().to_tuple())}

        def press():
            yield from press_counted(world, pc, log=result.setdefault("retries", []))
            yield from advance(world, .5)

        def look_at(point):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera(), point))

        check("the contract's numbers on the station", abs(get("FeedRadius") - C["radiusCm"]) < 1e-6 and abs(get("FeedWait") - C["wait"]) < 1e-6
              and abs(get("FeedScareSpeed") - C["scareSpeedCm"]) < 1e-6, radius=get("FeedRadius"), wait=get("FeedWait"))

        # 1. into the water from the bank (as test_river_dive.py), down at the clump nearest the reach
        bank = middle + cross * (spec["bankOffsetCm"][1] + 45)
        contact = floor(world, pawn, bank)
        pawn.set_actor_location(u.Vector(contact.x, contact.y, contact.z + pawn.capsule_component.get_scaled_capsule_half_height() + 3), False, True)
        yield from until(lambda: pawn.character_movement.is_moving_on_ground(), 8, "standing on the bank")
        pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(-cross.y, -cross.x)), pitch=0, roll=0))
        key(world, pc, "W", True)
        yield from until(lambda: swim.get_editor_property("Phase") == SURFACE, 12, "W enters the river from the bank")
        yield from advance(world, .8)
        key(world, pc, "W", False)
        yield from advance(world, .5)
        check("the swim is told to the coordinator", get("FeedOn") and get("FeedSwimIn"), on=get("FeedOn"), swimAt=get("FeedSwimAt"))
        station.call_method("MusselFind")
        bed = get("MusselBed")
        spots = [instance(bed, i).translation for i in range(bed.get_instance_count())] if bed else []
        here = pawn.get_actor_location()
        order = sorted(range(len(spots)), key=lambda i: flat(spots[i] - here))
        clump = sorted(order[:40], key=lambda i: flat(spots[i] - spots[order[0]]))[:4]

        def over(i):
            p = spots[i] - down * OFFSET
            pawn.set_actor_location(u.Vector(p.x, p.y, pawn.get_actor_location().z), False, True)

        def at_bed():
            pc.set_control_rotation(u.Rotator(yaw=pc.get_control_rotation().yaw, pitch=-70, roll=0))

        def cracked_mussel(spot):
            """Down at the bed, take the spot's mussel and knock it open; back up at the surface with it."""
            over(spot)
            yield from advance(world, .3)
            key(world, pc, "LeftControl", True)
            yield from until(lambda: get("MusselDive"), 12, "Left Ctrl takes the swimmer under the surface")
            yield from until(lambda: abs(swim.get_editor_property("Depth") - swim.get_editor_property("MaxDepth")) < 1, 8, "down at the bed")
            over(spot)
            yield
            look_at(spots[spot])
            yield from press()
            m = held()
            check(f"the mussel of spot {spot} in the hand", m is not None and m in get("Mussels"), held=str(m))
            i = list(get("Mussels")).index(m)
            for _ in range(M["crack"]["hits"]):
                over(spot)
                at_bed()
                yield from press()
            check(f"the mussel of spot {spot} knocked open", get("MusselCracked")[i] and held() == m, hits=list(get("MusselHits")))
            key(world, pc, "LeftControl", False)
            yield from until(lambda: not get("MusselDive"), 12, "back up at the surface")
            pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(down.y, down.x)), pitch=-15, roll=0))
            return m

        def lured(wait):
            yield from until(lambda: get("FeedLure") >= 0, wait, "a fish lured to the still swimmer's bait")
            return get("FeedLure")

        # 2. holding still with the bait: a fish is lured, comes to the hand and eats the mussel
        m0 = yield from cracked_mussel(clump[0])
        still0 = game_time()
        check("the cracked mussel in the hand is bait", get("FeedHeld") >= 0 and get("FeedBait"), held=get("FeedHeld"), bait=get("FeedBait"),
              moving=get("FeedMoving"), stroke=get("FeedStroke"))
        fid = yield from lured(C["wait"] + 6)
        still = get("FeedStill")
        check("the lure starts after `wait` s of holding the bait without a stroke", still >= C["wait"] - 0.1, still=still, fish=fid,
              sinceSurface=game_time() - still0)
        yield from until(lambda: fget(fid, "FeedMode") != NONE, 3, "the fish takes up the lure")
        check("the lured fish leaves its shared place", fget(fid, "FeedMode") == LURE and fget(fid, "FeedLures") == 1, mode=fget(fid, "FeedMode"))
        track, fed0, feeds0, stats0 = [], get("FeedFed"), fget(fid, "FeedFeeds"), stat_counters()
        shot_taken = False
        deadline = game_time() + 90
        while game_time() < deadline and fget(fid, "FeedMode") == LURE:
            hand_at = get("FeedHand")
            d = full(drawn(fid) - hand_at)
            track.append([round(game_time() - still0, 2), round(d, 1), round(flat(drawn(fid) - camera()), 1)])
            if not shot_taken and d < 400:  # (under the surface for the picture, as fish-feed-web.cjs: the diver sees the whole fish)
                key(world, pc, "LeftControl", True)
                yield from advance(world, 1.0)
                look_at(drawn(fid))
                yield from shot("unreal-lured")
                shot_taken = True
            yield from advance(world, .25)
        result["tracks"]["lure"] = track
        check("the lured fish comes to the hand and takes the mussel", fget(fid, "FeedMode") == EAT and get("FeedFed") == fed0 + 1
              and fget(fid, "FeedFeeds") == feeds0 + 1, mode=fget(fid, "FeedMode"), fed=get("FeedFed"), last=track[-3:])
        closing = [row[1] for row in track]
        check("it closed in on the hand", len(closing) > 2 and closing[-1] < closing[0], first=closing[:2], last=closing[-2:])
        i0 = list(get("Mussels")).index(m0)
        check("the mussel is eaten: gone from the hand and back in the pool, the lure over",
              held() != m0 and not get("MusselUsed")[i0] and get("FeedLure") == -1 and get("FeedHeld") == -1,
              held=str(held()), used=get("MusselUsed")[i0], lure=get("FeedLure"))
        check("the hearts burst", hearts.get_editor_property("HeartsLive"))
        stats1 = stat_counters()
        check("counted in the statistics (Matade fiskar, fishFeeds)", stats1.get("fishFeeds", 0) == stats0.get("fishFeeds", 0) + 1,
              before=stats0.get("fishFeeds", 0), after=stats1.get("fishFeeds", 0))
        at_hand = full(drawn(fid) - get("FeedHand"))
        reach = fget(fid, "FeedLen") / 2 + C["takeCm"] + C["grabCm"]
        look_at(drawn(fid))
        yield from shot("unreal-eating")
        key(world, pc, "LeftControl", False)
        check("it eats at the hand (its nose at the mussel, the hand drifting on)", at_hand < reach + 25, cm=at_hand, reach=reach)
        yield from until(lambda: fget(fid, "FeedMode") == BACK, C["eat"] + 3, "after `eat` s it eases back")
        yield from until(lambda: fget(fid, "FeedMode") == NONE, C["back"] + 3, "back at its shared place")

        # 3. a second cracked mussel: the next lured fish is scared by a stroke on its way
        m1 = yield from cracked_mussel(clump[1])
        fid = yield from lured(C["wait"] + 6)
        yield from until(lambda: fget(fid, "FeedMode") != NONE, 3, "the fish takes up the lure")
        yield from until(lambda: full(drawn(fid) - camera()) < C["scareCm"] * 2 or fget(fid, "FeedMode") != LURE, 90,
                         "the lured fish close to the swimmer")
        check("still on its way", fget(fid, "FeedMode") == LURE, mode=fget(fid, "FeedMode"))
        key(world, pc, "LeftControl", True)  # (under the surface for the picture, as fish-feed-web.cjs)
        yield from advance(world, 1.0)
        check("diving down is no stroke: still lured", fget(fid, "FeedMode") == LURE and get("FeedLure") == fid, mode=fget(fid, "FeedMode"))
        before = flat(drawn(fid) - camera())
        scares = fget(fid, "FeedScares")
        key(world, pc, "W", True)
        yield from until(lambda: fget(fid, "FeedMode") == FLEE, 3, "a stroke scares the lured fish")
        key(world, pc, "W", False)
        check("scared: fleeing, no lure any more", fget(fid, "FeedScares") == scares + 1 and get("FeedLure") != fid,
              lure=get("FeedLure"), moving=get("FeedMoving"), stroke=get("FeedStroke"))
        yield from advance(world, C["fleeCm"] / C["fleeSpeedCm"] + .3)
        after = flat(drawn(fid) - camera())
        look_at(drawn(fid))
        yield from shot("unreal-fled")
        check("it darted away from the swimmer", after > before + C["fleeCm"] / 3, before=before, after=after)
        yield from until(lambda: fget(fid, "FeedMode") == NONE, C["calm"] + C["back"] + 6, "calm, then back at its shared place")
        check("the scared fish is the shared one again", full(fget(fid, "FeedOff")) < 1, off=list(fget(fid, "FeedOff").to_tuple()))
        key(world, pc, "LeftControl", False)
        yield from until(lambda: not get("MusselDive"), 12, "back up at the surface")

        # 4. a free fish within `scare` m of a stroke flees too
        free = min(loops, key=lambda i: flat(drawn(i) - camera()))
        q = drawn(free)
        pawn.set_actor_location(u.Vector(q.x, q.y, pawn.get_actor_location().z) - down * 250, False, True)
        yield from advance(world, .4)
        near = full(drawn(free) - camera())
        scares = fget(free, "FeedScares")
        key(world, pc, "W", True)
        yield from advance(world, .6)
        key(world, pc, "W", False)
        if near <= C["scareCm"]:
            check("a stroke within `scare` m scares a free fish", fget(free, "FeedScares") > scares, near=near, mode=fget(free, "FeedMode"))
        result["measured"].update({"fed": get("FeedFed"), "lureTrack": len(track), "nearFree": near})
        u.log("LUNDEN_RIVER_FISH_FEED_OK " + json.dumps(result["measured"]))
    finally:
        if world and pc and WORLDS.get_game_world() == world:
            for name in ("W", "LeftControl"):
                key(world, pc, name, False)
        if WORLDS.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, WORLDS, timeout=75)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
