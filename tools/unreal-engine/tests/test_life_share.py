"""#2341: the web's life items that the Windows hand carries (the cutting board, the bread bag, the hot-dog buns and the
sausage pack) follow the room in Play In Editor on L_Lunden.

The launcher (unreal/Launcher/SharedLife.cs) shows the room's `li` instance of each as the shared thing `z<i>`
(tools/unreal-engine/python/shared_thing_ids.py LIFE) and turns the game's `shared th z<i>` commands into `li` records;
its xUnit test drives that through a local Worker with the web's own LifeShare. Here the production BPC_LundenSharedThings
gets those `th` rows from this script, with injected E presses for the hand. Checks: the four carry items have their
`z` ids and every earlier thing keeps its id; a welcome lays the board on the worktop where a web player put it and hides
the bread bag another player holds; our take and put of the board are told as `z0`; the web player takes the board
(hidden here), lays the bread bag on the worktop and sends the board home. Slices (#2341, SharedLife `sl` rows fed to the
production BP_LundenSandwich.ApplySharedSlices): the room's three sandwiches lie on the board and a plate with their
toppings, toast and bites and the bread bag's count; our push of the board's slices onto the plate is told as one
`shared sl` report; the room's slice in our hand and an empty kitchen rebuild the slices; a buttered slice the web laid
loose on the worktop lies there and our E takes it, told as one report; offline nothing changes.
Cheese and cucumber slices (#3156, SharedLife `tp` rows fed to ApplySharedPieces): on the board, loose on the worktop and on
a plate; the report says so; our take of the loose one is told; a rev without rows takes them away; offline they stay.
Sausages (#2341, SharedLife `sg` rows fed to the production BP_LundenSausages.ApplySharedSausages): the room's sausages lie on
the grate, the plate, the worktop and in the pan with their cooking and bites, the pack's and the bag's counts and opened;
our take of the one on the worktop is told as a `shared sg` report; the room eats everything up but the one in our hand;
offline nothing changes. Buns (#2341, `bn` rows on the same rev): the room's hot dog lies on the worktop with its sausage and
bite, a plain bun on the first plate; our take of the hot dog is told; the room eating them up empties our hand's; a bun
the web laid on the board's spot 3 lies there and our E takes it, told as in our hand.
Frozen meals (#2341, SharedLife `fm` rows fed to the production BP_LundenFrozenMeals.ApplySharedFrozen): the room's warm pizza
lies on the first plate with a bite taken, another on the worktop, a wrapped pirog beside it, an unwrapped, bitten chocolate
cone there too (one of the game's chocolate cones), the boxes' counts; our take of the pirog is told as a `shared fm` report;
the room eats the pizzas and the cone up and puts the pirog, unwrapped and bitten, in our hand; offline nothing changes.
Run: copy this file to
unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_life_share
Writes Saved/LifeShare2341/result.json (and pictures with an RHI); logs LUNDEN_LIFE_SHARE_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/python"))
import player_view  # noqa: E402
import save_isolation  # noqa: E402
from shared_thing_ids import LIFE  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/LifeShare2341"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT.mkdir(parents=True, exist_ok=True)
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
eye.tags = [u.Name("test:life-capture")]
eye.capture_component2d.set_editor_property("capture_every_frame", False)
eye.capture_component2d.set_editor_property("capture_on_movement", False)
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()
HEADER = "1\tme0000\t-1\t-1\t1\t"
# the things shared before #2341's life items (62, a201b9dc8): each must keep its id
EARLIER = 62


def picture(game, name):
    camera = u.GameplayStatics.get_player_camera_manager(game, 0)
    actor = u.GameplayStatics.get_all_actors_with_tag(game, "test:life-capture")[0]
    actor.set_actor_location_and_rotation(camera.get_camera_location(), camera.get_camera_rotation(), False, True)
    comp = actor.capture_component2d
    pawn = u.GameplayStatics.get_player_character(game, 0)
    target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    for field, value in {"hidden_actors": [pawn, *pawn.get_attached_actors(True, True)], "texture_target": target,
                         "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": player_view.capture_fov(camera, target),
                         "always_persist_rendering_state": True, "override_custom_near_clipping_plane": True,
                         "custom_near_clipping_plane": 45.0}.items():  # (past our own figure: the board is ~90 cm away)
        comp.set_editor_property(field, value)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        comp.capture_scene()
    u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "steps": []}, []
    try:
        deadline = time.monotonic() + 300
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
                    raise RuntimeError("Life share test timed out")
                yield

        comps = {x.get_class().get_name(): x for x in pawn.get_components_by_class(u.ActorComponent)}
        hand, share = comps["BPC_LundenHand_C"], comps.get("BPC_LundenSharedThings_C")
        if not share:
            raise RuntimeError("Register BPC_LundenSharedThings with build_player.py first")
        while not share.get_editor_property("Ready"):
            yield from seconds(0.2)
        u.SystemLibrary.clear_timer(share, "Sync")  # this script is the room now
        wires = list(share.get_editor_property("WireIds"))
        items = [str(n) for n in share.get_editor_property("ItemIds")]
        ids = dict(zip(items, wires))
        result["ids"] = ids

        def say(label, ok, **more):
            hit, held = hand.get_editor_property("HitActor"), hand.get_editor_property("Held")
            row = {"step": label, "ok": bool(ok), "held": held, "heldTag": str(list(hand.get_editor_property("ItemTags"))[held]) if held >= 0 else None,
                   "hit": hit.get_actor_label() if hit else None, **more}
            result["steps"].append(row)
            if not ok:
                problems.append(f"{label}: {row}")

        others = {i: w for i, w in ids.items() if i not in LIFE}
        say("the life items have their z ids, the earlier things keep theirs",
            all(ids.get(i) == w for i, w in LIFE.items()) and len(others) == EARLIER and not any(w.startswith("z") for w in others.values()),
            life={i: ids.get(i) for i in LIFE}, earlier=len(others))
        things = list(share.get_editor_property("Things"))
        boxes = list(share.get_editor_property("Boxes"))
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        k = {w: wires.index(w) for w in ("z0", "z1")}
        actor = {w: things[k[w]] for w in k}
        box = {w: boxes[k[w]] for w in k}
        index = {w: tags.index(items[k[w]]) for w in k}
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        homes = {w: actor[w].get_actor_location() for w in k}
        result["homes"] = {w: [round(v.x, 1), round(v.y, 1), round(v.z, 1)] for w, v in homes.items()}

        def loc(a):
            v = a.get_actor_location()
            return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]

        def sent():
            return [str(s) for s in share.get_editor_property("Sent")]

        def step(*rows, welcome=1):
            share.call_method("Step", ("\n".join([HEADER, f"things\t{welcome}", *rows]),))
            yield

        def visible(w):
            return not actor[w].get_editor_property("hidden") and box[w].get_actor_enable_collision()

        def stand(x, y, z, target):
            pawn.set_actor_location(u.Vector(x, y, z + half + 4), False, True)
            movement.stop_movement_immediately()
            yield from seconds(0.5)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
            yield from seconds(0.3)

        def press():
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
            yield from seconds(0.4)

        def down(x, y, top):
            above = u.Vector(x, y, top + 40)
            hit = u.SystemLibrary.line_trace_single(game, above, above - u.Vector(0, 0, 80), u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                    [pawn, actor["z0"]], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            hit = hit.to_tuple() if hit else None
            return hit[5] if hit and hit[0] else None

        # The worktop by the board's rack (the web's worktop: 0.93 m): two free spots out from the splashback, and a floor
        # spot for the player in front of them.
        rack = homes["z0"]
        spots = []
        for r in (30, 45, 60):
            for a in range(0, 360, 30):
                x, y = rack.x + r * math.cos(math.radians(a)), rack.y + r * math.sin(math.radians(a))
                p = down(x, y, 93)
                if p and abs(p.z - 93) < 3 and all(math.dist((p.x, p.y), (s.x, s.y)) > 35 for s in spots):
                    spots.append(p)
            if len(spots) >= 2:
                break
        if len(spots) < 2:
            raise RuntimeError(f"No free worktop by the board's rack at {result['homes']['z0']}")
        result["spots"] = [[round(s.x, 1), round(s.y, 1), round(s.z, 1)] for s in spots]
        mid = u.Vector((spots[0].x + spots[1].x) / 2, (spots[0].y + spots[1].y) / 2, 0)
        out_x, out_y = mid.x - rack.x, mid.y - rack.y
        n = math.hypot(out_x, out_y) or 1
        feet = (mid.x + out_x / n * 70, mid.y + out_y / n * 70, 0)

        # 1. The welcome: a web player laid the board on the worktop, turned 30 degrees; another holds the bread bag.
        lay = spots[0]
        rows = [f"th\tz0\t1\tworld\t0\t0\t{lay.x:.1f}\t{lay.y:.1f}\t{lay.z + 0.1:.1f}\t0\t30\t0", "th\tz1\t2\theld\t0\t0",
                "th\tz2\t3\thome\t0\t0", "th\tz3\t4\thome\t0\t0"]
        yield from step(*rows)
        say("welcome lays the board where the web put it", math.dist(loc(actor["z0"]), (round(lay.x, 1), round(lay.y, 1), round(lay.z + 0.1, 1))) < 0.3
            and abs(math.remainder(actor["z0"].get_actor_rotation().yaw - 30, 360)) < 0.3 and visible("z0") and share.get_editor_property("Live"),
            at=loc(actor["z0"]))
        say("the bread bag another player holds is gone", not visible("z1") and share.get_editor_property("HeldByOther")[k["z1"]])
        yield from stand(*feet, actor["z0"].get_actor_location())
        if RHI:
            picture(game, "board-laid-by-web")
        # 2. We take the board: told as z0's take.
        yield from press()
        yield from step(*rows)
        say("our take of the board is told", hand.get_editor_property("Held") == index["z0"] and sent()[-1:] == ["shared\tth\tz0\ttake"], sent=sent()[-2:])
        rows.append("th\tz0\t5\theld\t1\t0")  # the launcher's row after the room's echo: nothing changes
        yield from step(*rows)
        say("our echo changes nothing", hand.get_editor_property("Held") == index["z0"])
        # 3. We lay it on the other spot: told as a put at the actor's place and turn.
        yield from stand(*feet, spots[1])
        yield from press()
        yield from step(*rows)
        last = sent()[-1].split("\t")
        at, rot = loc(actor["z0"]), actor["z0"].get_actor_rotation()
        say("our put of the board is told", len(last) == 10 and last[:4] == ["shared", "th", "z0", "put"]
            and math.dist([float(v) for v in last[4:7]], at) < 0.3 and abs(math.remainder(float(last[8]) - rot.yaw, 360)) < 0.2
            and hand.get_editor_property("Held") == -1 and math.dist(at[:2], (spots[1].x, spots[1].y)) < 40, sent=sent()[-1], at=at)
        rows.append(f"th\tz0\t6\tworld\t1\t0\t{at[0]}\t{at[1]}\t{at[2]}\t0\t{rot.yaw}\t0")
        if RHI:
            yield from stand(*feet, actor["z0"].get_actor_location())
            picture(game, "board-put-by-windows")
        # 4. The web player takes the board: gone here, and E finds nothing.
        rows.append("th\tz0\t7\theld\t0\t0")
        yield from step(*rows)
        say("the board another player holds is gone", not visible("z0") and share.get_editor_property("HeldByOther")[k["z0"]])
        yield from press()
        say("cannot take the board they hold", hand.get_editor_property("Held") == -1)
        # 5. They lay the bread bag on the worktop and send the board home to its rack.
        bag = spots[0]
        rows += [f"th\tz1\t8\tworld\t0\t0\t{bag.x:.1f}\t{bag.y:.1f}\t{bag.z + 0.1:.1f}\t0\t-60\t0", "th\tz0\t9\thome\t0\t0"]
        yield from step(*rows)
        say("the bread bag lies where they put it", visible("z1") and math.dist(loc(actor["z1"]), (round(bag.x, 1), round(bag.y, 1), round(bag.z + 0.1, 1))) < 0.3,
            at=loc(actor["z1"]))
        say("the board is back in its rack", visible("z0") and math.dist(loc(actor["z0"]), [homes["z0"].x, homes["z0"].y, homes["z0"].z]) < 0.3,
            at=loc(actor["z0"]))
        if RHI:
            yield from stand(*feet, actor["z1"].get_actor_location())
            picture(game, "bread-bag-laid-by-web")
        # 6. We take the bread bag they laid there: told as z1's take. (#2341: E at a bag with slices in it outside the pantry
        # gives a slice, the web's dispense; an empty one is taken, as here: the room's count comes with the slices below)
        sandwich0 = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenSandwich.BP_LundenSandwich_C"))
        sandwich0.set_editor_property("BagLeft", 0.0)
        yield from stand(*feet, actor["z1"].get_actor_location())
        yield from press()
        yield from step(*rows)
        say("our take of the bread bag is told", hand.get_editor_property("Held") == index["z1"] and sent()[-1] == "shared\tth\tz1\ttake", sent=sent()[-2:])
        yield from press()  # (put it down again: the hand is free for the slices)
        # 7. #2341: the slices. The board lies on the worktop (the room's word); the room's sandwiches are shown from its rows.
        sandwich = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenSandwich.BP_LundenSandwich_C"))
        while not sandwich.get_editor_property("Loaded"):
            yield from seconds(0.2)
        u.SystemLibrary.clear_timer(sandwich, "SyncSharedSlices")  # this script is the room now
        rows.append(f"th\tz0\t10\tworld\t0\t0\t{lay.x:.1f}\t{lay.y:.1f}\t{lay.z + 0.1:.1f}\t0\t30\t0")
        yield from step(*rows)
        sv = lambda name: sandwich.get_editor_property(name)  # noqa: E731

        def slices(*lines):
            sandwich.call_method("ApplySharedSlices", ("\n".join([HEADER, "things\t1", *lines]),))
            yield

        yield from slices("sl-rev\t7\t9", "sl\t0\t0\t1\t0\t4\t1\t1\t1\t0\t0", "sl\t0\t0\t2\t0\t3\t0\t0\t0\t0\t1",
                          "sl\t0\t1\t0\t0\t4\t1\t0\t0\t1\t0")
        spares = [list(sv(n)) for n in ("XWhere", "XSpot", "XPlate", "XBites", "XToasted", "XEgg", "XButter")]
        say("the room's sandwiches are shown", sv("SliceLive") and sv("SliceRevText") == "7" and sv("Exists") and not sv("InHand")
            and (sv("Where"), sv("Spot"), sv("Bites"), sv("HasButter"), sv("CheeseN"), sv("CucN")) == (0, 1, 4, True, 1, 1)
            and [x[0] for x in spares] == [0, 2, 0, 3, True, 0, False] and [x[1] for x in spares] == [1, 0, 0, 4, False, 1, True]
            and all(w == -1 for w in spares[0][2:]) and abs(sv("BagLeft") - 9) < 1e-6 and sv("SliceApplied") >= 1,
            spares=[x[:2] for x in spares], bag=sv("BagLeft"))
        report = str(sandwich.call_method("SliceReport"))
        say("what the room says is no news", str(sv("SliceSent")) == report, report=report)
        if RHI:
            yield from stand(*feet, actor["z0"].get_actor_location())
            picture(game, "slices-laid-by-web")
        # our push of the board's slices onto the plate: one report with the room's rev
        sandwich.call_method("Push", (0,))
        yield
        command = str(sv("SliceCommand")).split("\t")
        say("our push is told as one report", command[:3] == ["shared", "sl", "7"] and abs(float(command[3]) - 9) < 1e-6
            and sorted(command[4:]) == sorted(["0,1,1,0,4,1,1,1,0,0,0,0,0,0", "0,1,2,0,3,0,0,0,0,1,0,0,0,0", "0,1,0,0,4,1,0,0,1,0,0,0,0,0"]),
            command=command)
        # the room's slice in our hand (bitten twice), then an empty kitchen; offline nothing changes
        yield from slices("sl-rev\t8\t8", "sl\t1\t0\t0\t0\t2\t1\t0\t0\t0\t0")
        say("the room's slice in our hand", sv("Exists") and sv("InHand") and sv("Bites") == 2 and all(w == -1 for w in sv("XWhere"))
            and abs(sv("BagLeft") - 8) < 1e-6)
        yield from slices("sl-rev\t9\t8")
        say("an empty kitchen has no slices", not sv("Exists") and not sv("InHand") and all(w == -1 for w in sv("XWhere")))
        # #2341: a buttered slice lying loose where the web laid it on the worktop (w 2, its x y z yaw) beside a plain one on
        # the board; the report says so; we take the loose one into the hand (E at it), told as one report
        lx, ly, lz = round(spots[1].x), round(spots[1].y), 93  # (the web's worktop, 0.93 m: the collision top lies ~2 cm under it)
        yield from slices("sl-rev\t11\t8", f"sl\t0\t2\t0\t0\t3\t1\t0\t0\t0\t0\t{lx}\t{ly}\t{lz}\t30",
                          "sl\t0\t0\t2\t0\t4\t0\t0\t0\t0\t0")
        at = sandwich.get_actor_location()
        say("the room's loose slice lies on the worktop", sv("Exists") and not sv("InHand") and sv("Where") == 2 and sv("Bites") == 3
            and sv("HasButter") and math.dist((at.x, at.y, at.z), (lx, ly, lz + 0.3)) < 0.6
            and abs(math.remainder(sandwich.get_actor_rotation().yaw - 30, 360)) < 0.6 and list(sv("XWhere"))[0] == 0
            and not sandwich.get_editor_property("hidden") and not sv("Bread").get_editor_property("hidden"),
            at=loc(sandwich), where=sv("Where"), hidden=[sandwich.get_editor_property("hidden"), sv("Bread").get_editor_property("hidden")],
            bread=loc(sv("Bread")), drawn=sv("Bread").static_mesh_component.is_visible(),
            parent=(sandwich.get_attach_parent_actor().get_actor_label() if sandwich.get_attach_parent_actor() else None))
        report = str(sandwich.call_method("SliceReport"))
        say("the loose slice is reported where it lies", str(sv("SliceSent")) == report
            and abs(float(report.split("\t")[0]) - 8) < 1e-6
            and report.split("\t")[1:] == [f"0,2,0,0,3,1,0,0,0,0,{lx},{ly},{lz},30", "0,0,2,0,4,0,0,0,0,0,0,0,0,0"], report=report)
        if RHI:
            yield from stand(*feet, at)
            picture(game, "slice-laid-loose-by-web")
            result["loosePicture"] = {"at": loc(sandwich), "bread": loc(sv("Bread")), "drawn": sv("Bread").static_mesh_component.is_visible(),
                                      "hidden": sv("Bread").is_hidden_ed() if hasattr(sv("Bread"), "is_hidden_ed") else None,
                                      "actorHidden": [sandwich.get_editor_property("hidden"), sv("Bread").get_editor_property("hidden")],
                                      "compHidden": sv("Bread").static_mesh_component.get_editor_property("hidden_in_game"),
                                      "scale": [sandwich.get_actor_scale3d().x, sv("Bread").get_actor_scale3d().x]}
        sandwich.call_method("Use", (None, False, sv("Pick"), False))  # (#2341: the take is the E)
        sandwich.call_method("ShareSlices")
        yield
        command = str(sv("SliceCommand")).split("\t")
        say("our take of the loose slice is told", sv("InHand") and command[:3] == ["shared", "sl", "11"]
            and command[4].startswith("1,") and command[4].split(",")[4:6] == ["3", "1"] and command[5] == "0,0,2,0,4,0,0,0,0,0,0,0,0,0",
            command=command)
        yield from slices("sl-rev\t10\t8", "sl\t0\t0\t0\t0\t4\t0\t0\t0\t0\t0")
        yield from slices()
        say("offline the slices stay", not sv("SliceLive") and sv("Exists") and sv("Spot") == 0 and sv("SliceRevText") == "10")
        # 7b. #3156: the cheese and cucumber slices (SharedLife `tp` rows fed to ApplySharedPieces): a cheese slice on the board's
        # spot 3, a cucumber slice lying loose where the web laid it, one on the plate of row 0; the report says so; we take the
        # loose one (E at it), told as one report; a new rev without rows takes them away; offline they stay
        u.SystemLibrary.clear_timer(sandwich, "FollowBoard")  # (the board lies where the room says; nothing rides it here)

        def pieces(*lines):
            sandwich.call_method("ApplySharedPieces", ("\n".join([HEADER, "things\t1", *lines]),))
            yield

        yield from pieces("tp-rev\t4", "tp\t1\t0\t3\t0\t0\t0\t0\t0", f"tp\t2\t2\t0\t0\t{lx}\t{ly}\t{lz}\t30",
                          "tp\t2\t1\t1\t0\t0\t0\t0\t0")
        roots = list(sv("QRoot"))
        here = roots[1].get_actor_location()
        say("the room's cheese and cucumber slices are shown", sv("PieceLive") and sv("PieceRevText") == "4"
            and list(sv("QKind"))[:4] == [1, 2, 2, 0] and list(sv("QWhere"))[:3] == [0, 2, 1] and list(sv("QSpot"))[0] == 3
            and roots[0].get_attach_parent_actor() == actor["z0"] and roots[2].get_attach_parent_actor() not in (None, actor["z0"])
            and math.dist((here.x, here.y), (lx, ly)) < 0.6 and sv("HeldPiece") == -1 and sv("PieceApplied") >= 1,
            kinds=list(sv("QKind")), where=list(sv("QWhere")), at=loc(roots[1]))
        report = str(sandwich.call_method("PieceReport"))
        say("the pieces are reported where they lie", str(sv("PieceSent")) == report
            and report.split("\t")[1:] == ["1,0,3,0,0,0,0,0", f"2,2,0,0,{lx},{ly},{lz},30", "2,1,1,0,0,0,0,0"], report=report)
        if RHI:
            yield from stand(*feet, actor["z0"].get_actor_location())
            picture(game, "pieces-laid-by-web")
        sandwich.call_method("Use", (None, False, list(sv("QPick"))[1], False))  # (the take is the E)
        sandwich.call_method("SharePieces")
        yield
        command = str(sv("PieceCommand")).split("\t")
        say("our take of the loose cucumber slice is told", sv("HeldPiece") == 1 and command[:3] == ["shared", "tp", "4"]
            and command[3] == "1,0,3,0,0,0,0,0" and command[4].startswith("2,3,") and command[5] == "2,1,1,0,0,0,0,0",
            command=command)
        yield from pieces("tp-rev\t5")
        say("a rev without rows takes them away", all(k == 0 for k in sv("QKind")) and sv("HeldPiece") == -1)
        yield from pieces("tp-rev\t6", "tp\t1\t0\t4\t0\t0\t0\t0\t0")
        yield from pieces()
        say("offline the pieces stay", not sv("PieceLive") and list(sv("QKind"))[0] == 1 and sv("PieceRevText") == "6")
        # 8. #2341: the grill sausages (SharedLife `sg` rows fed to the production BP_LundenSausages.ApplySharedSausages): on the
        # courtyard's grate, on the plate, lying on the worktop where the web laid one, in the frying pan; the pack and the bag
        # with their counts and opened
        grill = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenSausages.BP_LundenSausages_C"))
        while not grill.get_editor_property("Loaded"):
            yield from seconds(0.2)
        u.SystemLibrary.clear_timer(grill, "SyncSharedSausages")  # this script is the room now
        gv = lambda name: grill.get_editor_property(name)  # noqa: E731

        def sausages(*lines):
            grill.call_method("ApplySharedSausages", ("\n".join([HEADER, "things\t1", *lines]),))
            yield

        loose = spots[1]
        lx, ly, lz = round(loose.x), round(loose.y), round(loose.z + 1)
        yield from sausages("sg-rev\t5\t2\t1\t3\t1", "sg\t2\t130\t0\t1\t2\t0\t0\t0\t0\t0", "sg\t4\t120\t1\t0\t0\t0\t0\t0\t0\t0",
                            f"sg\t7\t0\t0\t0\t0\t0\t{lx}\t{ly}\t{lz}\t30", "sg\t3\t50\t0\t0\t0\t0\t0\t0\t0\t0")
        yield from seconds(0.3)
        states, cook = list(gv("SState")), [round(c, 2) for c in gv("SCook")]
        lying = gv("Sausages")[2]
        say("the room's sausages are shown", gv("ShareLive") and gv("ShareRevText") == "5" and states == [2, 8, 1, 5, 0, 0]
            and cook[:4] == [13.0, 12.0, 0.0, 5.0] and list(gv("SGrill"))[0] == 1 and list(gv("SSpot"))[0] == 2
            and list(gv("SPlate"))[1] == 0 and list(gv("SBites"))[:2] == [0, 1] and math.dist(loc(lying), (lx, ly, lz)) < 0.6
            and abs(math.remainder(lying.get_actor_rotation().yaw - 30, 360)) < 0.6 and gv("PackOpen") and gv("BagOpen")
            and list(gv("BunState")) == [2, 0, 0, 0] and gv("ShareApplied") >= 1,
            states=states, cook=cook, at=loc(lying), buns=list(gv("BunState")))
        report = str(grill.call_method("SausageReport"))
        say("what the room says is no news", str(gv("ShareSent")) == report and report.split("\t")[:4] == ["2", "1", "3", "1"]
            and report.split("\t")[4:7] == ["2,130,0,1,2,0,0,0,0,0", "4,120,1,0,0,0,0,0,0,0", f"7,0,0,0,0,0,{lx},{ly},{lz},30"], report=report)
        if RHI:
            yield from stand(*feet, lying.get_actor_location())
            picture(game, "sausage-laid-by-web")
        # we take the one the web laid on the worktop: the report says it is in our hand
        yield from stand(*feet, lying.get_actor_location())
        yield from press()
        grill.call_method("ShareSausages")
        yield
        command = str(gv("ShareCommand")).split("\t")
        say("our take of the sausage is told", command[:3] == ["shared", "sg", "5"] and "1,0,0,0,0,0,0,0,0,0" in command[7:]
            and not any(c.startswith("7,") for c in command[7:]), command=command)
        # the room eats everything up and the pack is empty: the one in our hand takes the hand's row, the rest are gone
        yield from sausages("sg-rev\t6\t0\t1\t3\t1", "sg\t1\t0\t1\t0\t0\t0\t0\t0\t0\t0")
        states = list(gv("SState"))
        say("the room's word: one bitten in our hand, the rest eaten", states.count(4) == 5 and states.count(1) == 1
            and list(gv("SBites"))[states.index(1)] == 1, states=states)
        yield from press()  # (put it down: the hand is free again)
        yield from sausages()
        say("offline the sausages stay", not gv("ShareLive") and list(gv("SState")).count(4) == 5 and gv("ShareRevText") == "6")
        # 9. #2341: the hot-dog buns (`bn` rows on the sausages' rev): a hot dog (bitten once) lying on the worktop where the web
        # laid it and a plain bun on the first plate; the bag keeps two; our take of the hot dog is told; the room eats them up
        bx, by, bz = round(spots[1].x), round(spots[1].y), round(spots[1].z + 1)  # (the board lies on spots[0])
        yield from sausages("sg-rev\t7\t-1\t0\t2\t1", f"bn\t7\t130\t1\t0\t{bx}\t{by}\t{bz}\t30", "bn\t4\t0\t0\t0\t0\t0\t0\t0")
        yield from seconds(0.3)
        bstate, inside, sstate, cook = list(gv("BunState")), list(gv("BunSausage")), list(gv("SState")), list(gv("SCook"))
        dog, plain = gv("Buns")[0], gv("Buns")[1]
        plate0 = u.GameplayStatics.get_all_actors_with_tag(game, list(gv("PlateTags"))[0])[0].get_attach_parent_actor()
        say("the room's hot dog and bun are shown", gv("ShareRevText") == "7" and bstate == [1, 1, 0, 0] and inside[0] >= 0
            and inside[1] == -1 and sstate[inside[0]] == 3 and round(cook[inside[0]], 2) == 13.0 and sstate.count(3) == 1
            and list(gv("BunBites"))[:2] == [1, 0] and list(gv("BunPlate"))[:2] == [-1, 0] and math.dist(loc(dog), (bx, by, bz)) < 0.6
            and abs(math.remainder(dog.get_actor_rotation().yaw - 30, 360)) < 0.6 and math.dist(loc(plain), loc(plate0)) < 3,
            buns=bstate, inside=inside, sausages=sstate, at=loc(dog), plain=loc(plain), plate=loc(plate0))
        report = str(grill.call_method("SausageReport"))
        say("what the room says of the buns is no news", str(gv("ShareSent")) == report
            and report.split("\t")[4:] == [f"b,7,130,1,0,{bx},{by},{bz},30", "b,4,0,0,0,0,0,0,0"], report=report)
        if RHI:
            yield from stand(*feet, dog.get_actor_location())
            picture(game, "hotdog-laid-by-web")
        # we take the hot dog: the report says it is in our hand, the sausage still in it
        yield from stand(*feet, dog.get_actor_location())
        yield from press()
        grill.call_method("ShareSausages")
        yield
        command = str(gv("ShareCommand")).split("\t")
        say("our take of the hot dog is told", command[:3] == ["shared", "sg", "7"] and "b,1,130,1,0,0,0,0,0" in command[7:]
            and "b,4,0,0,0,0,0,0,0" in command[7:], command=command)
        # the room eats both up: none out of the bag, no sausage in a bun
        yield from sausages("sg-rev\t8\t-1\t0\t2\t1")
        bstate, sstate = list(gv("BunState")), list(gv("SState"))
        say("the room's word: the buns are eaten", bstate.count(1) == 0 and bstate.count(0) == 2 and 3 not in sstate, buns=bstate, sausages=sstate)
        # #2341: the web laid a bun (bitten once) on the cutting board's spot 3 (`bn` w 8): it lies there, on the board on the
        # worktop; the report says so; we take it, told as in our hand; the room eats it up
        yield from press()  # (the eaten hot dog's bun out of the hand: the hand is not driven from the room)
        rows.append("th\tz1\t20\thome\t0\t0")  # (the web sends the bread bag home: it lay on the board since step 6)
        yield from step(*rows)
        yield from sausages("sg-rev\t9\t-1\t0\t2\t1", "bn\t8\t0\t1\t3\t0\t0\t0\t0")
        yield from seconds(0.3)
        board = actor["z0"]
        want = board.get_actor_transform().transform_location(list(gv("BoardSpots"))[3])
        bun = gv("Buns")[0]
        say("the room's bun lies on the board", list(gv("BunState"))[0] == 1 and list(gv("BunBoard"))[0] == 3
            and list(gv("BunBites"))[0] == 1 and math.dist(loc(bun), (want.x, want.y, want.z)) < 0.6, at=loc(bun), want=[want.x, want.y, want.z],
            board=list(gv("BunBoard")))
        report = str(grill.call_method("SausageReport"))
        say("what the room says of the bun on the board is no news", str(gv("ShareSent")) == report
            and report.split("\t")[4:] == ["b,8,0,1,3,0,0,0,0"], report=report)
        if RHI:
            yield from stand(*feet, bun.get_actor_location())
            picture(game, "bun-on-board-by-web")
        yield from stand(*feet, bun.get_actor_location())
        yield from press()
        grill.call_method("ShareSausages")
        yield
        command = str(gv("ShareCommand")).split("\t")
        say("our take of the bun off the board is told", command[:3] == ["shared", "sg", "9"] and command[7:] == ["b,1,0,1,0,0,0,0,0"]
            and list(gv("BunBoard"))[0] == -1, command=command)
        yield from sausages("sg-rev\t10\t-1\t0\t2\t1")
        say("the room's word: the bun is eaten", list(gv("BunState")).count(1) == 0, buns=list(gv("BunState")))
        # 10. #2341: the frozen meals (SharedLife `fm` rows fed to the production BP_LundenFrozenMeals.ApplySharedFrozen): a warm
        # pizza with a bite taken on the first plate, another unwrapped on the worktop, a wrapped pirog beside it; the Billys box
        # empty, two pirogs left in theirs
        meals = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenFrozenMeals.BP_LundenFrozenMeals_C"))
        while not meals.get_editor_property("Loaded") or len(meals.get_editor_property("Boxes")) < 3:
            yield from seconds(0.2)
        u.SystemLibrary.clear_timer(meals, "SyncSharedFrozen")  # this script is the room now
        mv = lambda name: meals.get_editor_property(name)  # noqa: E731

        def frozen(*lines):
            meals.call_method("ApplySharedFrozen", ("\n".join([HEADER, "things\t1", *lines]),))
            yield

        if hand.get_editor_property("Held") != -1:  # (the hot dog the room ate up: put down what is left in the hand)
            yield from stand(*feet, spots[1])
            yield from press()
        lying = []
        for dx, dy in ((14, 0), (-14, 0), (0, 14), (0, -14), (14, 14), (-14, -14)):
            p = down(spots[1].x + dx, spots[1].y + dy, 93)
            if p and abs(p.z - 93) < 3 and all(math.dist((p.x, p.y), q[:2]) > 12 for q in lying):
                lying.append((round(p.x), round(p.y), round(p.z + 1)))
        lying = (lying + [(round(spots[1].x), round(spots[1].y), round(spots[1].z + 1))] * 2)[:2]
        (zx, zy, zz), (rx, ry, rz) = lying
        yield from frozen("fm-rev\t5\t0\t2\t5", "fm\t0\t4\t1\t30\t1\t0\t0\t0\t0\t0", f"fm\t0\t7\t1\t30\t0\t0\t{zx}\t{zy}\t{zz}\t-20",
                          f"fm\t1\t7\t0\t0\t0\t0\t{rx}\t{ry}\t{rz}\t30", f"fm\t4\t7\t1\t0\t1\t0\t{rx}\t{ry}\t{rz}\t0")
        yield from seconds(0.3)
        mstate = list(mv("PState"))
        pieces = mv("Pieces")
        # (the cones are pieces 7 … 12, vanilla, strawberry, chocolate in turn: the room's chocolate cone is piece 9, the rest
        # of the cones are the five in the box)
        say("the room's frozen meals are shown", mv("ShareLive") and mv("ShareRevText") == "5"
            and mstate[:13] == [2, 1, 3, 1, 3, 0, 0, 0, 0, 1, 0, 0, 0] and list(mv("POpen"))[9] == 1 and list(mv("PBites"))[9] == 1
            and math.dist(loc(pieces[9]), (rx, ry, rz)) < 0.6
            and list(mv("POpen"))[:4] == [1, 1, 0, 0] and [round(h) for h in mv("PHeat")][:4] == [30, 30, 0, 0]
            and list(mv("PBites"))[:2] == [1, 0] and list(mv("PPlate"))[0] == 0 and math.dist(loc(pieces[1]), (zx, zy, zz)) < 0.6
            and math.dist(loc(pieces[3]), (rx, ry, rz)) < 0.6 and abs(math.remainder(pieces[3].get_actor_rotation().yaw - 30, 360)) < 0.6
            and mv("ShareApplied") >= 1, states=mstate, at=[loc(pieces[1]), loc(pieces[3])])
        report = str(meals.call_method("FrozenReport"))
        say("what the room says of the frozen meals is no news", str(mv("ShareSent")) == report and report.split("\t") == [
            "0", "2", "5", "0,4,1,30,1,0,0,0,0,0", f"0,7,1,30,0,0,{zx},{zy},{zz},-20", f"1,7,0,0,0,0,{rx},{ry},{rz},30",
            f"4,7,1,0,1,0,{rx},{ry},{rz},0"], report=report)
        if RHI:
            yield from stand(*feet, pieces[3].get_actor_location())
            picture(game, "frozen-laid-by-web")
        # we take the pirog: the report says it is in our hand
        yield from stand(*feet, pieces[3].get_actor_location())
        yield from press()
        meals.call_method("ShareFrozen")
        yield
        command = str(mv("ShareCommand")).split("\t")
        say("our take of the pirog is told", command[:6] == ["shared", "fm", "5", "0", "2", "5"] and "1,1,0,0,0,0,0,0,0,0" in command[6:]
            and not any(c.startswith("1,7,") for c in command[6:]) and f"4,7,1,0,1,0,{rx},{ry},{rz},0" in command[6:], command=command)
        # the room eats the pizzas and the cone up and puts the pirog, unwrapped, warm and bitten, in our hand; the Gorby's box
        # keeps two, the ice cream box five (the box takes the last free cones: the first cone counts as the eaten one)
        yield from frozen("fm-rev\t6\t0\t2\t5", "fm\t1\t1\t1\t30\t1\t0\t0\t0\t0\t0")
        mstate = list(mv("PState"))
        say("the room's word: the pizzas and the cone eaten, the pirog in our hand unwrapped",
            mstate[:13] == [3, 3, 3, 1, 3, 0, 0, 3, 0, 0, 0, 0, 0]
            and list(mv("POpen"))[3] == 1 and list(mv("PBites"))[3] == 1 and round(list(mv("PHeat"))[3]) == 30, states=mstate)
        yield from frozen()
        say("offline the frozen meals stay", not mv("ShareLive") and list(mv("PState"))[:13] == [3, 3, 3, 1, 3, 0, 0, 3, 0, 0, 0, 0, 0]
            and mv("ShareRevText") == "6")
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_LIFE_SHARE_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_LIFE_SHARE_TEST failed: " + "; ".join(problems))
        u.log(f"LUNDEN_LIFE_SHARE_TEST_OK {len(result['steps'])}/{len(result['steps'])}")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
