"""Open the grey electrical cabinet by Sankt Lars väg, take a spray can, spray, change colour and put it back (#3078,
src/elcabinet.js, src/spraycan.js, src/graffiti.js).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_spray
[-ExtraArgs "-LundenPlayersBridge=<dir>"] (a private bridge directory with the `spray-3078-fixture` marker: the test then
also reads the `shared gf …` packets the game wrote for the launcher, as test_graffiti.py, and keeps them in packets.json).

PIE on L_Lunden at 14:00, real input where the web has one:
1. In front of the cabinet with its door shut: the six cans are hidden and their grab boxes off (SprayCan.target).
2. E on the door opens it: the cans show; E on the red can takes it (the controller counts the take, the clink). With no
   points a click does not spray (SprayCan.start's refusal); then the player gets 100 points (love 1).
3. A click with the left mouse button held (HoldOverride stands in for the held button) while the view sweeps across the
   pavement sprays a line: spots of the red can every SPRAY.every s along the view within SPRAY.range, drawn by
   BP_LundenGraffiti (its Count grows by the spots painted), too close ones skipped (SPRAY.gap), each spot's size within the
   web's (size + grow x distance) x 0.85-1.15; each started second costs SCORE.penalties.spray (1 point); letting go stops it.
4. E at its home puts the red can back; E takes the blue can and sprays a second stroke in blue.
5. E puts it back; E on the door shuts it and the cans are hidden again.
Pictures under Saved/Spray3078 when rendering.
"""

import json
import math
from pathlib import Path
import re
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Spray3078"
C = json.loads((REPO / "tools/unreal-engine/spray-contract.json").read_text(encoding="utf-8"))
S = C["spray"]
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)


def xyz(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def bridge_dir():
    args = u.SystemLibrary.get_command_line()
    path = u.SystemLibrary.parse_param_value(args, "-LundenPlayersBridge=") or ""
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        path = path.replace(encoded, decoded)
    bridge = Path(path) if path else None
    return bridge if bridge and (bridge / "spray-3078-fixture").is_file() else None


@u.AutomationScheduler.add_latent_command
def spray():
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed map is required")
    bridge = bridge_dir()
    if bridge:
        for old in bridge.glob("game-*.csv"):
            old.unlink()
        (bridge / "graffiti.csv").unlink(missing_ok=True)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 480
    result = {"engine": u.SystemLibrary.get_engine_version(), "bridge": bool(bridge), "play": [], "shots": {}}
    packets = {}
    RESULTS.mkdir(parents=True, exist_ok=True)

    said = []

    def wait(reason):
        if not said or said[-1] != reason:
            said.append(reason)
            u.log(f"LUNDEN_SPRAY_WAIT {reason}")
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result, default=str)[:3000]}")
        collect()
        yield

    def collect():
        """Every `shared gf` packet the game wrote for the launcher (each game-*.csv is one packet until the launcher reads it)."""
        if not bridge:
            return
        for f in bridge.glob("game-*.csv"):
            try:
                raw = f.read_bytes()
            except OSError:
                continue
            text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace")
            m = re.search(r'"Packet","(.*?)"(?:,|\r?\n|$)', text, re.S)
            if m and m.group(1).startswith("shared\\tgf\\t"):
                packets[m.group(1).replace("\\t", "\t")] = True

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
        eye, ahead = cam.get_camera_location(), cam.get_camera_rotation().get_forward_vector()
        result["shots"][name] = {"size": list(viewport_capture.verify(target, requested)), "eye": xyz(eye), "look": xyz(eye + ahead * 100),
                                 "fov": round(cam.get_fov_angle(), 2)}

    def held():
        return hand.get_editor_property("Held")

    def look_at(point):
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), point))

    def stand_front(back=95):
        pawn.set_actor_location(u.Vector(stand.x, stand.y, bottom + half + 60) + front * (back - 95), False, True)
        pawn.character_movement.stop_movement_immediately()

    def take(i):
        look_at(u.MathLibrary.transform_location(cans[i].get_actor_transform(), u.Vector(*C["cans"][i]["carry"]["grab"]["centre"])))
        yield from frames(.3)
        yield from key("E", .3)
        if held() != index[i] or prop("HeldCan") != i:
            raise RuntimeError(f"E must take can {i}: held {held()} (want {index[i]}), HeldCan {prop('HeldCan')}")

    def put_back(i):
        look_at(homes[i])
        yield from frames(.3)
        yield from key("E", .4)
        if held() != -1 or prop("HeldCan") != -1 or (cans[i].get_actor_location() - homes[i]).length() > 1:
            raise RuntimeError(f"E at its home must put can {i} back: held {held()}, HeldCan {prop('HeldCan')}, at {xyz(cans[i].get_actor_location())}")

    def total():
        t = stats.call_method("TotalScore")
        return t[0] if isinstance(t, tuple) else t

    def click():
        asked = prop("Asks")
        yield from key("LeftMouseButton", .03)
        if prop("Asks") == asked:  # (an injected click is sometimes lost: as test_saber.py)
            result["injectedClickRetries"] = result.get("injectedClickRetries", 0) + 1
            yield from key("LeftMouseButton", .03)

    def stroke(i, yaw0, yaw1, pitch, seconds, name):
        """Hold the button for `seconds` while the view sweeps from yaw0 to yaw1 (degrees off the cabinet's front, looking away
        from it) at `pitch`: the spots painted, skipped and missed and their sizes."""
        away = u.MathLibrary.make_rot_from_x(front).yaw
        player.set_control_rotation(u.Rotator(roll=0, pitch=pitch, yaw=away + yaw0))
        yield from frames(.3)
        before = {k: prop(k) for k in ("Spots", "Skipped", "Misses", "Sprays", "Hisses", "Payments")}
        count0, points0 = graffiti.get_editor_property("Count"), total()
        ctrl.set_editor_property("HoldOverride", True)
        yield from click()
        if not prop("Firing"):
            raise RuntimeError(f"A click with can {i} must start spraying: asks {prop('Asks')}, held {held()}, HeldCan {prop('HeldCan')}")
        sizes, t0 = [], elapsed()
        while elapsed() - t0 < seconds:
            k = (elapsed() - t0) / seconds
            player.set_control_rotation(u.Rotator(roll=0, pitch=pitch, yaw=away + yaw0 + (yaw1 - yaw0) * k))
            spot = prop("LastSize")
            if not sizes or sizes[-1] != round(spot, 2):
                sizes.append(round(spot, 2))
            yield from wait("spraying")
        ctrl.set_editor_property("HoldOverride", False)
        yield from frames(.2)
        done = {k: prop(k) - before[k] for k in before}
        done.update({"step": name, "can": i, "firingAfter": prop("Firing"), "count": graffiti.get_editor_property("Count") - count0,
                     "lastCan": prop("LastCan"), "lastSent": prop("LastSent"), "lastSpot": xyz(prop("LastSpot")),
                     "lastNormal": xyz(prop("LastNormal")), "sizes": sizes[1:8], "seconds": round(elapsed() - t0, 2),
                     "pointsPaid": points0 - total()})
        eye = player.player_camera_manager.get_camera_location()
        dist = (prop("LastSpot") - eye).length() / 100
        lo, hi = (S["size"] + S["grow"] * dist) * 0.85, (S["size"] + S["grow"] * dist) * 1.15
        done["sizeBand"] = [round(lo, 1), round(hi, 1)]
        result["play"].append(done)
        expected = seconds / S["every"]
        if done["firingAfter"] or done["Spots"] < 5 or done["count"] != done["Spots"] or done["lastCan"] != i \
                or done["Sprays"] < expected * 0.6 or done["Sprays"] > expected * 1.4 + 2 or not lo - 1 <= prop("LastSize") <= hi + 1 \
                or (bridge and not done["lastSent"]) or done["Payments"] not in (math.ceil(done["seconds"]), math.ceil(done["seconds"] + 0.3)) \
                or done["pointsPaid"] != done["Payments"] * C["spray"]["cost"]:
            raise RuntimeError(f"Holding the button must spray a line of can {i} and letting go stop it: {done}")

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = u.GameplayStatics.get_all_actors_with_tag(game, "spray:controller") if game else []
            paints = u.GameplayStatics.get_all_actors_with_tag(game, "graffiti") if game else []
            if pawn and ctrls and paints:
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        graffiti, = paints
        player = pawn.get_controller()
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "Rain": 0.0, "Snow": 0.0})
        sky.call_method("UpdateSky")
        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", player)
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        stats = player.get_component_by_class(u.load_class(None, STATS))
        while not hand.get_editor_property("HomeReady"):
            yield from wait("the hand's homes")
        cans, door = list(prop("Cans")), prop("Door")
        homes = [c.get_actor_location() for c in cans]
        tags = list(hand.get_editor_property("ItemTags"))
        index = [tags.index(c["carry"]["id"]) for c in C["cans"]]

        # 1. stand in front of the cabinet's door (the web's ELCABINET.yaw: the front faces +x here) and look at it
        cab = C["cabinet"]
        a = math.radians(cab["yaw"])
        front = u.Vector(math.sin(a), math.cos(a), 0)  # (the web's local +z turned by yaw, in Unreal's (x, z) = (X, Y))
        bottom = cab["bottom"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        stand = u.Vector(cab["x"] * 100, cab["z"] * 100, 0) + front * 95
        stand_front()
        yield from frames(1.0)
        middle = u.Vector(cab["x"] * 100, cab["z"] * 100, bottom + 65)
        look_at(middle)
        yield from frames(.5)
        shut = {"step": "shut", "hidden": [c.get_editor_property("hidden") for c in cans],
                "picks": [p.get_actor_enable_collision() for p in prop("Picks")], "open": door.get_editor_property("TargetOpen"),
                "pawn": xyz(pawn.get_actor_location()), "door": xyz(door.get_actor_location())}
        result["play"].append(shut)
        if not all(shut["hidden"]) or any(shut["picks"]) or shut["open"]:
            raise RuntimeError(f"With the door shut the cans must be hidden and out of reach: {shut}")
        yield from photo("01-cabinet-shut")

        # 2. E on the door opens it; E on the red can takes it
        yield from key("E", 1.0)
        opened = {"step": "open", "open": door.get_editor_property("TargetOpen"), "hidden": [c.get_editor_property("hidden") for c in cans],
                  "picks": [p.get_actor_enable_collision() for p in prop("Picks")]}
        result["play"].append(opened)
        if not opened["open"] or any(opened["hidden"]) or not all(opened["picks"]):
            raise RuntimeError(f"E on the door must open it and show the cans: {opened}")
        look_at(homes[2])
        yield from frames(.3)
        yield from photo("02-cabinet-open")
        yield from take(0)
        if prop("Takes") != 1:
            raise RuntimeError(f"The take must be counted once: {prop('Takes')}")
        # no points: a click does not spray; then 100 points (the web's love counter, SCORE.each.love)
        broke = {"step": "no points", "total": total()}
        if broke["total"] == 0:
            refusals = prop("Refusals")
            yield from click()
            yield from frames(.3)
            broke.update({"firing": prop("Firing"), "sprays": prop("Sprays"), "refusals": prop("Refusals") - refusals})
            if broke["firing"] or broke["sprays"] or broke["refusals"] != 1:
                raise RuntimeError(f"With no points the click must not spray: {broke}")
        stats.call_method("Bump", ("love", 1))
        yield from frames(.2)
        broke["after"] = total()
        result["play"].append(broke)
        if broke["after"] < 50:
            raise RuntimeError(f"The player must have points to spray: {broke}")

        # 3. a red stroke on the pavement, the view sweeping
        stand_front(160)
        yield from frames(.5)
        yield from stroke(0, -35, 35, -58, 1.6, "red stroke")
        yield from photo("03-red-held")

        # 4. back on the shelf; the blue can sprays a second stroke
        stand_front()
        yield from frames(.5)
        yield from put_back(0)
        yield from take(1)
        stand_front(160)
        yield from frames(.5)
        yield from stroke(1, 30, -30, -63, 1.2, "blue stroke")
        player.set_control_rotation(u.Rotator(roll=0, pitch=-50, yaw=u.MathLibrary.make_rot_from_x(front).yaw))
        yield from frames(.4)
        yield from photo("04-two-strokes")

        # 5. back on the shelf, the door shut
        stand_front()
        yield from frames(.5)
        yield from put_back(1)
        pick = [a for a in door.get_attached_actors() if any(str(t).startswith("storage-use:") for t in a.tags)]
        look_at(pick[0].get_actor_location() if pick else middle + front * 30)
        yield from frames(.3)
        yield from key("E", 1.0)
        closed = {"step": "shut again", "open": door.get_editor_property("TargetOpen"), "hidden": [c.get_editor_property("hidden") for c in cans],
                  "picks": [p.get_actor_enable_collision() for p in prop("Picks")], "takes": prop("Takes"), "puts": prop("Puts")}
        result["play"].append(closed)
        if closed["open"] or not all(closed["hidden"]) or any(closed["picks"]) or closed["takes"] != 2 or closed["puts"] != 2:
            raise RuntimeError(f"E on the open door must shut it over the cans: {closed}")
        if bridge:
            for _ in range(10):
                yield from wait("the last packets")
            result["packets"] = len(packets)
            rows = [p.split("\t") for p in packets]
            if not rows or any(r[:2] != ["shared", "gf"] or (len(r) - 2) % 8 for r in rows):
                raise RuntimeError(f"The game must offer its spots to the launcher as shared gf packets: {list(packets)[:3]}")
            (RESULTS / "packets.json").write_text(json.dumps(list(packets), indent=1) + "\n", encoding="utf-8")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_SPRAY_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
