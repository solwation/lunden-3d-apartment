"""Shoot Tilly's basketball at the hoop on the car park with ordinary controls (#2685).

PIE on L_Lunden:
1. The web fixtures of basket-contract.json (src/basket.js itself): Hoop.collide cases, onUse's shot (no jitter), the
   flights of a made two, a miss and a made three frame by frame up to the ground (Step at 1/60 s), and the out-of-bounds
   return. The car park's real ground stands in for the fixtures' flat ground at y = 0.
2. Real input: E takes the ball from its holder in Tilly's room; on the court a left click shoots it at the rim: a
   basket ("Tvåpoängare · 2 poäng" on the badge, the net jumps), the ball rests; E takes it where it lies (inventory);
   a click looking away from the rim misses; a throw out over the court's east edge comes back to the return spot; E puts
   the ball down and takes it again.
Pictures under Saved/Basketball2685 when rendering.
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
RESULTS = PROJECT / "Saved/Basketball2685"
CONTRACT = json.loads((REPO / "tools/unreal-engine/basket-contract.json").read_text(encoding="utf-8"))
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
LATENT_TIMEOUT = 900
u.AutomationScheduler.set_latent_command_timeout(LATENT_TIMEOUT)
DT = 1 / 60


def xyz(v):
    return [round(v.x, 3), round(v.y, 3), round(v.z, 3)]


def vec(a):
    return u.Vector(*a)


# Include scheduling and map loading. Leave time for EndPlay and restore_after_play's 30 s wait.
REGISTERED = time.monotonic()
DEADLINE = REGISTERED + LATENT_TIMEOUT - 60


@u.AutomationScheduler.add_latent_command
def basketball():
    result = {"engine": u.SystemLibrary.get_engine_version(), "fixtures": {}, "play": [], "shots": {}}
    step = "waiting for the first tick"

    def check_time(reason):
        now = time.monotonic()
        if now >= DEADLINE:
            raise RuntimeError(f"Timed out after {now - REGISTERED:.1f}s at {step} ({reason}): {json.dumps(result, default=str)[:3000]}")

    def progress(label):
        nonlocal step
        check_time("before " + label)
        step = label
        u.log(f"LUNDEN_BASKETBALL_STEP {time.monotonic() - REGISTERED:.1f}s {step}")

    progress("loading " + WORLD)
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed map is required")
    # (the pictures at 13:00 like the web's, as test_hand.py does)
    for sky in u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")):
        for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
            sky.set_editor_property(name, value)
    RESULTS.mkdir(parents=True, exist_ok=True)

    def wait(reason):
        check_time(reason)
        yield
        check_time(reason)

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def key(name):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", player)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", player)
        yield from frames(.25)

    def prop(name):
        return ctrl.get_editor_property(name)

    def put(**values):
        for name, value in values.items():
            ctrl.set_editor_property(name, value)

    def photo(name):
        if not RHI:
            return
        progress("capturing " + name)
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(target, requested)

    def stand(feet, look_at):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(feet + u.Vector(0, 0, half + 3), False, True):
            raise RuntimeError(f"Could not stand at {xyz(feet)}")
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), look_at))
        yield from frames(.2)

    def ground_under(x, y, top=400):
        hit = u.SystemLibrary.line_trace_single(game, u.Vector(x, y, top), u.Vector(x, y, -400), u.TraceTypeQuery.ECC_VISIBILITY, False,
                                               [pawn], u.DrawDebugTrace.NONE, True)
        hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
        parts = hit.to_tuple() if hit else None
        return parts[4].z if parts and parts[0] else 0.0

    def held_index():
        return hand.get_editor_property("Held")

    def take_ball(label):
        """E on the ball wherever it is (its holder or the ground), from 90 cm away."""
        progress("taking the ball " + label)
        at = ball.get_actor_location()
        floor = ground_under(at.x + 90, at.y, at.z + 50)
        yield from stand(u.Vector(at.x + 90, at.y, floor), at)
        yield from key("E")
        if held_index() != index:
            raise RuntimeError(f"E must take the ball ({label}): held {held_index()}, ball {xyz(ball.get_actor_location())}")
        result["play"].append({"step": "take", "label": label, "slot": hand.get_editor_property("ActiveSlot"),
                               "slots": list(hand.get_editor_property("SlotItems"))})

    def throw(label, eye_feet, look_at):
        progress("throwing " + label)
        yield from stand(eye_feet, look_at)
        before = prop("Shots"), prop("Baskets"), prop("Points")
        yield from key("LeftMouseButton")
        if prop("Shots") != before[0] + 1 or held_index() != -1 or not prop("Loose"):
            raise RuntimeError(f"A click must shoot the ball ({label}): shots {prop('Shots')}, held {held_index()}")
        seen = {"scoredAt": None, "returning": False, "badge": None}
        start = elapsed()
        while prop("Flying") or prop("Returning"):
            if prop("Baskets") != before[1] and seen["scoredAt"] is None:
                seen["scoredAt"] = round(elapsed() - start, 3)
                seen["badge"] = prop("BadgeText")
                yield from frames(.35)
                yield from photo(label + "-basket")
            seen["returning"] = seen["returning"] or prop("Returning")
            if elapsed() - start > 25:
                raise RuntimeError(f"The ball never came to rest ({label}): {xyz(ball.get_actor_location())}")
            yield from wait(label)
        yield from frames(.3)
        out = {"step": "shot", "label": label, "aim": xyz(prop("Aim")), "aimRim": prop("AimRim"), "baskets": prop("Baskets") - before[1],
               "points": prop("Points") - before[2], "rest": xyz(ball.get_actor_location()), **seen}
        result["play"].append(out)
        return out

    progress("starting PIE")
    closing = False
    saved = save_isolation.isolate()
    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = u.GameplayStatics.get_all_actors_with_tag(game, "basket:controller") if game else []
            if pawn and ctrls and ctrls[0].get_editor_property("Ball"):
                break
            yield from wait("starting normal PIE")
        progress("waiting for the hand's homes")
        ctrl, = ctrls
        player = pawn.get_controller()
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        ball = prop("Ball")
        index = list(hand.get_editor_property("ItemTags")).index(prop("BallTag"))
        while not hand.get_editor_property("HomeReady"):
            yield from wait("the hand's homes")
        home = ball.get_actor_transform()

        # 1. the web fixtures, called directly
        progress("checking collisions")
        worst = 0
        for case in CONTRACT["fixtures"]["collisions"]:
            put(C=vec(case["c"]), V=vec(case["v"]), Hit=0.0)
            ctrl.call_method("HoopCollide")
            got_c, got_v, hit = prop("C"), prop("V"), prop("Hit")
            miss = max(math.dist(xyz(got_c), case["c1"]), math.dist(xyz(got_v), case["v1"]) / 100, abs(hit - case["hit"]) / 100)
            worst = max(worst, miss)
            if miss > 1e-3:
                debug = {k: xyz(prop(k)) for k in ("RimLocal", "LcNow", "LvNow", "DebugQ")}
                debug["DebugL"] = prop("DebugL")
                raise RuntimeError(f"Hoop.collide '{case['name']}' differs: C {xyz(got_c)} vs {case['c1']}, V {xyz(got_v)} vs {case['v1']}, hit {hit}; {debug}")
        result["fixtures"]["collisions"] = {"cases": len(CONTRACT["fixtures"]["collisions"]), "worstCm": worst}
        put(Jitter=0.0)
        result["fixtures"]["shots"] = []
        for shot in CONTRACT["fixtures"]["shots"]:
            progress("checking flight " + shot["name"])
            view = u.MathLibrary.make_rot_from_x(vec(shot["forward"]))
            start, velocity = ctrl.call_method("AimShot", (vec(shot["eye"]), view))
            aim_miss, v_miss = math.dist(xyz(start), shot["from"]), math.dist(xyz(velocity), shot["v"])
            # (an aim at the rim is exact; an aim at the ground meets the car park's real surface, not the fixture's plane)
            on_rim = prop("AimRim")
            if aim_miss > 0.05 or v_miss > (0.05 if on_rim else 0.005 * math.hypot(*shot["v"])):
                raise RuntimeError(f"onUse '{shot['name']}': from {xyz(start)} vs {shot['from']}, v {xyz(velocity)} vs {shot['v']}")
            # the flight frame by frame up to the first touch of the ground (then the real car park takes over)
            put(C=vec(shot["from"]), V=vec(shot["v"]), Flying=True, Loose=True, Returning=False, OutTimer=0.0, Air=0.0, Armed=True,
                ShotOrigin=vec(shot["eye"]))
            baskets = prop("Baskets")
            ground = next((i for i, f in enumerate(shot["path"]) if f["c"][2] <= CONTRACT["constants"]["ballR"] + 1.5), len(shot["path"]))
            worst, scored_at = 0, -1
            for i in range(min(ground, len(shot["path"]))):
                ctrl.call_method("Step", (DT,))
                worst = max(worst, math.dist(xyz(prop("C")), shot["path"][i]["c"]))
                if prop("Baskets") != baskets and scored_at < 0:
                    scored_at = i
            if worst > (1.0 if on_rim else 2.0) or scored_at != shot["scoredAt"]:  # (the ground: the car park's own surface)
                raise RuntimeError(f"Flight '{shot['name']}' differs: {worst:.3f} cm, basket at {scored_at} vs {shot['scoredAt']}")
            result["fixtures"]["shots"].append({"name": shot["name"], "aimRim": on_rim, "fromCm": aim_miss, "velocityCmS": v_miss, "frames": ground,
                                                "worstCm": worst, "scoredAt": scored_at, "points": prop("LastPoints") if scored_at >= 0 else 0})
        progress("checking the return")
        for fx in CONTRACT["fixtures"]["returns"]:
            put(C=vec(fx["start"]), V=u.Vector(), Flying=False, Loose=True, Returning=False, OutTimer=0.0)
            worst = 0
            for i, frame in enumerate(fx["path"]):
                ctrl.call_method("Step", (DT,))
                c = prop("C")
                worst = max(worst, math.dist([c.x, c.y], frame["c"][:2]))
                if prop("Returning") != frame["returning"]:
                    raise RuntimeError(f"Return frame {i}: returning {prop('Returning')} vs {frame['returning']}")
            if worst > 0.5:
                raise RuntimeError(f"The return differs from the web by {worst:.3f} cm")
            result["fixtures"]["return"] = {"frames": len(fx["path"]), "worstCm": worst, "end": xyz(prop("C"))}
        # back to the game: the ball in its holder, no score, the real jitter
        put(Loose=False, Flying=False, Returning=False, Baskets=0, Points=0, Shots=0, BadgeT=0.0, Swish=0.0,
            Jitter=CONTRACT["constants"]["jitter"])
        ball.set_actor_transform(home, False, True)
        yield from frames(.3)

        # 2. ordinary play
        yield from take_ball("from the holder")
        rim = vec(CONTRACT["hoop"]["rimCentre"])
        made_eye = vec(CONTRACT["fixtures"]["shots"][0]["eye"])
        made = None
        for attempt in range(3):  # (the web's own ±1.5 % jitter: a short shot can still rim out)
            made = yield from throw("made" if attempt == 0 else f"made-{attempt + 1}", u.Vector(made_eye.x, made_eye.y, ground_under(made_eye.x, made_eye.y)), rim)
            if made["baskets"]:
                break
            yield from take_ball("after a rimmed shot")
        if made["baskets"] != 1 or made["points"] != 2 or made["badge"] != CONTRACT["texts"]["two"]:
            raise RuntimeError(f"A shot at the rim must score two: {made}")
        yield from take_ball("where it lay after the basket")
        yield from frames(.3)
        yield from photo("held")
        miss = CONTRACT["fixtures"]["shots"][1]
        miss_eye = vec(miss["eye"])
        out = yield from throw("missed", u.Vector(miss_eye.x, miss_eye.y, ground_under(miss_eye.x, miss_eye.y)),
                               miss_eye + vec(miss["forward"]) * 300)
        if out["baskets"] or out["aimRim"]:
            raise RuntimeError(f"Looking away from the rim must miss: {out}")
        yield from photo("missed")
        # out over the court's east edge (B.return.outBounds.x1): back to the return spot
        yield from take_ball("for the long throw")
        east = prop("BoundsMax").x
        feet = u.Vector(east - 450, -990, ground_under(east - 450, -990))
        far = yield from throw("out", feet, u.Vector(east + 600, -990, 250))
        spot = prop("ReturnSpot")
        landed = ball.get_actor_location()
        if not far["returning"] or math.dist([landed.x, landed.y], [spot.x, spot.y]) > 10:
            raise RuntimeError(f"A ball out of bounds must come back to {xyz(spot)}: {far}")
        yield from stand(u.Vector(spot.x - 250, spot.y + 120, ground_under(spot.x - 250, spot.y + 120)), landed)
        yield from photo("returned")
        # E: take it, put it down on the ground, take it again
        yield from take_ball("at the return spot")
        yield from frames(.2)
        progress("putting the ball down")
        tries = []
        for pitch in (-55, -35, -70):
            player.set_control_rotation(u.Rotator(pitch=pitch, yaw=player.get_control_rotation().yaw))
            yield from frames(.5)
            yield from key("E")
            tries.append({"pitch": pitch, "held": held_index(), "spot": xyz(hand.get_editor_property("Spot")),
                          "spotDistance": hand.get_editor_property("SpotDistance"), "hit": str(hand.get_editor_property("HitActor"))[:80]})
            if held_index() == -1:
                break
        if held_index() != -1:
            raise RuntimeError(f"E must put the ball down: {tries}")
        result["play"].append({"step": "put down", "at": xyz(ball.get_actor_location())})
        yield from take_ball("after putting it down")
        progress("writing results")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_BASKETBALL_PIE_OK " + json.dumps(result, ensure_ascii=False))
    except GeneratorExit:
        closing = True
        raise
    finally:
        u.log(f"LUNDEN_BASKETBALL_STEP {time.monotonic() - REGISTERED:.1f}s ending PIE after {step}")
        if editor.get_game_world():
            levels.editor_request_end_play()
        if not closing:
            yield from save_isolation.restore_after_play(saved, editor)
        elif not editor.get_game_world():
            saved.restore()
        else:
            # close() cannot yield. EndPlay can still write the slots, so keep the user's backups for isolate().
            u.log_warning("LUNDEN_BASKETBALL PIE still active on close; next isolate() will recover .before-test saves")
