"""#2969: the blue mussels on the bed of Höje å, taken, cracked, put down, taken again, put back and grown back, with the
ordinary Windows controls (W, Left Ctrl, E, the view) on the stock L_Lunden (-WithRhi -FixedFps 20). The numbers come from
tools/unreal-engine/mussel-contract.json (the web's src/mussels.js, src/musselfield.js, MUSSELS):
  1. into the river at the reference reach (#2358), over the bed's clump nearest it, Left Ctrl down under the surface;
  2. E on a bed mussel: in the hand, its foliage instance drawn as nothing, the hint said once;
  3. E on the bed three times (MUSSELS.crack.hits, `gap` s apart): three knocks heard at the blow, the third cracks it (the open
     shell's mesh, its own turn in the hand, no spot to go back to); a knock too soon does not land;
  4. E on the bed: the cracked mussel lies on the bed; E on it: in the hand again; E on the bed: down again;
  5. E on a second bed mussel, then E on its own empty spot: back in the bed, the instance drawn again, the pool slot free;
  6. the pool (MUSSELS.loose): with all of them out the one put down longest ago goes back to the river and is reused;
  7. regrow: near the swimmer the taken spots stay empty; MUSSELS.regrowFar away they grow back, and a held mussel of such a
     spot can no longer go back.
Writes Saved/RiverMussels2969/result.json and pictures (with the UI); logs LUNDEN_RIVER_MUSSELS_OK.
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
OUT = PROJECT / "Saved/RiverMussels2969"
C = json.loads((REPO / "tools/unreal-engine/mussel-contract.json").read_text(encoding="utf-8"))
DIVE = json.loads((REPO / "tools/unreal-engine/dive-contract.json").read_text(encoding="utf-8"))
SURFACE = 1
OFFSET = 45.0  # cm upstream of a mussel the diver's feet are put before aiming at it (*guess*: well inside MUSSELS.reach)
u.AutomationScheduler.set_latent_command_timeout(900)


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
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": {}, "measured": {}}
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
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        warm = u.GameplayStatics.get_time_seconds(world) + 2.0
        yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= warm, 240, "the game warmed up")
        yield from until(lambda: hand.get_editor_property("HomeReady"), 30, "the hand restored")

        def get(name):
            return station.get_editor_property(name)

        def now():
            return u.GameplayStatics.get_time_seconds(world)

        def camera():
            return pc.player_camera_manager.get_camera_location()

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
            yield from advance(world, .5)  # (past the hand's repeat guard and the knock's gap)

        def look_at(point):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera(), point))

        # the regrow is shortened so step 7 needs no minute's wait (the near / far rule is what is checked; MUSSELS.regrow below)
        check("the contract's numbers on the station", get("MusselReach") == C["reachCm"] and get("CrackHits") == C["crack"]["hits"]
              and abs(get("RegrowMin") - C["regrow"][0]) < 1e-6 and abs(get("RegrowFar") - C["regrowFarCm"]) < 1e-6
              and len(get("Mussels")) == C["loose"], reach=get("MusselReach"), hits=get("CrackHits"))
        station.set_editor_property("RegrowMin", 1.0)
        station.set_editor_property("RegrowMax", 1.5)

        # 1. into the water from the bank, as test_river_dive.py; then over the clump nearest the reach
        bank = middle + cross * (spec["bankOffsetCm"][1] + 45)
        contact = floor(world, pawn, bank)
        pawn.set_actor_location(u.Vector(contact.x, contact.y, contact.z + pawn.capsule_component.get_scaled_capsule_half_height() + 3), False, True)
        yield from until(lambda: pawn.character_movement.is_moving_on_ground(), 8, "standing on the bank")
        pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(-cross.y, -cross.x)), pitch=0, roll=0))
        key(world, pc, "W", True)
        yield from until(lambda: swim.get_editor_property("Phase") == SURFACE, 12, "W enters the river from the bank")
        yield from advance(world, .8)
        key(world, pc, "W", False)
        station.call_method("MusselFind")
        bed = get("MusselBed")
        spots = [instance(bed, i).translation for i in range(bed.get_instance_count())] if bed else []
        check("the bed's mussels found", bed is not None and len(spots) == len(get("SpotXform")) and len(spots) > 300, count=len(spots))
        here = pawn.get_actor_location()
        order = sorted(range(len(spots)), key=lambda i: flat(spots[i] - here))
        first = order[0]
        clump = sorted(order[:40], key=lambda i: flat(spots[i] - spots[first]))[:5]
        result["measured"]["clump"] = [list(spots[i].to_tuple()) for i in clump]

        def over(i):
            """The swimmer's feet put OFFSET cm upstream of spot i (the current then carries it towards the mussel)."""
            p = spots[i] - down * OFFSET
            pawn.set_actor_location(u.Vector(p.x, p.y, pawn.get_actor_location().z), False, True)

        over(clump[0])
        yield from advance(world, .3)
        key(world, pc, "LeftControl", True)
        yield from until(lambda: get("MusselDive"), 12, "Left Ctrl takes the swimmer under the surface")
        yield from until(lambda: abs(swim.get_editor_property("Depth") - swim.get_editor_property("MaxDepth")) < 1, 8, "down at the bed")
        check("swimming and diving", get("MusselSwim") and get("MusselDive") and swim.get_editor_property("Diving"))
        over(clump[0])
        look_at(spots[clump[0]] + down * 60)
        yield from shot("unreal-bed")

        # 2. E on a bed mussel: in the hand, its instance drawn as nothing
        def take(i):
            over(i)
            yield
            look_at(spots[i])
            yield from press()

        yield from take(clump[0])
        m0 = held()
        check("E on a bed mussel takes it into the hand", m0 is not None and m0 in get("Mussels") and get("MusselsTaken") == 1
              and get("SpotGone")[clump[0]], held=str(m0), taken=get("MusselsTaken"), aimSpot=get("MusselAimSpot"), best=get("MusselBest"),
              swim=get("MusselSwim"), dive=get("MusselDive"), eyeToSpot=full(spots[clump[0]] - camera()), spot=clump[0],
              eye=list(camera().to_tuple()), stationEye=list(get("MusselEye").to_tuple()), ahead=list(get("MusselAhead").to_tuple()),
              handUses=pc.get_editor_property("HandUses"), lastUse=hand.get_editor_property("LastUse"),
              hit=str(hand.get_editor_property("HitActor")))
        hidden = instance(bed, clump[0]).scale3d
        check("the taken mussel is gone from the bed's instances", max(hidden.x, hidden.y, hidden.z) < 1e-3, scale=list(hidden.to_tuple()))
        i0 = list(get("Mussels")).index(m0)
        size = get("SpotXform")[clump[0]].scale3d.x
        check("closed, at its spot's size, the hint said", not get("MusselCracked")[i0] and get("MusselHinted")
              and abs(m0.get_actor_scale3d().x - size) < 1e-4, size=m0.get_actor_scale3d().x, spot=size)
        check("the held pose of the web (camera space)", full(m0.root_component.get_editor_property("relative_location") - u.Vector(*C["carry"]["held"]["location"])) < 1,
              relative=list(m0.root_component.get_editor_property("relative_location").to_tuple()))
        pc.set_control_rotation(u.Rotator(yaw=pc.get_control_rotation().yaw, pitch=-10, roll=0))
        yield from shot("unreal-held-closed")

        # 3. three knocks on the bed: the third cracks the shell
        def at_bed():
            pc.set_control_rotation(u.Rotator(yaw=pc.get_control_rotation().yaw, pitch=-70, roll=0))

        at_bed()
        blows = get("MusselBlows")
        for k in range(1, C["crack"]["hits"] + 1):
            over(clump[0])
            at_bed()
            yield from press()
            check(f"knock {k}", get("MusselKnocks") == k and get("MusselHits")[i0] == k and held() == m0,
                  knocks=get("MusselKnocks"), hits=list(get("MusselHits")))
        check("the third knock cracks it: no spot to go back to, the open shell, three blows heard",
              get("MusselCracked")[i0] and get("MusselSpot")[i0] == -1 and get("MusselCracks") == 1
              and get("MusselParts")[i0].static_mesh == get("MusselOpenMesh") and get("MusselBlows") - blows == C["crack"]["hits"],
              blows=get("MusselBlows") - blows)
        pc.set_control_rotation(u.Rotator(yaw=pc.get_control_rotation().yaw, pitch=-10, roll=0))
        yield from advance(world, .4)
        yield from shot("unreal-held-cracked")

        # 4. down on the bed, taken again, down again
        over(clump[2])
        at_bed()
        yield from press()
        lying = m0.get_actor_location()
        check("E on the bed puts the cracked mussel down there", held() is None and not m0.get_editor_property("hidden") and
              full(lying - camera()) <= C["reachCm"] + 20, at=list(lying.to_tuple()))
        look_at(lying)
        yield from shot("unreal-cracked-on-bed")
        look_at(lying)
        yield from press()
        check("E on it takes it again", held() == m0, held=str(held()))
        yield from advance(world, C["settle"])
        over(clump[2])
        at_bed()
        yield from press()
        check("and down again", held() is None and get("MusselUsed")[i0], held=str(held()), swim=get("MusselSwim"), dive=get("MusselDive"))

        # 5. a second mussel, put back on its own spot
        yield from take(clump[1])
        m1 = held()
        check("a second bed mussel in the hand", m1 is not None and m1 != m0 and get("SpotGone")[clump[1]])
        backs = get("MusselBacks")
        look_at(spots[clump[1]])
        yield from press()
        i1 = list(get("Mussels")).index(m1)
        back = instance(bed, clump[1]).scale3d
        check("E on its own spot puts it back: in the bed again, drawn, the pool slot free",
              get("MusselBacks") == backs + 1 and not get("SpotGone")[clump[1]] and back.x > .05 and not get("MusselUsed")[i1]
              and held() is None, scale=back.x)

        # 6. the pool: with all MUSSELS.loose out, the one put down longest ago (m0, lying on the bed) goes back to the river
        for i in clump[1:3]:
            yield from take(i)
        check("all mussels out: one in a place of the hand, one in the hand, one lying", all(get("MusselUsed")) and held() is not None)
        yield from take(clump[3])
        check("one more take sends the one put down longest ago back to the river and reuses it",
              held() == m0 and not get("MusselCracked")[i0] and get("MusselSpot")[i0] == clump[3], held=str(held()))
        out = list(get("OutSpots"))

        # 7. regrow: not while the swimmer is near, then MUSSELS.regrowFar away
        yield from advance(world, 2.0)
        near = [i for i in out if flat(spots[i] - camera()) < C["regrowFarCm"] - 100]
        check("near the swimmer the taken spots stay empty past their time", near and all(get("SpotGone")[i] for i in near)
              and all(v <= 0 for v in (get("SpotLeft")[i] for i in near)), out=out, near=near,
              metres=[round(flat(spots[i] - camera()) / 100, 2) for i in out])
        key(world, pc, "LeftControl", False)
        # (to another bed spot, in the river, at least regrowFar + 3 m from every taken one and at most 40 m away)
        here = pawn.get_actor_location()
        away = [p for p in spots if flat(p - here) < 4000 and min(flat(p - spots[i]) for i in out) > C["regrowFarCm"] + 300]
        check("a bed spot away from the taken ones to swim to", bool(away), candidates=len(away))
        far = min(away, key=lambda p: flat(p - here))
        pawn.set_actor_location(u.Vector(far.x, far.y, here.z), False, True)
        try:
            yield from until(lambda: not any(get("SpotGone")[i] for i in out), 6, "the taken spots grow back away from the swimmer")
        except RuntimeError:
            check("the taken spots grow back away from the swimmer", False, gone=[get("SpotGone")[i] for i in out],
                  left=[get("SpotLeft")[i] for i in out], outSpots=list(get("OutSpots")), swim=get("MusselSwim"),
                  eye=list(get("MusselEye").to_tuple()), regrown=get("MusselRegrown"),
                  metres=[round(flat(spots[i] - get("MusselEye")) / 100, 2) for i in out], far=get("RegrowFar"))
        check("grown back: drawn again, and the held mussel can no longer go back", get("MusselRegrown") >= len(near)
              and get("MusselSpot")[i0] == -1 and instance(bed, clump[3]).scale3d.x > .05, regrown=get("MusselRegrown"))
        result["measured"].update({"taken": get("MusselsTaken"), "knocks": get("MusselKnocks"), "cracks": get("MusselCracks"),
                                   "backs": get("MusselBacks"), "regrown": get("MusselRegrown"), "spot": clump[0],
                                   "spotCm": list(spots[clump[0]].to_tuple()), "size": size})
        u.log("LUNDEN_RIVER_MUSSELS_OK " + json.dumps(result["measured"]))
    finally:
        if world and pc and WORLDS.get_game_world() == world:
            for name in ("W", "LeftControl"):
                key(world, pc, name, False)
        if WORLDS.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, WORLDS, timeout=75)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
