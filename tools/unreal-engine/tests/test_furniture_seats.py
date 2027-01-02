"""#2845: a moved chair, sofa or bed takes its places to sit and lie along (furniture_seats.py), on the composed L_Lunden.

A shared layout from an isolated bridge moves every bound seat 40 cm and turns it a quarter. Each spot's eye, aim, yaw and
shared body root must stand as before in the piece's own frame, and so must the floor points to stand up on, the indoor cat's
places on the piece, the soft tops for a carried cat, the bed drawers and a rumpled duvet (its overlay). Then the player walks to the moved armchair, sits with E at its new
place (and not where it stood), gets up, lies down in the moved bed, and the layout's way back restores the authored spots.
Then the tables (#2845, FollowTops): the coffee table, the side table and the dining table are moved and turned; the hand's tops on
them and the things lying there (the remote, the book, the fruit) follow, a thing elsewhere stays, and the way back returns them.
Then the lamps (FollowLamps): moved, each light stands where the lamp put it, without its plan mask and with real shadows; back
home it has its mask again and no shadows. Then the chests of drawers, nightstands and their lamps: moved 12 cm each way, their
drawers, lights, tops, warm cat places, the things on them and the display cabinet's washes follow, and come back. Copy to Content/Python and run
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_furniture_seats. Writes Saved/Seats2845; logs LUNDEN_FURNITURE_SEATS_OK.
"""
import csv
import json
import math
from pathlib import Path
import sys
import tempfile
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/Seats2845"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
SPOTS = M["spawn"]["rest"]["spots"]
ARMCHAIR = "f-armchair-0-0.78-8.38-0-0"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
eye_actor = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
eye_actor.tags = [u.Name("test:seats-capture")]
eye_actor.capture_component2d.set_editor_property("capture_every_frame", False)
eye_actor.capture_component2d.set_editor_property("capture_on_movement", False)
saves = save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    deadline = time.monotonic() + 280
    result = {}

    def tick():
        if time.monotonic() > deadline:
            raise RuntimeError("The furniture seats test timed out")
        yield

    try:
        with tempfile.TemporaryDirectory(prefix="seats-", dir=PROJECT / "Saved") as directory:
            folder = Path(directory)
            levels.editor_request_begin_play()
            receivers = []
            while not receivers:
                yield from tick()
                game = editor.get_game_world()
                pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
                receivers = u.GameplayStatics.get_all_actors_of_class(
                    game, u.load_class(None, "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C")) if pawn else []
            pc, camera = pawn.get_controller(), u.GameplayStatics.get_player_camera_manager(game, 0)
            parts = {c.get_class().get_name(): c for c in pawn.get_components_by_class(u.ActorComponent)}
            rest, network = parts["BPC_LundenRest_C"], parts["BPC_LundenNetwork_C"]

            def seconds(t):
                end = u.GameplayStatics.get_time_seconds(game) + t
                while u.GameplayStatics.get_time_seconds(game) < end:
                    yield from tick()

            yield from seconds(1)
            path = folder.as_posix().replace("%", "%25").replace(" ", "%20").replace(",", "%2C").replace(")", "%29")
            network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + path,))
            seats = [r for r in receivers if len(r.get_editor_property("SeatIndex"))]
            assert len(seats) == 17, [r.get_editor_property("FurnitureId") for r in seats]

            def layout(revision, poses):
                rows = ["\\t".join([r.get_editor_property("FurnitureId"), str(revision), *map(str, (at.x, at.y, at.z, q.x, q.y, q.z, q.w))])
                        for r, (at, q) in poses.items()]
                with (folder / "furniture.tmp").open("w", encoding="utf-8-sig", newline="") as output:
                    csv.writer(output).writerows((("Key", "SourceString"), ("Packet", f"{revision}\\n" + "\\n".join(rows))))
                (folder / "furniture.tmp").replace(folder / "furniture.csv")
                while any(r.get_editor_property("PieceRevision") != revision for r in poses):
                    yield from tick()

            def spots(r):
                return [(i, rest.get_editor_property("SpotEye")[i], rest.get_editor_property("SpotAim")[i], rest.get_editor_property("SpotYaw")[i],
                         rest.get_editor_property("SpotStartYaw")[i], network.get_editor_property("RootBases")[i]) for i in r.get_editor_property("SeatIndex")]

            cat, = u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat")
            cats = M["interaction"]["indoorCats"]
            exits = [at for row in M["spawn"]["restExit"]["rows"] for at in row["candidates"]]
            bedcare = parts["BPC_LundenBedCare_C"]

            def others(r, turn, shift, home):
                """The same for what belongs to the piece: exits, the cat's places, soft tops, rumpled duvets."""
                c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))

                def at(p):
                    x, y, z = p[0] - home.x, p[1] - home.y, p[2] - home.z
                    return u.Vector(home.x + shift.x + c * x - n * y, home.y + shift.y + n * x + c * y, home.z + z)

                bad, count = [], {}

                def check(name, i, got, want, limit=.15):
                    count[name] = count.get(name, 0) + 1
                    if (got - want).length() > limit:
                        bad.append((name, i, str(got), str(want)))

                for j in r.get_editor_property("ExitIndex"):
                    check("exit", j, rest.get_editor_property("ExitCandidates")[j], at(exits[j]))
                for i in r.get_editor_property("CatIndex"):
                    check("cat", i, cat.get_editor_property("SpotCm")[i], at(cats["spots"]["cm"][i]))
                    assert abs((cat.get_editor_property("SpotYaw")[i] - cats["spots"]["yaw"][i] - turn + 180) % 360 - 180) < .01
                for i in r.get_editor_property("SoftIndex"):
                    box, a, b = cats["carry"]["soft"][i], cat.get_editor_property("SoftMin")[i], cat.get_editor_property("SoftMax")[i]
                    p, q = at(box["min"]), at(box["max"])
                    check("soft", i, a, u.Vector(min(p.x, q.x), min(p.y, q.y), p.z))
                    check("soft", i, b, u.Vector(max(p.x, q.x), max(p.y, q.y), q.z))
                mine = {str(a.get_path_name()) for a in r.get_editor_property("FurnitureParts")}
                for part in bedcare.get_editor_property("OverParts"):
                    if str(part.get_owner().get_path_name()) in mine:
                        check("duvet", part.get_name(), part.get_world_location(), at((0, 0, 0)), .5)
                for a in r.get_editor_property("FurnitureParts"):
                    for tag in a.tags:
                        row = next((x for x in M["interaction"]["storage"] if x["id"] == str(tag)), None)
                        if row:
                            check("drawer", row["id"], a.get_actor_location(), at(row["closed"]["unreal"]), .3)
                return bad, count

            def wrong(r, turn, shift, home):
                """Every spot against the exported one, turned `turn` degrees round the piece's home and shifted."""
                bad = []
                for i, eye, aim, yaw, start, base in spots(r):
                    s = SPOTS[i]
                    for name, got, was in (("eye", eye, s["eye"]), ("aim", aim, s["aim"]), ("root", base, {"unreal": s["networkRoot"]["baseCm"]})):
                        x, y, z = (a - b for a, b in zip(was["unreal"], (home.x, home.y, home.z)))
                        c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))
                        want = u.Vector(home.x + shift.x + c * x - n * y, home.y + shift.y + n * x + c * y, home.z + z)
                        if (got - want).length() > .1:
                            bad.append((name, i, str(got), str(want)))
                    for name, got, was in (("yaw", yaw, s["yaw"]), ("startYaw", start, s["startYaw"])):
                        if abs((got - was - turn + 180) % 360 - 180) > .01:
                            bad.append((name, i, got, was + turn))
                return bad

            models = {r: r.get_editor_property("FurnitureActor") for r in seats}
            homes = {r: (a.get_actor_location(), a.get_actor_rotation()) for r, a in models.items()}
            assert not any(wrong(r, 0, u.Vector(), homes[r][0]) for r in seats)
            for _ in range(600):
                if len(bedcare.get_editor_property("OverParts")):
                    break
                yield from tick()
            result["others"] = {}
            for r in seats:
                bad, count = others(r, 0, u.Vector(), homes[r][0])
                assert not bad, bad
                result["others"][r.get_editor_property("FurnitureId")] = count
            shift = u.Vector(40, 0, 0)
            turned = lambda rot, by: u.Rotator(pitch=rot.pitch, yaw=rot.yaw + by, roll=rot.roll).quaternion()  # noqa: E731

            chair, = [r for r in seats if r.get_editor_property("FurnitureId") == ARMCHAIR]
            spot = chair.get_editor_property("SeatIndex")[0]
            old_eye = rest.get_editor_property("SpotEye")[spot]
            half = pawn.capsule_component.get_scaled_capsule_half_height()

            def picture(name, at, look):
                if not RHI:
                    return
                shot, = u.GameplayStatics.get_all_actors_with_tag(game, "test:seats-capture")
                target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
                target.set_editor_property("target_gamma", 2.2)
                for field, v in {"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": 85.0,
                                 "always_persist_rendering_state": True}.items():
                    shot.capture_component2d.set_editor_property(field, v)
                shot.set_actor_location_and_rotation(at, u.MathLibrary.find_look_at_rotation(at, look), False, True)
                u.AutomationLibrary.finish_loading_before_screenshot()
                for _ in range(10):
                    shot.capture_component2d.capture_scene()
                u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")

            def press_e():
                u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
                yield from seconds(.15)
                u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
                yield from seconds(1.6)

            def use(point, where):
                pawn.set_actor_location(u.Vector(where.x, where.y, half + 3), False, True)
                pawn.character_movement.stop_movement_immediately()
                yield from seconds(.6)
                pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), point))
                yield from seconds(.3)
                yield from press_e()

            above = u.Vector(330, 900, 165)
            picture("before", above, old_eye + u.Vector(40, 0, -60))
            yield from layout(21, {r: (homes[r][0] + shift * (2 if r == chair else 1), turned(homes[r][1], 90)) for r in seats})
            bad = {r.get_editor_property("FurnitureId"): b for r in seats if (b := wrong(r, 90, shift * (2 if r == chair else 1), homes[r][0]))}
            assert not bad, bad
            for r in seats:
                bad, _ = others(r, 90, shift * (2 if r == chair else 1), homes[r][0])
                assert not bad, bad
            picture("moved", above, old_eye + u.Vector(40, 0, -60))
            new_eye, new_aim = rest.get_editor_property("SpotEye")[spot], rest.get_editor_property("SpotAim")[spot]
            facing = math.radians(rest.get_editor_property("SpotYaw")[spot])  # (from the front: the back and arms stop the view ray)
            result["tries"] = []
            for side in (0, 30, -30, 60):  # (the indoor cat may lie in the chair and take the view ray: another angle)
                turn = facing + math.radians(side)
                yield from use(new_aim, u.Vector(new_aim.x + 100 * math.cos(turn), new_aim.y + 100 * math.sin(turn), 0))
                result["tries"].append((side, rest.get_editor_property("Spot")))
                if rest.get_editor_property("Spot") >= 0:
                    break
            if rest.get_editor_property("Spot") < 0:
                # E goes to the controller's own trace first (a door, a thing, the indoor cat): ask the seat search itself
                cat_at = cat.get_actor_location() if cat else None
                result["E blocked"] = {"pick": rest.call_method("PickSpot"), "cat": str(cat_at),
                                       "held": parts["BPC_LundenHand_C"].get_editor_property("Held")}
                assert result["E blocked"]["pick"] == spot, result["E blocked"]
                rest.call_method("BeginRest", (spot,))
                yield from seconds(2.0)
            result["sat"] = {"spot": rest.get_editor_property("Spot"), "eye": str(camera.get_camera_location()), "want": str(new_eye)}
            assert rest.get_editor_property("Spot") == spot and (camera.get_camera_location() - new_eye).length() < 6, result["sat"]
            picture("seated", above, old_eye + u.Vector(40, 0, -60))
            yield from press_e()
            assert rest.get_editor_property("Spot") < 0
            # the sofa and the double bed as someone would move them: half a metre, and the duvet rumpled by lying down in it
            named = {r.get_editor_property("FurnitureId"): r for r in seats}
            sofa, bed = named["f-sofa-0-4.09-11.615-0-0"], named["f-bed-1-4.35-2.55-0-0"]
            away = {sofa: u.Vector(-20, -60, 0), bed: u.Vector(-50, 0, 0)}
            yield from layout(22, {r: (homes[r][0] + v, homes[r][1].quaternion()) for r, v in away.items()})
            for r, v in away.items():
                assert not wrong(r, 0, v, homes[r][0]) and not others(r, 0, v, homes[r][0])[0]
            picture("sofa", u.Vector(300, 830, 165), u.Vector(400, 1120, 40))
            bedside = u.Vector(445, 392, 490)  # (over the stand-up points south of the bed)
            picture("bed", bedside, homes[bed][0] + u.Vector(-20, 0, 60))
            lie = next(i for i in bed.get_editor_property("SeatIndex") if SPOTS[i]["kind"] == "lie")
            rest.call_method("BeginRest", (lie,))
            yield from seconds(2.5)
            assert rest.get_editor_property("Spot") == lie and (camera.get_camera_location() - rest.get_editor_property("SpotEye")[lie]).length() < 8
            overlays = [p for p in bedcare.get_editor_property("OverParts") if p.is_visible()]
            assert overlays, "lying down did not rumple the duvet"
            assert all((p.get_world_location() - away[bed]).length() < .5 for p in overlays)
            rest.call_method("StandUp")
            yield from seconds(1.5)
            result["stood up"] = str(pawn.get_actor_location())
            assert rest.get_editor_property("Spot") < 0
            picture("bed-rumpled", bedside, homes[bed][0] + u.Vector(-20, 0, 60))
            yield from layout(23, {r: (homes[r][0], homes[r][1].quaternion()) for r in seats})
            bad = {r.get_editor_property("FurnitureId"): b for r in seats if (b := wrong(r, 0, u.Vector(), homes[r][0]))}
            assert not bad, bad
            for r in seats:
                assert not others(r, 0, u.Vector(), homes[r][0])[0]
            hand = parts["BPC_LundenHand_C"]
            while not hand.get_editor_property("HomeReady"):
                yield from tick()
            tables = [r for r in receivers if len(r.get_editor_property("TopIndex")) and r not in seats]
            surfaces = M["interaction"]["carry"]["surfaces"]
            tags = list(hand.get_editor_property("ItemTags"))

            def thing(tag):
                box, = u.GameplayStatics.get_all_actors_with_tag(game, "carry:" + str(tag))
                return box.get_attach_parent_actor()

            start = {str(t): thing(t).get_actor_transform() for t in tags}
            decor = {a: a.get_actor_location() for r in tables for a in r.get_editor_property("Decor")}
            assert any(a.get_actor_label().startswith("furn_fruitbowl") or "fruitbowl" in str(a.tags) for a in decor), [a.get_actor_label() for a in decor]
            table_homes = {r: (r.get_editor_property("FurnitureActor").get_actor_location(),
                               r.get_editor_property("FurnitureActor").get_actor_rotation()) for r in tables}
            plan = {r: (u.Vector(30, 20, 0), 90 if "coffeetable" in r.get_editor_property("FurnitureId") else 0) for r in tables}
            yield from layout(31, {r: (table_homes[r][0] + v, turned(table_homes[r][1], t)) for r, (v, t) in plan.items()})
            yield from seconds(1.2)
            moved_things, tops_ok = {}, []
            for r, (v, t) in plan.items():
                home = table_homes[r][0]
                c, n = math.cos(math.radians(t)), math.sin(math.radians(t))
                for i in r.get_editor_property("TopIndex"):
                    lo, hi = surfaces[i]["min"]["unreal"], surfaces[i]["max"]["unreal"]
                    cx, cy = (lo[0] + hi[0]) / 2 - home.x, (lo[1] + hi[1]) / 2 - home.y
                    want = u.Vector(home.x + v.x + c * cx - n * cy, home.y + v.y + n * cx + c * cy, lo[2])
                    got = (hand.get_editor_property("TopMin")[i] + hand.get_editor_property("TopMax")[i]) * .5
                    tops_ok.append((got - want).length() < .2)
                    span = hand.get_editor_property("TopMax")[i] - hand.get_editor_property("TopMin")[i]
                    want_span = (abs(c) * (hi[0] - lo[0]) + abs(n) * (hi[1] - lo[1]), abs(n) * (hi[0] - lo[0]) + abs(c) * (hi[1] - lo[1]))
                    tops_ok.append(abs(span.x - want_span[0]) < .2 and abs(span.y - want_span[1]) < .2)
                for tag, was in start.items():
                    at = was.translation
                    on = any(abs(at.x - (surfaces[i]["min"]["unreal"][0] + surfaces[i]["max"]["unreal"][0]) / 2) <= (surfaces[i]["max"]["unreal"][0] - surfaces[i]["min"]["unreal"][0]) / 2
                             and abs(at.y - (surfaces[i]["min"]["unreal"][1] + surfaces[i]["max"]["unreal"][1]) / 2) <= (surfaces[i]["max"]["unreal"][1] - surfaces[i]["min"]["unreal"][1]) / 2
                             and -2 <= at.z - surfaces[i]["min"]["unreal"][2] <= 30 for i in r.get_editor_property("TopIndex"))
                    if on:
                        x, y = at.x - home.x, at.y - home.y
                        moved_things[tag] = u.Vector(home.x + v.x + c * x - n * y, home.y + v.y + n * x + c * y, at.z)
            assert all(tops_ok), tops_ok
            assert len(moved_things) >= 3, list(moved_things)
            for tag, was in start.items():
                got = thing(tag).get_actor_location()
                want = moved_things.get(tag, was.translation)
                assert (got - want).length() < .5, (tag, str(got), str(want))
            for r, (v, t) in plan.items():
                home, c, n = table_homes[r][0], math.cos(math.radians(t)), math.sin(math.radians(t))
                for a in r.get_editor_property("Decor"):
                    x, y = decor[a].x - home.x, decor[a].y - home.y
                    want = u.Vector(home.x + v.x + c * x - n * y, home.y + v.y + n * x + c * y, decor[a].z)
                    assert (a.get_actor_location() - want).length() < .5, (a.get_actor_label(), str(a.get_actor_location()), str(want))
            result["things on tables"] = sorted(moved_things)
            result["decor on tables"] = sorted(a.get_actor_label() for a in decor)
            picture("tables", u.Vector(250, 900, 175), u.Vector(390, 1080, 50))
            yield from layout(32, {r: (table_homes[r][0], table_homes[r][1].quaternion()) for r in tables})
            yield from seconds(1.2)
            for tag, was in start.items():
                assert (thing(tag).get_actor_location() - was.translation).length() < .5, tag
            for a, was in decor.items():
                assert (a.get_actor_location() - was).length() < .5, a.get_actor_label()
            chest_ids = ("nordkisa", "worklamp", "malm", "kullen", "alex", "nordli", "smastad", "huego", "besta", "klk", "vanity", "tillydesk", "gamingdesk",
                         "secretary", "nesthub", "nestmini", "photoframe", "palm", "coatrack", "shoerack", "hookrail", "towelhooks", "cleaning", "tv-1", "laptop", "symfonisk", "basketholder", "rug")
            chests = [r for r in receivers if any("-%s-" % k in r.get_editor_property("FurnitureId") for k in chest_ids)]
            lamped = [r for r in receivers if len(r.get_editor_property("LampTags")) and r not in chests]
            assert len(lamped) >= 8, [r.get_editor_property("FurnitureId") for r in lamped]
            lamp_homes = {r: (r.get_editor_property("FurnitureActor").get_actor_location(), r.get_editor_property("FurnitureActor").get_actor_rotation())
                          for r in lamped}

            def lights(r):
                for tag in r.get_editor_property("LampTags"):
                    lamp, = u.GameplayStatics.get_all_actors_with_tag(game, tag)
                    yield tag, lamp, lamp.get_component_by_class(u.PointLightComponent)

            before = {str(t): (lamp.get_actor_location(), light.get_editor_property("light_function_material"), light.get_editor_property("cast_shadows"))
                      for r in lamped for t, lamp, light in lights(r)}
            assert sum(1 for _, m, _ in before.values() if m) >= 7 and not any(c for _, _, c in before.values()), before  # (the tree's: out of season)
            sky_game, = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
            sky_game.set_editor_property("Hour", 21.5)
            floor_lamp = next(r for r in lamped if "floorlamp" in r.get_editor_property("FurnitureId"))
            shift_lamp = {r: u.Vector(0, 40, 0) if "walllamp" in r.get_editor_property("FurnitureId") else u.Vector(60, -40, 0) for r in lamped}
            yield from layout(41, {r: (lamp_homes[r][0] + shift_lamp[r], lamp_homes[r][1].quaternion()) for r in lamped})
            yield from seconds(1.5)
            for r in lamped:
                for t, lamp, light in lights(r):
                    want = before[str(t)][0] + shift_lamp[r]
                    assert (lamp.get_actor_location() - want).length() < .5, (str(t), str(lamp.get_actor_location()), str(want))
                    assert not light.get_editor_property("light_function_material") and light.get_editor_property("cast_shadows"), str(t)
            result["masks"] = {r.get_editor_property("FurnitureId"): [str(m.get_name()) if m else None for m in r.get_editor_property("LampMasks")]
                               for r in lamped}
            (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
            for tag, was in start.items():
                assert (thing(tag).get_actor_location() - was.translation).length() < .5, ("a lamp took a thing along", tag)
            yield from seconds(2.0)
            picture("lamp-moved", u.Vector(300, 760, 170), lamp_homes[floor_lamp][0] + u.Vector(60, -40, 60))
            yield from layout(42, {r: (lamp_homes[r][0], lamp_homes[r][1].quaternion()) for r in lamped})
            yield from seconds(1.5)
            for r in lamped:
                for t, lamp, light in lights(r):
                    loc, mask, _ = before[str(t)]
                    back = (str(t), str(lamp.get_actor_location()), str(loc), str(light.get_editor_property("light_function_material")), str(mask),
                            light.get_editor_property("cast_shadows"))
                    assert (lamp.get_actor_location() - loc).length() < .5, back
                    assert light.get_editor_property("light_function_material") == mask, back
                    assert not light.get_editor_property("cast_shadows"), back
            picture("lamp-home", u.Vector(300, 760, 170), lamp_homes[floor_lamp][0] + u.Vector(60, -40, 60))
            assert len(chests) == 46, [r.get_editor_property("FurnitureId") for r in chests]
            chest_homes = {r: (r.get_editor_property("FurnitureActor").get_actor_location(), r.get_editor_property("FurnitureActor").get_actor_rotation())
                           for r in chests}
            lit = {str(t): lamp.get_actor_location() for r in chests for t, lamp, _ in lights(r)}
            washes = {a: a.get_actor_location() for r in chests for t in r.get_editor_property("DecorTags") if not str(t).endswith(":contact-shadow")
                      for a in u.GameplayStatics.get_all_actors_with_tag(game, t)}
            assert len(washes) == 6, len(washes)  # the display cabinet's own light and five washes
            things_before = {str(t): thing(t).get_actor_location() for t in tags}
            nudge = u.Vector(12, 12, 0)
            yield from layout(51, {r: (chest_homes[r][0] + nudge, chest_homes[r][1].quaternion()) for r in chests})
            yield from seconds(1.5)
            counts = {}
            for r in chests:
                bad, count = others(r, 0, nudge, chest_homes[r][0])
                assert not bad, bad
                for t, lamp, _ in lights(r):
                    assert (lamp.get_actor_location() - lit[str(t)] - nudge).length() < .5, str(t)
                    count["light"] = count.get("light", 0) + 1
                for i in r.get_editor_property("TopIndex"):
                    lo = surfaces[i]["min"]["unreal"]
                    assert (hand.get_editor_property("TopMin")[i] - u.Vector(*lo) - nudge).length() < .2, (r.get_editor_property("FurnitureId"), i)
                    count["top"] = count.get("top", 0) + 1
                counts[r.get_editor_property("FurnitureId")] = count
            for a, was in washes.items():
                assert (a.get_actor_location() - was - nudge).length() < .5, a.get_actor_label()
            water = parts["BPC_LundenWatering_C"]
            for r in chests:
                for i in r.get_editor_property("PlantIndex"):
                    want = u.Vector(*M["interaction"]["watering"]["plants"][i]["centreCm"]) + nudge
                    assert (water.get_editor_property("PlantCentres")[i] - want).length() < .5, (r.get_editor_property("FurnitureId"), i)
                    counts.setdefault(r.get_editor_property("FurnitureId"), {})["plant"] = 1
            rugs_m = M["interaction"]["carry"]["rugs"]
            for r in chests:
                for i in r.get_editor_property("RugIndex"):
                    assert (hand.get_editor_property("RugCentre")[i] - u.Vector(*rugs_m[i]["centre"]["unreal"]) - nudge).length() < .2, i
                    counts.setdefault(r.get_editor_property("FurnitureId"), {})["rug"] = 1
            result["chests"] = counts
            anchors = {r.get_editor_property("FurnitureId"): r.get_editor_property("Anchor") for r in chests
                       if "-tv-" in r.get_editor_property("FurnitureId") or "laptop" in r.get_editor_property("FurnitureId")}
            assert all(v == (0 if "-tv-" in k else 2) for k, v in anchors.items()), anchors  # (a wall TV moves as a floor piece, as on the web)
            assert not counts["f-worklamp-1-5.3-1.38-0-0"].get("top") and counts["f-nordkisa-1-5.319999999999999-1.38-0-0"].get("top") == 1, counts
            moved_on_chests = [t for t, was in things_before.items() if (thing(t).get_actor_location() - was - nudge).length() < .5]
            result["things on chests"] = moved_on_chests
            holder = next(r for r in chests if "basketholder" in r.get_editor_property("FurnitureId"))
            result["holder"] = {"home items": [str(tags[i]) for i in holder.get_editor_property("HomeItems")],
                                "ball before": str(things_before.get("furn_basketball_l1_x33_z1108")),
                                "ball now": str(thing("furn_basketball_l1_x33_z1108").get_actor_location()),
                                "held": hand.get_editor_property("Held"), "slots": list(hand.get_editor_property("SlotItems"))}
            (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
            assert "furn_basketball_l1_x33_z1108" in moved_on_chests, moved_on_chests  # (the ball in its moved wall holder)
            assert all((thing(t).get_actor_location() - was).length() < .5 or t in moved_on_chests for t, was in things_before.items())
            besta = next(r for r in chests if "besta" in r.get_editor_property("FurnitureId"))
            picture("cabinet", u.Vector(260, 1000, 170), chest_homes[besta][0] + nudge + u.Vector(0, 0, 120))
            picture("chest", u.Vector(330, 900, 520), chest_homes[next(r for r in chests if "malm-1-5.05" in r.get_editor_property("FurnitureId"))][0] + u.Vector(0, 0, 90))
            yield from layout(52, {r: (chest_homes[r][0], chest_homes[r][1].quaternion()) for r in chests})
            yield from seconds(1.5)
            for r in chests:
                assert not others(r, 0, u.Vector(), chest_homes[r][0])[0]
            for a, was in washes.items():
                assert (a.get_actor_location() - was).length() < .5, a.get_actor_label()
            for t, was in things_before.items():
                assert (thing(t).get_actor_location() - was).length() < .5, t
            # a turned rug: a spot near its far end along its own length is still on it for the hand (build_hand.py FindSpot's rule)
            living = next(r for r in chests if r.get_editor_property("FurnitureId") == "f-rug-0-3.9-10.6-0-0")
            k = living.get_editor_property("RugIndex")[0]
            yield from layout(53, {living: (chest_homes[living][0], turned(chest_homes[living][1], 30))})
            yield from seconds(1.0)
            model = living.get_editor_property("FurnitureActor")
            home_tf = u.Transform(chest_homes[living][0], chest_homes[living][1], u.Vector(1, 1, 1))
            end = u.Vector(*rugs_m[k]["centre"]["unreal"]) + u.Vector(rugs_m[k]["half"][0] - 8, rugs_m[k]["half"][1] - 8, 0)  # (a corner)
            far = model.get_actor_transform().transform_location(home_tf.inverse_transform_location(end))
            centre, turn = hand.get_editor_property("RugCentre")[k], hand.get_editor_property("RugYaw")[k]
            dx, dy = far.x - centre.x, far.y - centre.y
            def on_rug(turn):
                c, sn = math.cos(math.radians(turn)), math.sin(math.radians(turn))
                return abs(c * dx - sn * dy) < rugs_m[k]["half"][0] and abs(sn * dx + c * dy) < rugs_m[k]["half"][1]

            result["turned rug"] = {"yaw": turn, "far": str(far), "on": on_rug(turn), "on with the old yaw": on_rug(rugs_m[k]["yaw"])}
            assert on_rug(turn) and not on_rug(rugs_m[k]["yaw"]), result["turned rug"]  # (the corner leaves the unturned box)
            yield from layout(54, {living: (chest_homes[living][0], chest_homes[living][1].quaternion())})
            yield from seconds(1.0)
            assert abs(hand.get_editor_property("RugYaw")[k] - rugs_m[k]["yaw"]) < .01
            # groups (src/furnituregroups.js groupFor): a rug carries nothing; the nightstand its lamp; the TV bench its TV
            groups = {}
            for r in receivers:
                r.call_method("GatherMembers")
                members = sorted(m.get_editor_property("FurnitureId") for m in r.get_editor_property("Members"))
                if members:
                    groups[r.get_editor_property("FurnitureId")] = members
            result["groups"] = groups
            assert not any("-rug-" in k for k in groups), groups
            assert groups.get("f-nordkisa-1-5.319999999999999-1.38-0-0") == ["f-worklamp-1-5.3-1.38-0-0"], groups
            assert "f-tv-0-4.25-8-0-0" in groups.get("f-byas-0-4.25-8.01-0-0", []), groups
            assert "f-laptop-1-2.3680000000000003-11.739999999999998-0-0" in sum(groups.values(), []), groups  # (on a desk's top)
            # rugs under pieces (src/rearrange.js floorRest + rugFor): the coffee table stands on the living-room rug
            table = next(r for r in receivers if r.get_editor_property("FurnitureId").startswith("f-coffeetable"))
            lift, rest = table.get_editor_property("FloorLift"), table.get_editor_property("FloorRest")
            spot = table.get_editor_property("FurnitureActor").get_actor_location()
            angle = table.get_editor_property("FurnitureActor").get_actor_rotation()
            on = table.call_method("RugLift", (u.Vector(spot.x, spot.y, 0), angle))
            off = table.call_method("RugLift", (u.Vector(spot.x - 260, spot.y, 0), angle))
            result["rug under the coffee table"] = {"lift": lift, "rest": rest, "on": on, "off": off}
            assert abs(lift - rest - 1.4) < .05 and abs(on - 1.4) < .05 and off == 0, result["rug under the coffee table"]
            rug_r = next(r for r in receivers if r.get_editor_property("FurnitureId") == "f-rug-0-3.9-10.6-0-0")
            assert not rug_r.get_editor_property("OnRugs") and rug_r.call_method("RugLift", (u.Vector(390, 1060, 0), angle)) == 0
            # reconcileRugSupport: the rug's preview 3 m north; the coffee table, on the floor now, gets a row 1.4 cm lower
            ghost = rug_r.get_editor_property("PreviewRoot")
            was_ghost = ghost.get_actor_transform()
            rug_k = rug_r.get_editor_property("RugIndex")[0]
            centre_before = hand.get_editor_property("RugCentre")[rug_k]
            ghost.set_actor_location(rug_r.get_editor_property("FurnitureActor").get_actor_location() + u.Vector(0, -300, 0), False, True)
            rug_r.call_method("AddRugRows")
            rows = [str(x).split("\t") for x in rug_r.get_editor_property("RugRows")]
            ghost.set_actor_transform(was_ghost, False, True)
            result["rug rows"] = rows
            row = next((r for r in rows if r[0].startswith("f-coffeetable")), None)
            assert row and abs(float(row[4]) - (spot.z - 1.4)) < .05, rows
            bench = next((r for r in rows if r[0].startswith("f-byas")), None)
            tv = next((r for r in rows if r[0] == "f-tv-0-4.25-8-0-0"), None)
            assert bench and tv, rows  # (the bench, now on the rug, rises with its TV)
            assert (hand.get_editor_property("RugCentre")[rug_k] - centre_before).length() < .01, "the hand's rug place was not put back"
            result["lamps"] = sorted(str(t) for r in lamped for t, _, _ in lights(r))
            result["pieces"] = sorted(r.get_editor_property("FurnitureId") for r in seats)
            u.log("LUNDEN_FURNITURE_SEATS_OK " + json.dumps(result))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, editor)
