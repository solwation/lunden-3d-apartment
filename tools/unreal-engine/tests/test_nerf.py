"""Take a Nerf blaster off the pegboard in Sovrum 2, shoot the Nerf target and hang the blaster back (#2714).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_nerf.

PIE on L_Lunden:
1. The web fixtures of nerf-params.json (src/nerf.js stepNerf and src/target.js points themselves): three dart flights at
   20 ms steps from 1.5 m over the ground floor, and Target.points for seven hit spots at four distances.
2. Real input: E takes blaster 0 from the pegboard (the target rises while it is held); a left click 4 m in front of the
   target fires a dart that scores ("+N" on the badge, "Poäng" and "Bästa skott" on the board, the pling); a click at the
   score board splats; a second shot inside the cooldown (same frame) fires nothing; E on the target clears the score with the click; E
   on the pegboard spot hangs the blaster back (its home pose), and the target sinks out of sight.
3. #3061 paint (src/marks.js): a shot at Sovrum 2's wall leaves a splash decal in blaster 0's colour (TOYS.nerf.colors[0]) at
   MARKS.kinds.splash.size x 0.75-1.25, fading out over the last MARKS.fade s of its life; the hit on the face leaves the
   smaller target splash and the score board's splash rides with the target; both go when the target sinks.
4. #3062 (src/targetmove.js, src/targetscore.js): the web's answers for chooseTargetSpot (every pick among the web's
   choices, turned to the shooter), advanceTarget and creditTarget (a day's cap, the next day); localDay's format. Then real
   play one point short of TARGET.moveEvery: a hit sinks the target, its splashes go, it rises at a park spot TARGET.moveDist
   +- moveSlack m away facing the shooter, a real dart scores there (#3241: the floor under a park muzzle is the ground),
   and the statistics counter `target` counts the board points.
Pictures under Saved/Nerf2714 when rendering.
"""

import datetime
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
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
from plain_words import plain
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Nerf2714"
P = json.loads((REPO / "tools/unreal-engine/nerf-params.json").read_text(encoding="utf-8"))
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(480)


def xyz(v):
    return [round(v.x, 3), round(v.y, 3), round(v.z, 3)]


def cm(p):
    """web metres (x, y up, z) -> Unreal cm (x, z, y)"""
    return u.Vector(p[0] * 100, p[2] * 100, p[1] * 100)


@u.AutomationScheduler.add_latent_command
def nerf():
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed map is required")
    for sky in u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")):
        for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
            sky.set_editor_property(name, value)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 460
    result = {"engine": u.SystemLibrary.get_engine_version(), "fixtures": {}, "play": [], "shots": {}}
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

    def put(**values):
        for name, value in values.items():
            ctrl.set_editor_property(name, value)

    def photo(name):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        cam = player.player_camera_manager
        result["shots"][name] = {"size": list(viewport_capture.verify(target, requested))}
        result["shots"][name]["camera"] = {"location": xyz(cam.get_camera_location()), "rotation": [round(a, 3) for a in (
            cam.get_camera_rotation().pitch, cam.get_camera_rotation().yaw)], "fov": cam.get_fov_angle()}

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
        """A left click that reaches the hand. An injected console click is now and then not seen by the game (the
        controller's click event never runs, so the blaster is not asked: Asks stays); it is sent once more and noted."""
        asked = prop("Asks")
        yield from key("LeftMouseButton", settle)
        if prop("Asks") == asked:
            result["injectedClickRetries"] = result.get("injectedClickRetries", 0) + 1
            yield from key("LeftMouseButton", settle)

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller") if game else []
            if pawn and ctrls and len(ctrls[0].get_editor_property("Blasters")) == 3:
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        player = pawn.get_controller()
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        while not hand.get_editor_property("HomeReady"):
            yield from wait("the hand's homes")
        blaster = prop("Blasters")[0]
        index = list(hand.get_editor_property("ItemTags")).index("furn_nerf_blaster_0")
        home = blaster.get_actor_transform()

        # 1. the web fixtures, called directly
        rows = []
        centre, normal = prop("FaceCentre"), prop("FaceNormal")
        right = normal.cross(u.Vector(0, 0, 1)).normal()
        put(K=1.0)
        for case in P["hits"]:
            (x, y), d = case["at"], case["from"]
            at = centre + right * (x * 100) + u.Vector(0, 0, y * 100)
            got, _ = ctrl.call_method("Points", (at, at + normal * (d * 100)))
            rows.append([x, y, d, case["points"], got])
        wrong = [r for r in rows if r[3] != r[4]]
        if wrong:
            raise RuntimeError(f"Target.points differs from the web: {wrong}")
        result["fixtures"]["points"] = {"cases": len(rows)}
        flights = []
        for f in P["flights"]:
            start = cm(f["path"][0])
            put(DPos=[start] + list(prop("DPos"))[1:], DVel=[cm(f["dir"]) * P["nerf"]["dart"]["speed"]] + list(prop("DVel"))[1:],
                DFloor=[P["floors"][0] * 100] + list(prop("DFloor"))[1:], DTravel=[0.0] + list(prop("DTravel"))[1:],
                DFlying=[True] + list(prop("DFlying"))[1:], DSpent=[True] + list(prop("DSpent"))[1:])
            worst, steps = 0.0, 0
            for want in f["path"][1:]:
                ctrl.call_method("Step", (0, 0.02))
                worst = max(worst, (prop("DPos")[0] - cm(want)).length())
                steps += 1
            travelled = prop("DTravel")[0] / 100
            if worst > 0.5 or abs(travelled - f["travelled"]) > 0.005 or prop("DFlying")[0]:
                raise RuntimeError(f"Dart flight {f['dir']} differs: worst {worst:.3f} cm, travelled {travelled} vs {f['travelled']}, "
                                   f"flying {prop('DFlying')[0]}")
            flights.append({"dir": f["dir"], "steps": steps, "worstCm": round(worst, 4), "travelled": round(travelled, 4)})
        result["fixtures"]["flights"] = flights
        ctrl.call_method("Show", (0, False))
        put(DSpent=[False] * len(prop("DSpent")), Total=0, Best=0, Hits=0)
        ctrl.call_method("DrawBoard")
        yield from frames(.8)
        if prop("K") > 0.001:
            raise RuntimeError(f"The target must be down while no blaster is held: K {prop('K')}")

        # 2. ordinary play: E on the blaster on the pegboard
        at = blaster.get_actor_location()
        feet = u.Vector(at.x + 90, at.y, ground_under(at.x + 90, at.y, at.z + 50))
        yield from stand(feet, at)
        yield from photo("board")
        yield from key("E")
        if held() != index:
            raise RuntimeError(f"E must take blaster 0: held {held()}")
        yield from frames(.7)
        result["play"].append({"step": "take", "held": held(), "K": prop("K")})
        # #3061: a shot at a wall of the room: a paint splash (a static surface 1.5-4 m away, looked for round the room)
        eye = player.player_camera_manager.get_camera_location()
        wall = None
        for yaw in range(0, 360, 30):
            ahead = u.Rotator(yaw=yaw, pitch=0, roll=0).get_forward_vector()
            hit = u.SystemLibrary.line_trace_single(game, eye, eye + ahead * 400, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                   [pawn, blaster], u.DrawDebugTrace.NONE, True)
            hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
            t = hit.to_tuple() if hit else None
            if t and t[0] and t[9] and 150 < (t[4] - eye).length() < 400 and \
                    t[9].root_component.get_editor_property("mobility") != u.ComponentMobility.MOVABLE:
                wall = (yaw, t[4], t[9].get_actor_label())
                break
        if not wall:
            raise RuntimeError("No wall of the room in reach to paint")
        player.set_control_rotation(u.Rotator(yaw=wall[0], pitch=-12, roll=0))  # (below the poster: the web leaves no splash over its edge, Marks.fits)
        yield from frames(.5)
        stats_c = next((x for x in player.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C"), None)
        splashed = lambda: int(stats_c.call_method("LoadStats").get_editor_property("Counters").get("splashes", 0)) if stats_c else -1  # noqa: E731
        painted, splats, splashed0 = prop("Painted"), prop("Splats"), splashed()
        yield from click(.6)
        start = elapsed()
        while prop("Splats") == splats and elapsed() - start < 2:
            yield from wait("the dart at the wall")
        # #2876: the splash counts in the statistics (main.js toys.darts.onSplash = () => bump('splashes'))
        if splashed() != splashed0 + 1:
            raise RuntimeError(f"A dart's splash on the wall must count `splashes` once: {splashed0} -> {splashed()}")
        marks = list(prop("Marks"))
        mark = marks[-1] if marks else None
        want = P["nerf"]["colors"][0]
        tint = mark.get_decal_material().get_vector_parameter_value("Color") if mark else None
        lin = lambda c: (c / 255 / 12.92) if c / 255 <= .04045 else ((c / 255 + .055) / 1.055) ** 2.4  # noqa: E731
        size = mark.get_editor_property("decal_size") if mark else None
        side = P["marks"]["splash"]["size"] * 100
        result["play"].append({"step": "paint", "wall": [wall[0], xyz(wall[1]), wall[2]], "painted": prop("Painted") - painted,
                               "at": xyz(mark.get_world_location()) if mark else None, "size": xyz(size) if size else None,
                               "tint": [round(tint.r, 4), round(tint.g, 4), round(tint.b, 4)] if tint else None})
        if prop("Painted") != painted + 1 or not mark or mark.get_attach_parent() is not None and mark.get_attach_parent().get_owner() == prop("TargetRoot") \
                or abs(tint.r - lin(want >> 16 & 255)) > 1e-3 or abs(tint.b - lin(want & 255)) > 1e-3 \
                or not (0.75 * side / 2 - 0.01 <= size.y <= 1.25 * side / 2 + 0.01) or (mark.get_world_location() - wall[1]).length() > 120:
            raise RuntimeError(f"A dart at the wall must leave a splash in its colour: {result['play'][-1]}")
        yield from frames(.3)
        yield from photo("paint")
        if prop("K") < 0.999:
            raise RuntimeError(f"The target must rise while a blaster is held: K {prop('K')}")
        # a shot at the target from 4 m
        spot = centre + normal * 400
        yield from stand(u.Vector(spot.x, spot.y, ground_under(spot.x, spot.y, centre.z + 200)), centre)
        before = prop("Shots"), prop("TargetHits")
        yield from click(.05)
        # inside the 0.35 s cooldown (the same frame): the blaster takes the click but fires no second dart
        again = ctrl.call_method("FireHeld", (blaster, True))
        if prop("Shots") != before[0] + 1 or held() != index or not again:
            raise RuntimeError(f"A click must fire one dart and keep the blaster: shots {prop('Shots') - before[0]}, held {held()}")
        start = elapsed()
        while prop("TargetHits") == before[1]:
            if elapsed() - start > 2:
                raise RuntimeError(f"The dart never reached the target: {xyz(prop('DPos')[(prop('Next') - 1) % 8])}")
            yield from wait("the dart's flight")
        pts = prop("LastPoints")
        dart = prop("DPos")[(prop("Next") - 1) % len(prop("DPos"))]
        board = [str(line.text_render.get_editor_property("text")) for line in prop("BoardLines")]
        result["play"].append({"step": "hit", "points": pts, "total": prop("Total"), "best": prop("Best"), "badge": prop("BadgeText"),
                               "board": board, "bullseyes": prop("Bullseyes"),
                               "dartAfter": xyz(dart), "shotFrom": xyz(spot)})
        if pts <= 0 or prop("Total") != pts or prop("BadgeText") != plain(P["target"]["badge"]) + str(pts) or \
                board != [P["target"]["board"][0] + str(pts), P["target"]["board"][1] + str(pts)]:
            raise RuntimeError(f"A hit must score: {result['play'][-1]}")
        if len(prop("TargetMarks")) != 1:
            raise RuntimeError(f"A hit on the face must leave the target's splash: {len(prop('TargetMarks'))}")
        tsize = prop("TargetMarks")[0].get_editor_property("decal_size").y * 2
        if not (0.75 * P["marks"]["targetSize"] * 100 - 0.02 <= tsize <= 1.25 * P["marks"]["targetSize"] * 100 + 0.02):
            raise RuntimeError(f"The target's splash must be TARGET splash size: {tsize}")
        yield from frames(.2)
        yield from photo("hit")
        # a shot at the score board beside the target splats (any surface but the ring face; the web's ground at the
        # floor height takes no splash either, so the board is the clear case)
        yield from frames(.4)
        splats, shots, asks = prop("Splats"), prop("Shots"), prop("Asks")
        board_at = prop("BoardLines")[1].get_actor_location() - u.Vector(0, 0, 8)
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), board_at))
        yield from frames(.3)
        yield from click(.6)
        if prop("Splats") != splats + 1 or prop("TargetHits") != before[1] + 1:
            raise RuntimeError(f"A shot at the score board must splat: splats {prop('Splats') - splats}, shots {prop('Shots') - shots}, "
                               f"held {held()}, asks {prop('Asks') - asks}, badge {badge_t}, last fire {prop('LastFire')}, now {elapsed()}, "
                               f"dart {xyz(prop('DPos')[(prop('Next') - 1) % len(prop('DPos'))])}, board {xyz(board_at)}")
        on_board = prop("Surface") in list(prop("TargetParts"))  # (the dart can pass the board's edge: then it paints what it meets)
        result["play"].append({"step": "board paint", "surface": prop("Surface").get_actor_label() if prop("Surface") else None,
                               "onTarget": on_board, "targetMarks": len(prop("TargetMarks")), "painted": prop("Painted")})
        if len(prop("TargetMarks")) != (2 if on_board else 1):
            raise RuntimeError(f"The score board's splash must ride with the target: {len(prop('TargetMarks'))}, surface "
                               f"{prop('Surface').get_actor_label() if prop('Surface') else None}, painted {prop('Painted')}, "
                               f"parts {[a.get_actor_label() for a in prop('TargetParts')]}")
        yield from photo("splat")
        result["play"].append({"step": "splat", "splats": prop("Splats")})
        # E on the target clears the score
        near = centre + normal * 120
        yield from stand(u.Vector(near.x, near.y, ground_under(near.x, near.y, centre.z + 200)), centre)
        yield from key("E")
        if prop("Total") != 0 or prop("Best") != 0 or prop("Resets") != 1 or held() != index:
            raise RuntimeError(f"E on the target must clear it: total {prop('Total')}, resets {prop('Resets')}, held {held()}")
        result["play"].append({"step": "reset", "board": [str(line.text_render.get_editor_property("text")) for line in prop("BoardLines")]})
        yield from photo("reset")
        # 4. #3062: the move and the day score
        moved = result["move"] = {}
        today = ctrl.call_method("LocalDay")
        if today != datetime.date.today().isoformat():
            raise RuntimeError(f"LocalDay must be the local calendar day: {today}")
        put(TargetScore=0.0, TargetDay="", TargetDayPts=0.0)
        first = P["targetMove"]["credits"][0]["day"]
        for c in P["targetMove"]["credits"]:
            if c["day"] != first:
                put(TargetDay="2000-01-01")  # (the day before: the next calendar day starts a new cap)
            gain = ctrl.call_method("CreditTarget", (c["pts"],))
            got = [round(gain, 6), round(prop("TargetScore"), 6), round(prop("TargetDayPts"), 6)]
            if got != [c["gain"], c["targetScore"], c["dayPts"]] or prop("TargetDay") != today:
                raise RuntimeError(f"creditTarget differs from the web: {c} vs {got}, day {prop('TargetDay')}")
        moved["credits"] = len(P["targetMove"]["credits"])
        was = (prop("StateX"), prop("StateZ"), prop("StateRot"))
        picks = 0
        for c in P["targetMove"]["cases"]:
            put(StateX=float(c["old"][0]), StateZ=float(c["old"][1]))
            seen = set()
            for _ in range(6 * len(c["choices"])):
                ctrl.call_method("ChooseSpot", (float(c["from"][0]), float(c["from"][2])))
                pick = (prop("PendX"), prop("PendZ"), prop("PendRot"))
                match = [i for i, w in enumerate(c["choices"]) if abs(w[0] - pick[0]) < 1e-6 and abs(w[1] - pick[1]) < 1e-6 and abs(w[2] - pick[2]) < 1e-4]
                if not match:
                    raise RuntimeError(f"chooseTargetSpot from {c['old']} picked {pick}, not one of the web's {c['choices']}")
                seen.add(match[0])
                picks += 1
            if len(c["choices"]) > 1 and len(seen) < 2:
                raise RuntimeError(f"chooseTargetSpot from {c['old']} must pick among its choices, always got {seen}")
        moved["picks"] = picks
        put(StateX=was[0], StateZ=was[1])
        shooter = cm(P["targetMove"]["cases"][0]["from"])
        for c in P["targetMove"]["advance"]:
            put(TPoints=c["had"], Pending=False, TVersion=0)
            ctrl.call_method("AdvanceTarget", (c["pts"], shooter))
            if [prop("TPoints"), prop("TVersion"), prop("Pending")] != [c["points"], c["v"], c["moved"]]:
                raise RuntimeError(f"advanceTarget differs from the web: {c} vs {prop('TPoints')}, {prop('TVersion')}, {prop('Pending')}")
        put(Pending=False, TPoints=0, TVersion=0, Moves=0)
        moved["advance"] = len(P["targetMove"]["advance"])
        # real play: a hit one point short of the move
        pc = player
        stats = next((x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C"), None)
        counted = lambda: int(stats.call_method("LoadStats").get_editor_property("Counters").get("target", 0)) if stats else -1  # noqa: E731
        before_target = counted()
        yield from stand(u.Vector(spot.x, spot.y, ground_under(spot.x, spot.y, centre.z + 200)), centre)
        yield from frames(.4)  # (past the cooldown)
        put(TPoints=P["target"]["moveEvery"] - 1)
        hits, score0 = prop("TargetHits"), prop("TargetScore")
        yield from click(.05)
        start = elapsed()
        while prop("TargetHits") == hits:
            if elapsed() - start > 2:
                raise RuntimeError("The dart never reached the target before its move")
            yield from wait("the dart before the move")
        pts = prop("LastPoints")
        if not prop("Pending") or prop("Moves") != 1 or prop("TPoints") != 0:
            raise RuntimeError(f"Reaching moveEvery must start the move: pending {prop('Pending')}, moves {prop('Moves')}, points {prop('TPoints')}")
        if abs(prop("TargetScore") - score0 - pts * P["targetScore"]["perPoint"]) > 1e-6 or counted() != before_target + pts:
            raise RuntimeError(f"A hit must credit the day score and the statistics: score {prop('TargetScore') - score0}, "
                               f"target counter {counted() - before_target}, points {pts}")
        new = (prop("PendX"), prop("PendZ"), prop("PendGround"))
        far = math.hypot(new[0] - was[0], new[1] - was[1])
        if abs(far - P["target"]["moveDist"]) > P["target"]["moveSlack"]:
            raise RuntimeError(f"The new spot must be moveDist +- moveSlack away: {far:.2f} m to {new}")
        start = elapsed()
        while prop("Pending") or prop("K") < 0.999:
            if elapsed() - start > 4:
                raise RuntimeError(f"The target must sink and rise at the new spot: pending {prop('Pending')}, K {prop('K')}")
            yield from wait("the target's move")
        root = prop("TargetRoot").get_actor_location()
        ncentre, nnormal = prop("FaceCentre"), prop("FaceNormal")
        face = [a for a in prop("TargetParts") if a.get_actor_label() == "Nerf target face"][0]
        to_shooter = u.Vector(spot.x - ncentre.x, spot.y - ncentre.y, 0).normal()
        facing = math.degrees(math.acos(max(-1, min(1, nnormal.x * to_shooter.x + nnormal.y * to_shooter.y))))
        moved.update({"points": pts, "to": [new[0], new[1]], "distance": round(far, 3), "root": xyz(root), "faceCentre": xyz(ncentre),
                      "faceActor": xyz(face.get_actor_location()), "facingDeg": round(facing, 3), "targetMarks": len(prop("TargetMarks")),
                      "ground": ground_under(root.x, root.y, new[2] + 300), "dayScore": round(prop("TargetScore"), 3)})
        if abs(root.x - new[0] * 100) > 0.5 or abs(root.y - new[1] * 100) > 0.5 or abs(root.z - new[2]) > 0.5 \
                or (face.get_actor_location() - ncentre).length() > 1 or facing > 1 or prop("TargetMarks"):
            raise RuntimeError(f"The target must stand at its new spot, facing the shooter, its splashes gone: {moved}")
        # a real dart at it there, from 4 m in front: the park lies ~3 m under the courtyard, and the dart's floor is the
        # ground under the muzzle (#3241, nerfFloor), so it flies and scores
        there = ncentre + nnormal * 400
        moved["thereBullseye"] = ctrl.call_method("Points", (ncentre, ncentre + nnormal * 300))[0]  # (3 m: bonus 2, clear of the 4 m edge)
        yield from stand(u.Vector(there.x, there.y, ground_under(there.x, there.y, ncentre.z + 200)), ncentre)
        yield from frames(.4)
        hits, shots = prop("TargetHits"), prop("Shots")
        yield from click(.05)
        start = elapsed()
        while prop("TargetHits") == hits:
            if elapsed() - start > 2:
                raise RuntimeError(f"A dart must score at the new spot (#3241): shots {prop('Shots') - shots}, "
                                   f"dart {xyz(prop('DPos')[(prop('Next') - 1) % 8])}, floor {prop('DFloor')[(prop('Next') - 1) % 8]}")
            yield from wait("the dart at the new spot")
        slot = (prop("Next") - 1) % len(prop("DFloor"))
        moved.update({"thereHit": prop("LastPoints"), "thereFloor": round(prop("DFloor")[slot], 2),
                      "landingFloor": round(ctrl.call_method("NerfFloor", (cm([P["target"]["x"] - 1, 1.5, P["target"]["z"]]),)), 2)})  # (the landing, 1 m in front of home)
        if moved["thereBullseye"] != P["target"]["rings"][0] * 2 or moved["thereHit"] <= 0 or not (-320 < moved["thereFloor"] < -280) \
                or abs(moved["landingFloor"] - P["floors"][0] * 100) > 3:  # (the landing's paving lies ~1 cm under the web's groundY 0)
            raise RuntimeError(f"The face must score at its new spot, the dart's floor the park's ground: {moved}")
        yield from frames(.3)
        yield from photo("moved")
        result["play"].append({"step": "moved", **moved})
        centre, normal = ncentre, nnormal
        # back to the pegboard: E on its spot hangs it back
        yield from stand(feet, home.translation)
        yield from key("E")
        if held() != -1 or (blaster.get_actor_location() - home.translation).length() > 0.5:
            raise RuntimeError(f"E must hang the blaster back: held {held()}, at {xyz(blaster.get_actor_location())} vs {xyz(home.translation)}")
        yield from frames(.8)
        if prop("K") > 0.001:
            raise RuntimeError(f"The target must sink when the blaster is back: K {prop('K')}")
        if prop("TargetMarks"):
            raise RuntimeError(f"The target's splashes must go as it sinks: {len(prop('TargetMarks'))}")
        result["play"].append({"step": "put back", "K": prop("K"), "marks": len(prop("Marks"))})
        yield from photo("back")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_NERF_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
