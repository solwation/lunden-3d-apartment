"""#2348: another player's figure flinches when hit and collapses when knocked out (src/avatarhit.js, src/avatarknock.js,
src/ghosts.js noteLives), on the ordinary L_Lunden (-WithRhi).

The other player comes through the production receiver with the launcher's "lv" rows (lives, nearest armed player). A
drop with a shooter in front folds the torso forwards while the head whips back, without a grimace (on the web only the
shooter and the target see it); a hit from its left bends it to the right; both settle to nothing within a second. Two drops 0.1 s apart add up (HitFx sums the kicks). A drop with nobody armed near is no flinch, and a
rise without a teleport (a heal) is no knockout. A rise together with a teleport sinks the figure and topples it away
from the shooter where it stood, without its name tag, while its actor (the pick box, the dart body) is at the new place
already, and then it stands there. A figure holding a blaster lets its arms hang slack while it falls. In the room's real order
(cloudflare/players.js: the reset lives at once, still at the old place, the teleport a round trip later, in another
snapshot) the rise alone is no knockout yet, and the teleport after it is, toppling it away from the shooter of the rise.

Our own hit (BP_LundenNerf.OnHit, the room's `hit` row; peer_shot_hit.py ShowShotHit): a head hit from us turns the head
back and barely moves the torso and grimaces, and the lv drop that follows is no second flinch; when the lv drop (the body hit, from
us) came a moment before, the head hit replaces it; a body hit followed by its lv drop is one flinch, and so is a lethal
hit followed by its knockout (the reset lives, then the teleport a round trip later). Logs
LUNDEN_PEER_KNOCK_OK.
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
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
NERF = "/Game/Lunden/Nerf/BP_LundenNerf.BP_LundenNerf_C"
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["riverFishing"]
LOOK = "012340100177"
OUT = PROJECT / "Saved/PeerKnock2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_KNOCK {name}: {'ok' if ok else 'FAILED'} {detail}")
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
    game = pc = None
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

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def ground(where, top=150):
            data = hit_of(u.SystemLibrary.line_trace_single(game, where + u.Vector(0, 0, top), where - u.Vector(0, 0, 400),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True))
            return data[5] if data else where

        stance = u.Vector(*SPEC["castSpotCm"]) - u.Vector(0, 435, -65)
        feet = ground(stance)
        far = ground(stance + u.Vector(0, -2000, 0))  # the start a knocked-out player is sent to (20 m on)
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pawn.set_actor_location(feet + u.Vector(30, 260, 60), False, True)  # on its right side
        state = {"at": feet, "lives": "5", "shooter": None, "holding": None}
        peer_class = u.load_class(None, PEER)

        def send():
            at = state["at"]
            row = ["p-knock", "Träffad", LOOK, *[f"{v:.2f}" for v in (at.x, at.y, at.z)], "0.00", "0.00", "0", "0", "0", "0.00"]
            s = state["shooter"]
            lv = f"lv\tp-knock\t{state['lives']}\t" + (f"{s[0]:.1f}\t{s[1]:.1f}" if s else "\t")
            held = f"\ni\tp-knock\t{state['holding']}" if state["holding"] is not None else ""
            receiver.call_method("ApplyPeers", ("1\tself\n" + "\t".join(row) + "\n" + lv + held,))

        def peer():
            return next((a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-knock"), None)

        def parts():
            child = next(c for c in peer().get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            avatar = child.get_editor_property("child_actor")
            body = next(c for c in avatar.get_components_by_class(u.SkeletalMeshComponent) if c.get_name() == "Body")
            look = next(c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
            return child, avatar, body, look

        def read():
            child, avatar, body, look = parts()
            fig = peer()
            at = fig.get_actor_location()
            head = body.get_socket_location("head")
            torso, top = avatar.get_editor_property("HitTorso"), avatar.get_editor_property("HitHead")
            tag = next(c for c in fig.get_components_by_class(u.TextRenderComponent) if c.get_name() == "NameTag")
            pick = next(c for c in fig.get_components_by_class(u.BoxComponent) if c.get_name() == "Pick").get_world_location()
            drawn = child.get_world_location()
            return {"head": [round(head.x - feet.x, 1), round(head.y - feet.y, 1), round(head.z - feet.z, 1)],
                    "actor": [round(at.x - feet.x, 1), round(at.y - feet.y, 1)],
                    "pick": [round(pick.x - feet.x, 1), round(pick.y - feet.y, 1)],
                    "drawn": [round(drawn.x - feet.x, 1), round(drawn.y - feet.y, 1)],
                    "slack": bool(look.get_editor_property("ArmsSlack")),
                    "arms": [round(float(look.get_editor_property("HandRAlpha")), 2), round(float(look.get_editor_property("HandLAlpha")), 2)],
                    "kicks": [round(float(k), 2) for k in fig.get_editor_property("KickAt")],
                    "torso": [round(torso.roll, 2), round(torso.pitch, 2), round(torso.yaw, 2)],
                    "headRot": [round(top.roll, 2), round(top.pitch, 2), round(top.yaw, 2)],
                    "flinch": round(float(look.get_editor_property("FlinchT")), 2),
                    "tagHidden": bool(tag.get_editor_property("hidden_in_game")),
                    "tilt": round(float(fig.get_editor_property("KnockTilt")), 3), "knock": bool(fig.get_editor_property("KnockOn"))}

        def run_for(seconds, samples=None):
            start, sent = now(), -1.0
            while now() < start + seconds:
                if now() - start >= sent + 0.2 or sent < 0:
                    sent = 0.0 if sent < 0 else sent + 0.2
                    send()
                if samples is not None and peer():
                    samples.append(read())
                yield

        def shot(name):
            u.GameplayStatics.set_global_time_dilation(game, 0.001)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                        feet + u.Vector(40, 0, 80)))
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            u.GameplayStatics.set_global_time_dilation(game, 1.0)

        def until(caught, limit=2.0):
            start, sent = now(), -1.0
            while not caught(read()):
                if now() - start > limit:
                    raise RuntimeError("The picture's moment never came")
                if now() - start >= sent + 0.2 or sent < 0:
                    sent = 0.0 if sent < 0 else sent + 0.2
                    send()
                yield

        yield from run_for(2.5)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), feet + u.Vector(0, 0, 100)))
        _, _, _, look = parts()
        look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)  # (no idle gesture in the way)
        yield from run_for(1.0)
        rest = read()
        check("standing_still_has_no_offsets", rest["torso"] == [0, 0, 0] and rest["headRot"] == [0, 0, 0] and not rest["knock"]
              and not rest["tagHidden"], **rest)

        # a hit from the front (the shooter 5 m ahead of it, the figure faces +X)
        state["shooter"], state["lives"] = (feet.x + 500, feet.y), "4"
        front = []
        yield from run_for(1.3, front)
        peak = max(front, key=lambda s: s["torso"][0])
        check("a_front_hit_folds_the_torso_and_whips_the_head_back",
              peak["torso"][0] > 10 and min(s["headRot"][0] for s in front) < -6 and peak["head"][0] > rest["head"][0] + 3,
              **peak, whip=min(s["headRot"][0] for s in front))
        check("an_onlookers_hit_does_not_grimace", max(s["flinch"] for s in front) < 0.05,
              flinch=max(s["flinch"] for s in front))
        check("and_settles", front[-1]["torso"] == [0, 0, 0] and front[-1]["headRot"] == [0, 0, 0]
              and abs(front[-1]["head"][0] - rest["head"][0]) < 2, **front[-1])

        # a hit from its left (the shooter on -Y): the torso bends away, to its right (+Y)
        state["shooter"], state["lives"] = (feet.x, feet.y - 500), "3"
        side = []
        yield from run_for(1.3, side)
        bent = max(side, key=lambda s: s["head"][1])
        check("a_hit_from_the_left_bends_it_to_the_right", bent["torso"][1] > 5 and bent["head"][1] > rest["head"][1] + 3, **bent)

        # two hits 0.1 s apart from the front add up (HitFx sums the kicks)
        state["shooter"], state["lives"] = (feet.x + 500, feet.y), "2"
        twice = []
        yield from run_for(0.1, twice)
        state["lives"] = "1"
        yield from run_for(1.3, twice)
        summed = max(twice, key=lambda s: s["torso"][0])
        check("two_hits_at_once_add_up", peak["torso"][0] * 1.3 < summed["torso"][0] <= 34.4 and twice[-1]["torso"] == [0, 0, 0],
              **summed, single=peak["torso"][0])

        # nobody armed near: no flinch; a heal without a teleport: no knockout
        state["shooter"], state["lives"] = None, "0"
        alone = []
        yield from run_for(1.0, alone)
        state["lives"] = "1"
        healed = []
        yield from run_for(1.0, healed)
        check("no_shooter_no_flinch_and_a_heal_is_no_knockout",
              all(s["torso"] == [0, 0, 0] for s in alone + healed) and not any(s["knock"] for s in alone + healed),
              last=healed[-1])

        # the knockout: the lives back up with a teleport, the shooter behind it, so it falls forwards (+X) where it stood
        state["shooter"], state["lives"], state["at"] = (feet.x - 500, feet.y), "5", far
        fallen = []
        yield from run_for(1.25, fallen)
        low = min(fallen, key=lambda s: s["head"][2])
        away = round(far.y - feet.y, 1)
        check("a_knockout_topples_it_away_from_the_shooter_where_it_stood",
              low["knock"] and low["tagHidden"] and abs(low["drawn"][0]) < 2 and abs(low["drawn"][1]) < 2
              and low["head"][2] < 60 and low["head"][0] > rest["head"][0] + 60, **low)
        check("only_its_drawing_stays_its_pick_box_is_at_the_new_place",
              abs(low["actor"][1] - away) < 5 and abs(low["pick"][1] - away) < 5 and abs(low["pick"][0]) < 5, away=away, **low)
        sunk = next((s for s in reversed(fallen) if s["knock"] and s["tilt"] < 0.02), None)  # (the last frame before it topples)
        check("it_sinks_first", sunk is not None and sunk["head"][2] < rest["head"][2] - 5, **(sunk or {}))
        yield from run_for(1.0)
        up = read()
        check("then_it_stands_at_the_new_place", not up["knock"] and not up["tagHidden"] and up["tilt"] == 0
              and abs(up["actor"][1] - (far.y - feet.y)) < 5 and up["head"][2] - (far.z - feet.z) > 140, **up)

        # the room's real order: back at its place with one life (a drop, nobody near), then the lethal hit's reset lives
        # arrive alone at the old place with the shooter behind it, and the respawn's teleport comes 0.8 s later, when
        # nobody armed is near the start any more: the collapse comes with the teleport, forwards (+X), where it stood
        state["at"], state["shooter"], state["lives"], state["holding"] = feet, None, "1", "nerf"
        yield from run_for(2.5)
        armed = read()
        state["shooter"], state["lives"] = (feet.x - 500, feet.y), "5"
        risen = []
        yield from run_for(0.8, risen)
        state["shooter"], state["at"] = None, far
        later = []
        yield from run_for(1.25, later)
        low2 = min(later, key=lambda s: s["head"][2])
        check("in_the_rooms_order_the_rise_waits_for_the_teleport",
              not any(s["knock"] for s in risen) and low2["knock"] and low2["tagHidden"] and abs(low2["actor"][0]) < 2
              and abs(low2["drawn"][1]) < 2 and low2["head"][2] < 60 and low2["head"][0] > rest["head"][0] + 60,
              risen=any(s["knock"] for s in risen), **low2)
        fell = [s for s in later if s["knock"]]  # (the first: the look ticked before the peer's KnockStep set ArmsSlack)
        check("holding_a_blaster_its_arms_hang_slack_while_it_falls",
              armed["arms"][0] > 0.5 and not armed["slack"] and len(fell) > 10 and all(s["slack"] and s["arms"] == [0, 0] for s in fell[1:]),
              armed=armed["arms"], falling=[s["arms"] for s in fell[::6]])
        yield from run_for(1.0)
        up2 = read()
        check("and_it_then_stands_at_the_start", not up2["knock"] and abs(up2["actor"][1] - (far.y - feet.y)) < 5
              and abs(up2["drawn"][1] - (far.y - feet.y)) < 5 and not up2["slack"] and up2["arms"][0] > 0.5, **up2)
        state["holding"] = None

        # pictures from its right side (web: avatar-held.html?key=knock-hit / knock-fall)
        state["at"], state["shooter"], state["lives"] = feet, (feet.x + 500, feet.y), "5"
        yield from run_for(2.0)
        yield from shot("unreal-standing")
        state["lives"] = "4"
        yield from until(lambda s: s["torso"][0] > 14)
        yield from shot("unreal-hit-front")
        yield from run_for(1.5)
        state["shooter"], state["lives"], state["at"] = (feet.x - 500, feet.y), "5", far
        send()
        state["at"] = far
        yield from until(lambda s: s["tilt"] > 1.0)
        yield from shot("unreal-knock-fall")
        yield from run_for(1.5)
        # the same with a blaster (web: the knockout's arms are armTarget.rest whatever it holds)
        state["at"], state["shooter"], state["lives"], state["holding"] = feet, None, "1", "nerf"
        yield from run_for(2.5)
        yield from shot("unreal-armed-standing")
        state["shooter"], state["lives"], state["at"] = (feet.x - 500, feet.y), "5", far
        yield from until(lambda s: s["tilt"] > 1.0)
        yield from shot("unreal-armed-knock-fall")
        yield from run_for(1.5)
        state["holding"] = None

        # our own hit (the room's `hit` row through BP_LundenNerf.OnHit): the figure holds a blaster (a foe), we stand 5 m
        # in front of it; the lv row then names us as the shooter (the launcher's SharedRoom.Struck)
        nerf = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, NERF))
        state["at"], state["shooter"], state["lives"], state["holding"] = feet, None, "5", "nerf"
        yield from run_for(2.0)
        side_at = pawn.get_actor_location()
        pawn.set_actor_location(feet + u.Vector(500, 0, 60), False, True)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), feet + u.Vector(0, 0, 100)))
        yield from run_for(0.5)
        eye = pc.player_camera_manager.get_camera_location()
        ours = (eye.x, eye.y)

        def our_hit(lives, head):
            nerf.call_method("OnHit", (["90", "hit", "p-knock", lives, "0", "10", "1" if head else "0"],))

        hits = nerf.get_editor_property("HitsConfirmed")
        our_hit("4", True)  # the hit first, then its lv drop
        state["shooter"], state["lives"] = ours, "4"
        head_first = []
        yield from run_for(1.3, head_first)
        nod = min(s["headRot"][0] for s in head_first)
        check("our_head_hit_turns_the_head_back_and_barely_the_torso",
              nerf.get_editor_property("HitsConfirmed") == hits + 1 and nod < -12 and max(s["torso"][0] for s in head_first) < 3
              and max(abs(s["torso"][0]) for s in head_first) < 6 and max(s["flinch"] for s in head_first) > 0.3
              and head_first[-1]["headRot"] == [0, 0, 0],
              nod=nod, torso=max(s["torso"][0] for s in head_first), flinch=max(s["flinch"] for s in head_first))

        state["lives"] = "3"  # the lv drop first (a body hit from us), then the room's head hit replaces it
        send()
        yield
        our_hit("3", True)
        lv_first = []
        yield from run_for(1.3, lv_first)
        nod2 = min(s["headRot"][0] for s in lv_first)
        after = lv_first[2:]  # (the first samples still hold the body kick's pose from before the replacement's tick)
        check("a_head_hit_after_its_lv_drop_replaces_the_body_flinch",
              nod2 < -12 and nod2 > nod * 1.4 and max(s["torso"][0] for s in after) < 3
              and max(s["flinch"] for s in lv_first) > 0.3, nod=nod2, single=nod, flinch=max(s["flinch"] for s in lv_first),
              torso=max(s["torso"][0] for s in after), first=[s["torso"][0] for s in lv_first[:3]])

        our_hit("2", False)  # a body hit, then its lv drop: one flinch
        state["lives"] = "2"
        body = []
        yield from run_for(1.3, body)
        fold = max(s["torso"][0] for s in body)
        check("our_body_hit_and_its_lv_drop_are_one_flinch", 10 < fold < peak["torso"][0] * 1.3, fold=fold, single=peak["torso"][0])

        # our lethal hit: the room's reset lives at once at the old place with us as the shooter, its `hit` row (dead), and
        # the teleport 0.8 s later: the hit's flinch is the only one, the knockout that follows kicks no more
        our_hit("1", False)
        state["lives"] = "1"
        yield from run_for(1.5)
        state["lives"] = "5"
        send()
        yield
        struck = now()
        nerf.call_method("OnHit", (["91", "hit", "p-knock", "0", "1", "10", "0"],))
        lethal = []
        yield from run_for(0.8, lethal)
        state["shooter"], state["at"] = None, far
        yield from run_for(1.6, lethal)
        fell3 = [s for s in lethal if s["knock"]]
        new_kicks = sorted({k for s in lethal for k in s["kicks"] if k >= struck - 0.05})
        check("our_lethal_hit_and_its_knockout_are_one_flinch",
              fell3 and len(new_kicks) == 1 and max(s["torso"][0] for s in lethal[:20]) > 10,
              kicks=new_kicks, struck=round(struck, 2),
              fold=max(s["torso"][0] for s in lethal[:20]), knocked=bool(fell3))
        state["at"], state["lives"] = feet, "5"
        yield from run_for(2.5)

        # the picture from its right side (web: avatar-held.html?key=knock-head): a head hit from the front at its peak
        pawn.set_actor_location(side_at, False, True)
        state["holding"] = ""  # (empty-handed, as the web's picture)
        yield from run_for(1.0)
        fig = peer()
        fig.call_method("ShowShotHit", (True, feet.x + 500, feet.y, 2, False))
        yield from until(lambda s: s["headRot"][0] < -18)
        yield from shot("unreal-head-front")
        yield from run_for(1.0)
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_KNOCK_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_KNOCK_OK")
