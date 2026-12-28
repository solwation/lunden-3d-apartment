"""#2623: put the TV remote down outdoors in Play In Editor on L_Lunden, turned with R and the pad's RB, with its ghost.

Takes the remote off the coffee table with E and carries it to four outdoor places of the export's surface controls: the
patio slabs (terrace), the grass south of the patio, the courtyard gravel and the road at START. At each it looks down
ahead and checks that the hand has a place (PlaceValid) on the 10 cm grid, that the ghost (PoseGhost) shows the remote's
mesh at that pose, presses R (or the pad's RB) and checks the turn (one 45° step the other way round from the web's +y,
src/main.js placeYaw), then presses E and checks that the remote lies exactly where the ghost was, turned as shown, and
takes it again (the turn starts at 0 for the next thing). At the river (site.riverSwim) it looks towards the water from the
nearest dry bank point (out of reach there, as on the web) and checks that no place is offered and that E keeps the remote,
and calls IsWet (main.js `dry`) in the channel, under and just above the water and beside the channel. Run: copy this file to
unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 [-WithRhi] -Filter Editor.Python.Lunden.test_place
#2865: OnRoof gives any upward face on a walkable roof's box and MinUp elsewhere, and the remote goes down on a roof; looking at the remote's home on the coffee table shows the ghost there; E puts it back exactly there.
Writes Saved/Place2623/result.json (and the pictures with -WithRhi); logs LUNDEN_PLACE_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import player_view  # noqa: E402
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Place2623"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
    sky.set_editor_property(name, value)
eye = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
eye.tags = [u.Name("test:place-capture")]
eye.capture_component2d.set_editor_property("capture_every_frame", False)
eye.capture_component2d.set_editor_property("capture_on_movement", False)
CONTROLS = {c["name"]: c["unreal"] for c in M["spawn"]["surface"]["control"]}
PLACES = [("patio", CONTROLS["patio slabs (L1007)"], 70.0, "R", 1), ("grass", CONTROLS["grass (south of the patio)"], 190.0, "R", 3),
          ("gravel", CONTROLS["gravel (courtyard)"], 10.0, "Gamepad_RightShoulder", 2), ("road", CONTROLS["road (START)"], 70.0, "Gamepad_RightShoulder", 1)]
TAKE = (398, 985, 1.4)
OFFSETS = (0, 15, -15, 30, -30, 45, -45, 60, -60, 90, -90, 120, -120, 150, -150, 180)
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()



def comp_of(pawn, name):
    return next(x for x in pawn.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == name)


def picture(game, name):
    """The player's own view to Saved/Place2623/<name>.png (1280x720): the hand, the held thing and the ghost in."""
    camera = u.GameplayStatics.get_player_camera_manager(game, 0)
    actor = u.GameplayStatics.get_all_actors_with_tag(game, "test:place-capture")[0]
    actor.set_actor_location_and_rotation(camera.get_camera_location(), camera.get_camera_rotation(), False, True)
    comp = actor.capture_component2d
    pawn = u.GameplayStatics.get_player_character(game, 0)
    hand = comp_of(pawn, "BPC_LundenHand_C")
    keep = list(hand.get_editor_property("HandParts")) + list(hand.get_editor_property("GhostParts"))
    for c in pawn.get_components_by_class(u.PrimitiveComponent):
        if c not in keep:
            comp.hide_component(c)
    avatars = list(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C")))
    target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    for field, value in {"hidden_actors": [*pawn.get_attached_actors(True, True), *avatars], "texture_target": target,
                         "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": player_view.capture_fov(camera, target),
                         "always_persist_rendering_state": True, "override_custom_near_clipping_plane": True,
                         "custom_near_clipping_plane": 10.0}.items():
        comp.set_editor_property(field, value)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        comp.capture_scene()
    u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")
    at, rot = camera.get_camera_location(), camera.get_camera_rotation()
    return {"unreal": [round(v, 1) for v in (at.x, at.y, at.z)], "yaw": round(rot.yaw, 2), "pitch": round(rot.pitch, 2),
            "fov": round(camera.get_fov_angle(), 2)}


def traced(hit):
    """line_trace_single's hit as a tuple (blocking, ..., impact point [5], impact normal [7], actor [9]) or None."""
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    t = hit.to_tuple() if hit else None
    return t if t and t[0] else None


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def angle(a, b):
    """Degrees between two rotations."""
    qa, qb = a.quaternion(), b.quaternion()
    d = abs(qa.x * qb.x + qa.y * qb.y + qa.z * qb.z + qa.w * qb.w)
    return math.degrees(2 * math.acos(min(1.0, d)))


def viewport_shot(game, pc, name):
    """The game viewport itself (Shot showui) to Saved/Place2623/<name>.png: what the player sees, unlike the capture."""
    shots = PROJECT / "Saved/Screenshots"
    before = set(shots.rglob("*.png")) if shots.exists() else set()
    u.SystemLibrary.execute_console_command(game, "Shot showui", pc)
    for _ in range(60):
        yield
        new = (set(shots.rglob("*.png")) if shots.exists() else set()) - before
        if new:
            for _ in range(5):
                yield
            target = OUT / (name + ".png")
            target.unlink(missing_ok=True)
            max(new, key=lambda f: f.stat().st_mtime).replace(target)
            return


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "steps": []}, []
    try:
        deadline = time.monotonic() + 420
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc, movement = pawn.get_controller(), pawn.character_movement
        now = lambda: u.GameplayStatics.get_time_seconds(game)

        def seconds(t):
            end = now() + t
            while now() < end:
                if time.monotonic() > deadline:
                    raise RuntimeError("Place test timed out")
                yield

        def key(name, value):
            command = f"Input.+key {name} {value}" if value else f"Input.-key {name}"
            u.SystemLibrary.execute_console_command(game, command, pc)

        def press(name="E"):
            key(name, 1)
            yield
            key(name, 0)
            yield from seconds(0.4)

        yield from seconds(1.5)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        hand = comp_of(pawn, "BPC_LundenHand_C")
        C = M["interaction"]["carry"]
        n, item = next((k, i) for k, i in enumerate(C["items"]) if i["id"].startswith("furn_remote_"))
        thing = u.GameplayStatics.get_all_actors_with_tag(game, item["id"])[0]
        rest = rotator(item["rest"]["axes"])
        turn = float(C["turn"])

        def stand(x, y, z, target=None, yaw=None, ahead=120.0):
            pawn.set_actor_location(u.Vector(x, y, z + half + 4), False, True)
            movement.stop_movement_immediately()
            yield from seconds(0.8)
            e = pc.player_camera_manager.get_camera_location()
            if target is None:
                feet = pawn.get_actor_location().z - half
                target = u.Vector(e.x + ahead * math.cos(math.radians(yaw)), e.y + ahead * math.sin(math.radians(yaw)), feet)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(e, target))
            yield from seconds(0.4)

        def say(label, ok, **more):
            row = {"step": label, "ok": bool(ok), "held": hand.get_editor_property("Held"), **more}
            result["steps"].append(row)
            if not ok:
                problems.append(f"{label}: {row}")

        def vec(v):
            return [round(v.x, 2), round(v.y, 2), round(v.z, 2)]

        def rot(r):
            return [round(r.roll, 2), round(r.pitch, 2), round(r.yaw, 2)]

        def state():
            parts = list(hand.get_editor_property("GhostParts"))
            root = hand.get_editor_property("GhostRoot")
            return {"valid": hand.get_editor_property("PlaceValid"), "outdoors": hand.get_editor_property("Outdoors"),
                    "location": vec(hand.get_editor_property("PlaceLocation")), "rotation": rot(hand.get_editor_property("PlaceRotation")),
                    "turn": hand.get_editor_property("PlaceTurn"), "ghostShown": sum(1 for p in parts if p.is_visible()),
                    "ghostMeshes": [p.static_mesh.get_name() for p in parts if p.is_visible() and p.static_mesh],
                    "ghostAt": vec(root.get_world_location()) if root else None, "ghostRotation": rot(root.get_world_rotation()) if root else None,
                    "hit": vec(hand.get_editor_property("HitPoint")), "hitDistance": round(hand.get_editor_property("HitDistance"), 1),
                    "spot": vec(hand.get_editor_property("Spot")), "top": hand.get_editor_property("SpotTop")}

        def expected(turns):
            cam = pc.player_camera_manager.get_camera_rotation()
            steps = round((cam.yaw + 90) / turn) - turns
            return u.MathLibrary.compose_rotators(rest, u.Rotator(roll=0, pitch=0, yaw=steps * turn))

        def grid(v, top=-1):
            g = float(C["grid"] if top >= 0 else C["floorGrid"])  # a top (the patio table) snaps to 5 cm, the ground to 10
            return all(abs(c / g - round(c / g)) < 0.02 for c in v[:2])

        # (Interchange imports the remote as a root actor with its mesh actors attached, as the ghost collects them)
        parts = [thing] + list(thing.get_attached_actors(True, True))
        meshes = {c.static_mesh.get_name() for a in parts for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh}
        mesh_count = sum(1 for a in parts for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh and c.is_visible())
        result["remoteMeshes"] = sorted(meshes)
        result["remoteMeshComponents"] = mesh_count
        yield from stand(*TAKE, target=thing.get_actor_location())
        yield from press()
        say("remote taken", hand.get_editor_property("Held") == n)
        for name, at, planned, turn_key, turns in PLACES:
            # the look's yaw nearest the planned one (15 degree steps) that offers a place (the web reference does the same)
            for d in OFFSETS:
                yaw = planned + d
                yield from stand(*at, yaw=yaw)
                s = state()
                if s["valid"]:
                    break
            s["yaw"] = yaw
            ghost = s["ghostShown"] == mesh_count and set(s["ghostMeshes"]) <= meshes and s["ghostAt"] \
                and math.dist(s["ghostAt"], s["location"]) < 0.5
            say(name + ": a place outdoors with the ghost", s["valid"] and s["outdoors"] and grid(s["location"], s["top"]) and ghost, **s)
            r0 = hand.get_editor_property("PlaceRotation")
            before = u.Rotator(roll=r0.roll, pitch=r0.pitch, yaw=r0.yaw)  # (a copy: the property struct may follow the variable)
            for _ in range(turns):
                yield from press(turn_key)
            s = state()
            placed = hand.get_editor_property("PlaceRotation")
            want = expected(turns)
            say(f"{name}: {turns} x {turn_key} turns it", s["turn"] == turns and angle(placed, want) < 0.5
                and abs(angle(before, placed) - min(turns * turn % 360, 360 - turns * turn % 360)) < 0.5
                and angle(hand.get_editor_property("GhostRoot").get_world_rotation(), placed) < 0.5, want=rot(want), **s)
            if RHI:
                result["view-" + name + "-ghost"] = picture(game, name + "-ghost")
            spot, pose = hand.get_editor_property("PlaceLocation"), hand.get_editor_property("PlaceRotation")
            yield from press()
            say(name + ": E puts it where the ghost was", hand.get_editor_property("Held") == -1
                and math.dist(vec(thing.get_actor_location()), vec(spot)) < 0.3 and angle(thing.get_actor_rotation(), pose) < 0.5,
                at=vec(thing.get_actor_location()), rotation=rot(thing.get_actor_rotation()), ghostHidden=state()["ghostShown"] == 0)
            if RHI:
                result["view-" + name + "-placed"] = picture(game, name + "-placed")
            e = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(e, thing.get_actor_location()))
            yield from seconds(0.3)
            yield from press()
            say(name + ": taken again, the turn back at 0", hand.get_editor_property("Held") == n and hand.get_editor_property("PlaceTurn") == 0)
        # the river: from the nearest dry bank point, the water offers no place
        r = M["site"]["riverSwim"]
        water, cross = r["startCm"], r["crossStream"]
        found = None
        for side in (1, -1):
            for k in range(0, 40):
                d = 240 + 10 * k
                x, y = water[0] + side * cross[0] * d, water[1] + side * cross[1] * d
                hit = u.SystemLibrary.line_trace_single(game, u.Vector(x, y, water[2] + 600), u.Vector(x, y, water[2] - 300),
                                                        u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
                t = traced(hit)
                if t:
                    p, normal = t[5], t[7]
                    if p.z > water[2] + 15 and normal.z > 0.82:
                        found = (x, y, p.z, side, d)
                        break
            if found:
                break
        if not found:
            say("river: a dry bank point near the water", False)
        else:
            x, y, z, side, d = found
            ahead = u.Vector(water[0] + side * cross[0] * (d - 140), water[1] + side * cross[1] * (d - 140), water[2])
            yield from stand(x, y, z, target=ahead)
            s = state()
            # the dry rule itself (IsWet, main.js `dry`): a river sample at its water, just above it, beside the channel
            o = C["outdoor"]
            mid = o["river"][len(o["river"]) // 2]
            cross_ = (-(o["river"][len(o["river"]) // 2 + 1][1] - mid[1]), o["river"][len(o["river"]) // 2 + 1][0] - mid[0])
            n_ = math.hypot(*cross_) or 1
            side_ = u.Vector(mid[0] + cross_[0] / n_ * (mid[3] + 100), mid[1] + cross_[1] / n_ * (mid[3] + 100), mid[2])
            def is_wet(point):
                answer = hand.call_method("IsWet", (point,))
                return bool(answer[0] if isinstance(answer, tuple) else answer)
            wet = {name: is_wet(point) for name, point in (
                ("at the water", u.Vector(mid[0], mid[1], mid[2])), ("under the water", u.Vector(mid[0], mid[1], mid[2] - 80)),
                ("above the clearance", u.Vector(mid[0], mid[1], mid[2] + o["waterClearance"] + 5)), ("beside the channel", side_))}
            say("river: IsWet in the channel only, up to the water clearance", wet == {"at the water": True, "under the water": True,
                "above the clearance": False, "beside the channel": False}, wet=wet, sample=mid)
            say("river: no place on the water and no ghost", not s["valid"] and s["ghostShown"] == 0, **s)
            if RHI:
                result["view-river"] = picture(game, "river")
            yield from press()
            say("river: E keeps the remote", hand.get_editor_property("Held") == n)
        # #2865: a walkable roof takes a support steeper than MinUp (GroundPlacement's walkRoof): OnRoof gives the least
        # upward normal a support needs, any upward face on a roof box and MinUp elsewhere; the remote goes down on a roof.
        min_up = hand.get_editor_property("MinUp")

        def up_at(point):
            answer = hand.call_method("OnRoof", (point,))
            return float(answer[0] if isinstance(answer, tuple) else answer)
        row = next(r for r in M["spawn"]["roofs"]["rows"] if r["max"][0] - r["min"][0] > 400 and r["max"][1] - r["min"][1] > 150)
        lo, hi = row["min"], row["max"]
        roof_at = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)
        grass = CONTROLS["grass (south of the patio)"]
        roofs = {"row": row["id"], "minUp": min_up, "upOnRoof": up_at(u.Vector(*roof_at)),
                 "upOnGrass": up_at(u.Vector(grass[0], grass[1], grass[2])),
                 "upAboveRoof": up_at(u.Vector(roof_at[0], roof_at[1], hi[2] + float(C["outdoor"]["tolerance"]) + 20))}
        for d in OFFSETS:
            yield from stand(roof_at[0], roof_at[1], roof_at[2] - 5, yaw=d)
            s = state()
            if s["valid"]:
                break
        roofs.update(valid=s["valid"], outdoors=s["outdoors"], location=s["location"], ghostShown=s["ghostShown"])
        if RHI:
            result["view-roof"] = picture(game, "roof")
        say("roof: any upward face on a walkable roof, MinUp elsewhere, a place on the roof", roofs["upOnRoof"] < 0.001
            and abs(roofs["upOnGrass"] - min_up) < 1e-6 and abs(roofs["upAboveRoof"] - min_up) < 1e-6 and roofs["valid"]
            and roofs["outdoors"] and roofs["ghostShown"] > 0, **roofs)
        # #2865: looking at the remote's home (the coffee table) the ghost stands there, as E puts it back
        home_at = hand.get_editor_property("HomeLocation")[n]
        home_rot = hand.get_editor_property("HomeRotation")[n]
        home_at = u.Vector(home_at.x, home_at.y, home_at.z)
        home_rot = u.Rotator(roll=home_rot.roll, pitch=home_rot.pitch, yaw=home_rot.yaw)
        yield from stand(*TAKE, target=home_at)
        s = state()
        s["ghostHome"] = hand.get_editor_property("GhostHome")
        say("home: the ghost at the remote's home", s["ghostHome"] and s["ghostShown"] == mesh_count and s["ghostAt"]
            and math.dist(s["ghostAt"], vec(home_at)) < 0.5 and angle(hand.get_editor_property("GhostRoot").get_world_rotation(), home_rot) < 0.5,
            home=vec(home_at), **s)
        if RHI:
            result["view-home-ghost"] = picture(game, "home-ghost")
            yield from viewport_shot(game, pc, "home-ghost-viewport")  # (the player's own frame, HUD and all)
        yield from press()
        say("home: E puts it back where the ghost was", hand.get_editor_property("Held") == -1
            and math.dist(vec(thing.get_actor_location()), vec(home_at)) < 0.5, at=vec(thing.get_actor_location()))

        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_PLACE_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_PLACE_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_PLACE_TEST_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
