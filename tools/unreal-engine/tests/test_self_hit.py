"""#2348: our own figures flinch when we are hit, and the mirror image shows the lightsaber's cut (src/avatarhit.js
flinchSelf, src/combat.js hurt, src/ghosts.js swingSelf), on the ordinary L_Lunden (-WithRhi).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_self_hit.

1. E takes the saber off its pegboard in Sovrum 2 (real input); then we stand in front of the hall mirror.
2. A hurt (BP_LundenNerf.OnHurt, as the room's `hurt` row) with another player holding a blaster on our left: the mirror
   image's and the first-person body's torsos bend to the right (away from the shooter) and the head with them, the
   mirror image's face grimaces, and both settle to nothing within a second (BP_LundenAvatar.HitTorso / HitHead, the
   mirror image's head bone).
   (An older launcher's five-field row: OnHurtBy("", false), the shooter taken as the nearest armed figure.)
3. A hurt with nobody armed shown: a hit from the front, the torso folds forwards and the head whips back.
3b. The row names the shooter (OnHurtBy, the room's `by`), unarmed on our left: still bent to the right. A head hit
   (`head`) from there: the head turns away first and far, the torso only a little and late. Two hits 0.1 s apart add up
   (HitFx sums the kicks). A shooter not shown: a hit from the front.
4. A left click swings the saber: the mirror image's cut (SwingSw up to 1 and back to 0 within SWING s) sweeps its right
   hand across, then it returns to the held pose.
Pictures under Saved/SelfHit2348 (also a head hit and two hits at once). Logs LUNDEN_SELF_HIT_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
NERF = "/Game/Lunden/Nerf/BP_LundenNerf.BP_LundenNerf_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
SABER = json.loads((REPO / "tools/unreal-engine/saber-contract.json").read_text(encoding="utf-8"))
HALL = json.loads((REPO / "tools/unreal-engine/avatar-looks.json").read_text(encoding="utf-8"))["mirror"]
LOOK = "012340100177"
OUT = PROJECT / "Saved/SelfHit2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_SELF_HIT {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def wait_for(action, reason, timeout=30.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = action()
        if found:
            return found
        yield
    raise RuntimeError(reason)


def hit_of(response):
    if isinstance(response, tuple):
        response = response[-1] if response[0] else None
    data = response.to_tuple() if response else None
    return data if data and data[0] else None


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    editor_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_with_tag(editor_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    original = save_isolation.isolate()
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        pc = pawn.get_controller()
        receiver = pawn.get_component_by_class(u.load_class(None, PEERS))
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        ctrl = (yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(game, "saber:controller"), "No saber controller", 120))[0]
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
                                     "The hall mirror did not stream", 120)
        nerf = yield from wait_for(lambda: u.GameplayStatics.get_actor_of_class(game, u.load_class(None, NERF)), "No BP_LundenNerf")
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def frames(seconds):
            end = now() + seconds
            while now() < end:
                yield

        def key(name, settle=.25):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
            yield from frames(settle)

        def ground(where, top=150):
            data = hit_of(u.SystemLibrary.line_trace_single(game, where + u.Vector(0, 0, top), where - u.Vector(0, 0, 400),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True))
            return data[5] if data else where

        # (#2352: L_Lunden streams Level_klubbhus_popcorn, which is not committed; without it the hand's RestoreHome never
        # finishes in a fresh checkout and E takes nothing. Then the test puts the saber in the hand with Take itself.)
        end = time.monotonic() + 60
        while not hand.get_editor_property("HomeReady") and time.monotonic() < end:
            yield
        homes = bool(hand.get_editor_property("HomeReady"))
        result["homeReady"] = homes
        # 1. the saber off its hooks (test_saber.py's stance), then in front of the hall mirror
        home = ctrl.get_editor_property("Saber").get_actor_transform()
        at = u.MathLibrary.transform_location(home, u.Vector(*SABER["carry"]["grab"]["centre"]))
        pawn.set_actor_location(u.Vector(at.x + 95, at.y, SABER["saber"]["floor"] + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))
        yield from frames(.3)
        index = list(hand.get_editor_property("ItemTags")).index(SABER["carry"]["id"])
        if homes:
            yield from key("E", .4)
            if hand.get_editor_property("Held") != index:
                yield from key("E", .4)
        else:
            box, = u.GameplayStatics.get_all_actors_with_tag(game, "carry:" + SABER["carry"]["id"])
            hand.call_method("Take", (index, box.get_attach_parent_actor(), box))
            yield from frames(.4)
        check("the_saber_is_taken", hand.get_editor_property("Held") == index, held=hand.get_editor_property("Held"))
        view = u.Vector(*HALL["view"]["unreal"])
        feet = ground(u.Vector(view.x, view.y, 100))
        pawn.set_actor_location(u.Vector(feet.x, feet.y, feet.z + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.5)
        glass = u.Vector(*HALL["centre"])

        def face_mirror():
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                        glass + u.Vector(0, 0, 25)))

        face_mirror()
        own = yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "No mirror figure")
        body = yield from wait_for(lambda: mirror.get_editor_property("FirstPersonRest"), "No first-person body")
        look = own.get_editor_property("Look")
        look.call_method("ApplyLook", (LOOK,))
        look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)  # (no idle gesture in the way)
        body.get_editor_property("Look").set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)
        # (and no weight shift from leg to leg either: its random hip sway moves the head sideways by several cm, avatar_idle.py)
        for name, value in (("IdleW", 0.0), ("IdleWFrom", 0.0), ("IdleWTo", 0.0), ("IdleWT", 1.0), ("IdleWDur", 1.0), ("IdleWWait", 1e6)):
            look.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
        figure = look.get_editor_property("Figure")
        yield from frames(1.5)
        check("the_mirror_image_holds_the_saber", mirror.get_editor_property("HeldKeys")[mirror.get_editor_property("HeldIndex")] == "saber"
              if mirror.get_editor_property("HeldIndex") >= 0 else False, index=mirror.get_editor_property("HeldIndex"))

        # another player (holding a blaster or nothing), resent like the launcher's table
        peer = {"at": None, "holding": "nerf"}

        def send():
            lines = ["1\tself"]
            if peer["at"] is not None:
                a = peer["at"]
                lines.append("\t".join(["p-shoot", "Skytt", LOOK, *[f"{v:.2f}" for v in (a.x, a.y, a.z)], "0.00", "0.00", "0", "0", "0", "0.00"]))
                lines.append(f"i\tp-shoot\t{peer['holding']}")
            receiver.call_method("ApplyPeers", ("\n".join(lines),))

        def read():
            t, h = own.get_editor_property("HitTorso"), own.get_editor_property("HitHead")
            bt = body.get_editor_property("HitTorso")
            head = figure.get_socket_location("head") - feet
            r = figure.get_socket_location("handR") - feet
            return {"torso": [round(t.roll, 2), round(t.pitch, 2), round(t.yaw, 2)], "headRot": [round(h.roll, 2), round(h.pitch, 2), round(h.yaw, 2)],
                    "bodyTorso": [round(bt.roll, 2), round(bt.pitch, 2), round(bt.yaw, 2)],
                    "head": [round(head.x, 1), round(head.y, 1), round(head.z, 1)], "handR": [round(r.x, 1), round(r.y, 1), round(r.z, 1)],
                    "flinch": round(float(look.get_editor_property("FlinchT")), 2), "sw": round(float(mirror.get_editor_property("SwingSw")), 3)}

        def run_for(seconds, samples=None):
            start, sent = now(), -1.0
            while now() < start + seconds:
                if now() - start >= sent + 0.2 or sent < 0:
                    sent = 0.0 if sent < 0 else sent + 0.2
                    send()
                if samples is not None:
                    samples.append(read())
                yield

        def until(caught, limit=2.0):
            start = now()
            while not caught(read()):
                if now() - start > limit:
                    raise RuntimeError("The picture's moment never came")
                send()
                yield

        def shot(name):
            u.GameplayStatics.set_global_time_dilation(game, 0.001)
            face_mirror()
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            u.GameplayStatics.set_global_time_dilation(game, 1.0)

        left = ground(u.Vector(feet.x - 40, feet.y - 160, feet.z + 50))  # on our left (we face +X, the glass)
        peer["at"] = left
        yield from run_for(1.5)
        face_mirror()
        rest = read()
        check("standing_still_has_no_offsets", rest["torso"] == [0, 0, 0] and rest["headRot"] == [0, 0, 0] and rest["bodyTorso"] == [0, 0, 0]
              and rest["sw"] == 0, **rest)
        yield from shot("unreal-mirror-standing")

        # 2. hurt with the armed player on our left: both bodies bend to our right, away from the shot
        flinches = mirror.get_editor_property("OwnFlinches")
        nerf.call_method("OnHurtBy", ("", False))
        side = []
        yield from run_for(1.3, side)
        bent = max(side, key=lambda s: s["torso"][1])
        check("a_hit_from_the_left_bends_both_bodies_to_the_right",
              mirror.get_editor_property("OwnFlinches") == flinches + 1 and bent["torso"][1] > 5 and bent["bodyTorso"] == bent["torso"]
              and max(s["head"][1] for s in side) > rest["head"][1] + 3 and max(s["flinch"] for s in side) > 0.3, **bent,
              headY=max(s["head"][1] for s in side))
        check("and_settles", side[-1]["torso"] == [0, 0, 0] and side[-1]["headRot"] == [0, 0, 0] and side[-1]["bodyTorso"] == [0, 0, 0]
              and abs(side[-1]["head"][1] - rest["head"][1]) < 2, **side[-1])

        # 3. nobody armed: a hit from the front folds the torso and whips the head back
        peer["holding"] = ""
        yield from run_for(0.6)
        nerf.call_method("OnHurtBy", ("", False))
        front = []
        yield from run_for(1.3, front)
        peak = max(front, key=lambda s: s["torso"][0])
        check("unknown_shooter_is_a_front_hit", peak["torso"][0] > 10 and min(s["headRot"][0] for s in front) < -6
              and abs(peak["torso"][1]) < 1 and front[-1]["torso"] == [0, 0, 0], **peak, whip=min(s["headRot"][0] for s in front))

        # 3b. the row's shooter (unarmed, on our left), a head hit, two hits at once, a shooter not shown
        named = []
        nerf.call_method("OnHurtBy", ("p-shoot", False))
        yield from run_for(1.3, named)
        top = max(named, key=lambda s: s["torso"][1])
        check("the_rows_shooter_bends_us_away_from_it", top["torso"][1] > 5 and abs(top["torso"][0]) < 4 and named[-1]["torso"] == [0, 0, 0],
              **top)
        heady = []
        nerf.call_method("OnHurtBy", ("p-shoot", True))
        yield from run_for(1.3, heady)
        turned = max(heady, key=lambda s: s["headRot"][1])
        first_head = next((i for i, s in enumerate(heady) if abs(s["headRot"][1]) > 1), 99)
        first_torso = next((i for i, s in enumerate(heady) if abs(s["torso"][1]) > 0.3), 99)
        check("a_head_hit_turns_the_head_first_and_the_torso_a_little",
              turned["headRot"][1] > 8 and 0.5 < max(s["torso"][1] for s in heady) < 5 and first_head <= first_torso
              and heady[-1]["headRot"] == [0, 0, 0] and heady[-1]["torso"] == [0, 0, 0], **turned,
              torsoMax=max(s["torso"][1] for s in heady), firstHead=first_head, firstTorso=first_torso)
        twice = []
        nerf.call_method("OnHurtBy", ("p-shoot", False))
        yield from run_for(0.1, twice)
        nerf.call_method("OnHurtBy", ("p-shoot", False))
        yield from run_for(1.3, twice)
        summed = max(twice, key=lambda s: s["torso"][1])
        check("two_hits_at_once_add_up", top["torso"][1] * 1.3 < summed["torso"][1] <= 34.4 and twice[-1]["torso"] == [0, 0, 0],
              **summed, single=top["torso"][1])
        gone = []
        nerf.call_method("OnHurtBy", ("p-gone", False))
        yield from run_for(1.3, gone)
        fold = max(gone, key=lambda s: s["torso"][0])
        check("a_shooter_not_shown_is_a_front_hit", fold["torso"][0] > 10 and abs(fold["torso"][1]) < 1, **fold)

        # 4. a real click swings the saber: the mirror image's cut sweeps the right hand across and back
        yield from frames(.5)
        held_hand = read()["handR"]
        swings = mirror.get_editor_property("OwnSwings")
        cut = []
        def swing():
            before = ctrl.get_editor_property("Swings")
            for _ in range(2):
                yield from key("LeftMouseButton", 0.0)
                if ctrl.get_editor_property("Swings") > before:
                    return
            # (without the hand's homes, see above, the click is not taken: the saber's own Use, as a click's)
            result["swingByUse"] = result.get("swingByUse", 0) + 1
            ctrl.call_method("Use", (ctrl.get_editor_property("SwingFull") * 0.5,))

        yield from swing()
        yield from run_for(0.6, cut)
        top = max(cut, key=lambda s: s["sw"])
        moved = max(((s["handR"][0] - held_hand[0]) ** 2 + (s["handR"][1] - held_hand[1]) ** 2 + (s["handR"][2] - held_hand[2]) ** 2) ** 0.5 for s in cut)
        back = read()
        check("a_click_swings_the_mirror_images_saber",
              ctrl.get_editor_property("Swings") >= 1 and mirror.get_editor_property("OwnSwings") == swings + 1 and top["sw"] > 0.9
              and moved > 15 and back["sw"] == 0, top=top, movedCm=round(moved, 1), heldHand=held_hand, back=back["handR"])

        # pictures: the hit from the left at the torso's peak (the counter only, so no red flash) and the cut at its middle
        peer["holding"] = "nerf"
        yield from run_for(1.5)
        nerf.set_editor_property("HurtBy", "p-shoot")
        nerf.set_editor_property("HurtHead", False)
        mirror_hurts = nerf.get_editor_property("HurtsTaken")
        nerf.set_editor_property("HurtsTaken", mirror_hurts + 1)
        yield from until(lambda s: s["torso"][1] > 11)
        yield from shot("unreal-mirror-hit-left")
        yield from run_for(1.5)
        # (a head hit from the left 0.1 s on; two hits 0.1 s apart, 0.2 s after the first: web self-head-left / self-twice-left)
        nerf.set_editor_property("HurtHead", True)
        nerf.set_editor_property("HurtsTaken", nerf.get_editor_property("HurtsTaken") + 1)
        yield from until(lambda s: s["headRot"][1] > 12)
        yield from shot("unreal-mirror-head-left")
        yield from run_for(1.5)
        nerf.set_editor_property("HurtHead", False)
        nerf.set_editor_property("HurtsTaken", nerf.get_editor_property("HurtsTaken") + 1)
        yield from run_for(0.1)
        nerf.set_editor_property("HurtsTaken", nerf.get_editor_property("HurtsTaken") + 1)
        yield from until(lambda s: s["torso"][1] > top["torso"][1] * 1.25)
        yield from shot("unreal-mirror-twice-left")
        yield from run_for(1.5)
        yield from swing()
        yield from until(lambda s: s["sw"] > 0.9, 1.0)
        yield from shot("unreal-mirror-swing")
        yield from run_for(0.5)
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_SELF_HIT_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_SELF_HIT_OK")
