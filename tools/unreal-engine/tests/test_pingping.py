"""#3348: hugging Pingping on L_Lunden (BPC_LundenPingping / BP_LundenPingpingHearts, build_pingping.py; src/pingping.js,
main.js pingping.onHug), with Pingping taken into the production hand and hugged with the real right mouse button.

1. Pingping is the export's carry item furn_pingping, at home between the pillows; nothing is shown while the hand is
   empty and the right mouse button hugs nothing.
2. Into the hand: the plush sound (onTake), the prompt "Högerklick: krama", both arms round him (hand mode 8).
3. The right mouse button hugs him: `pingpingHugs` +1, a squeak, the hearts rise; half way he is pulled in, flatter
   front to back and wider; after the hug he is back at his held place and size.
4. A press within the cooldown hugs nothing; after it the next press hugs again (+1).
5. Put down: the plush sound, his own size, no prompt, the right mouse button hugs nothing.
#3383: the first hug finds his Djurbok card (figure:pingping, 'hug' counted per hug); while he is held the shared room's
frame row says 'plush' (held_kinds.py), so other players see a soft toy in both arms; aimed at the big bed's soft top
or the sofa's, FindSpot takes the soft top for him but not for a hard thing (the secretary's owl), and E puts him down
on the bed.

Copy to Content/Python and run with run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_pingping.
Pictures (shot showui) and pingping-report.json go to Saved/Pingping3348. The save profile is temporary.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

CONTRACT = json.loads((TOOLS / "pingping-contract.json").read_text(encoding="utf-8"))
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
BOOK = "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"  # #3383
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"  # #3383
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
HARD_TOPS = len(MEASUREMENTS["interaction"]["carry"]["surfaces"])
SOFT_TOPS = MEASUREMENTS["interaction"]["indoorCats"]["carry"]["soft"]
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Pingping3348"
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
        raise RuntimeError("Compose L_Lunden first")
    isolated = save_isolation.isolate()
    state, report = {}, {"checks": [], "pictures": [], "samples": {}}
    deadline = time.monotonic() + 420
    OUT.mkdir(parents=True, exist_ok=True)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The Pingping test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end, frames = u.GameplayStatics.get_time_seconds(game) + duration, 0
        while u.GameplayStatics.get_time_seconds(game) < end or frames < 4:
            frames += 1
            yield from wait()

    def check(label, ok, **details):
        report["checks"].append({"label": label, "ok": bool(ok), **{k: str(v) for k, v in details.items()}})
        if not ok:
            raise RuntimeError(f"{label}: {details}")
        u.log("LUNDEN_PINGPING_CHECK " + label)

    def cv(name):
        return state["comp"].get_editor_property(name)

    def book():
        saved = state["book"].get_editor_property("Book")
        if not saved:
            return {"seen": [], "found": [], "actions": {}}
        keys = [str(k) for k in saved.get_editor_property("ActionKeys")]
        return {"seen": [str(i) for i in saved.get_editor_property("SeenIds")], "found": [str(i) for i in saved.get_editor_property("FoundIds")],
                "actions": dict(zip(keys, list(saved.get_editor_property("ActionCounts"))))}

    def wire():
        f = state["network"].call_method("LocalFrame").split("\n")
        return f[14] if len(f) > 14 else None

    def counters():
        saved = state["stats"].call_method("LoadStats")
        return {str(k): int(v) for k, v in saved.get_editor_property("Counters").items()}

    def in_view(actor):
        """The actor's place in the camera's frame (cm: X ahead, Y right, Z up)."""
        cam = state["pc"].player_camera_manager
        return cam.get_actor_transform().inverse_transform_location(actor.get_actor_location())

    def press(name, after=0.0):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
        yield
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        if after:
            yield from seconds(after)

    def picture(name):
        if not RHI:
            return
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(state["game"], f'shot showui filename="{target.as_posix()}" -nosuffix', state["pc"])
        while not (target.is_file() and target.stat().st_size > 32):
            yield from wait()
        viewport_capture.verify(target, None)
        cam = state["pc"].player_camera_manager
        loc, rot = cam.get_camera_location(), cam.get_camera_rotation()
        report["pictures"].append({"name": name, "file": str(target), "camera": {"location": [loc.x, loc.y, loc.z],
                                   "rotation": [rot.pitch, rot.yaw, rot.roll]}})

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                comps = pawn.get_components_by_class(u.ActorComponent)
                hands = [c for c in comps if c.get_class().get_name() == "BPC_LundenHand_C"]
                pings = [c for c in comps if c.get_class().get_name() == "BPC_LundenPingping_C"]
                if hands and pings and pings[0].get_editor_property("Ready"):
                    break
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pc, comp=pings[0],
                     stats=pc.get_component_by_class(u.load_class(None, STATS)),
                     book=pc.get_component_by_class(u.load_class(None, BOOK)),
                     network=pawn.get_component_by_class(u.load_class(None, NETWORK)))
        hand = hands[0]
        yield from seconds(1.0)
        sky = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if sky:
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                          "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            sky[0].call_method("UpdateSky")
        before = counters()

        # 1. at home, nothing while the hand is empty
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        check("furn_pingping is a carry item, after #3352's owl and cactus", CONTRACT["id"] in tags
              and "furn_secretary_owl" in tags and "furn_secretary_cactus" in tags, items=len(tags))
        found = u.GameplayStatics.get_all_actors_with_tag(game, CONTRACT["id"])
        check("Pingping is in the level", len(found) >= 1, found=len(found))
        ping = found[0]
        def box_of(thing):
            return next((a for a in thing.get_attached_actors() if isinstance(a, u.TriggerBox)), thing)
        box = box_of(ping)
        home, home_rot, home_scale = ping.get_actor_location(), ping.get_actor_rotation(), ping.get_actor_scale3d()
        report["samples"]["home"] = [home.x, home.y, home.z]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        # a standing place 1.3 m off him with a clear view (the bed's foot end)
        spots = []
        for dx, dy in ((130, 0), (-130, 0), (0, 130), (0, -130)):
            eye = u.Vector(home.x + dx, home.y + dy, home.z + 100)
            hit = u.SystemLibrary.line_trace_single(game, eye, home, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn], u.DrawDebugTrace.NONE, True)
            data = hit.to_tuple() if hit else None
            spots.append((0 if not data or not data[0] or data[9] == ping or (data[9] and data[9].get_attach_parent_actor() == ping) else 1, dx, dy))
        _, dx, dy = sorted(spots)[0]
        pawn.set_actor_location(u.Vector(home.x + dx, home.y + dy, home.z + half + 10), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.6)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), home))
        yield from seconds(0.4)
        yield from picture("home")
        yield from press("RightMouseButton", 0.4)
        check("empty hand: no prompt, the right mouse button hugs nothing", cv("Hugs") == 0 and str(cv("Shown")) == "", hugs=cv("Hugs"))
        card = CONTRACT["card"]["id"]
        b = book()
        check("#3383: not found before a hug", card not in b["found"], found=b["found"])
        empty_wire = wire()

        # 2. into the hand
        plush = cv("Plushes")
        hand.call_method("Take", (tags.index(CONTRACT["id"]), ping, box))
        yield from seconds(0.4)
        mode = hand.get_editor_property("ActiveHandMode")
        check("taken: the plush, the prompt and both arms round him", cv("Plushes") == plush + 1
              and str(cv("Shown")) == CONTRACT["texts"]["prompt"] and mode == 8, plushes=cv("Plushes"), shown=cv("Shown"), mode=mode)
        actor = cv("Actor")
        report["samples"]["actors"] = [[a.get_name(), str(a.get_attach_parent_actor().get_name() if a.get_attach_parent_actor() else None)] for a in found]
        report["samples"]["held_actor"] = actor.get_name() if actor else None
        held_loc, held_scale = in_view(actor), actor.get_actor_scale3d()
        yield from seconds(0.3)
        check("#3383: held, the shared room's frame says plush", wire() == "plush" and empty_wire != "plush", row=wire(), before=empty_wire)
        yield from picture("held")

        # 3. a hug
        yield from press("RightMouseButton")
        yield from seconds(CONTRACT["hug"]["time"] * 0.45)
        mid_loc, mid_scale = in_view(actor), actor.get_actor_scale3d()
        report["samples"]["mid"] = {"location": [mid_loc.x, mid_loc.y, mid_loc.z], "scale": [mid_scale.x, mid_scale.y, mid_scale.z]}
        hearts = cv("Hearts")
        check("the right mouse button hugs him: pulled in and squashed, hearts rise", cv("Hugs") == 1
              and mid_loc.x < held_loc.x - 5 and mid_scale.y < held_scale.y * 0.85 and mid_scale.x > held_scale.x * 1.03
              and hearts is not None and hearts.get_editor_property("HeartsLive"),
              hugs=cv("Hugs"), mid=report["samples"]["mid"], held=[held_loc.x, held_scale.x, held_scale.y])
        b = book()
        check("#3383: the first hug finds his Djurbok card", card in b["found"] and card in b["seen"]
              and b["actions"].get(card + "|" + CONTRACT["card"]["action"]) == 1, found=b["found"], actions=b["actions"])
        yield from picture("hug")
        yield from seconds(CONTRACT["hug"]["time"])
        c = counters()
        end_loc, end_scale = in_view(actor), actor.get_actor_scale3d()
        check("after the hug: back in place, counted once, one squeak", abs(end_loc.x - held_loc.x) < 0.5 and abs(end_scale.y - held_scale.y) < 0.01
              and c.get("pingpingHugs", 0) == before.get("pingpingHugs", 0) + 1 and cv("Squeaks") == 1,
              hugs=c.get("pingpingHugs"), end=[end_loc.x, end_scale.y])

        # 4. the cooldown
        yield from press("RightMouseButton")
        yield from press("RightMouseButton", 0.1)
        check("a press within the cooldown hugs nothing", cv("Hugs") == 2, hugs=cv("Hugs"))
        yield from seconds(CONTRACT["hug"]["cooldown"] + 0.3)
        yield from press("RightMouseButton", CONTRACT["hug"]["time"] + 0.3)
        c = counters()
        check("after the cooldown the next press hugs again", cv("Hugs") == 3 and c.get("pingpingHugs", 0) == before.get("pingpingHugs", 0) + 3,
              hugs=cv("Hugs"), counted=c.get("pingpingHugs"))
        b = book()
        check("#3383: every hug is counted on the card", b["actions"].get(card + "|" + CONTRACT["card"]["action"]) == 3, actions=b["actions"])

        # #3383: the soft tops (the bed's and the sofa's): FindSpot takes them for him, E puts him down on the bed
        top_soft = list(hand.get_editor_property("TopSoft"))
        check("#3383: the hand's soft tops follow its hard ones", len(top_soft) == HARD_TOPS + len(SOFT_TOPS)
              and not any(top_soft[:HARD_TOPS]) and all(top_soft[HARD_TOPS:]), tops=len(top_soft), hard=HARD_TOPS)

        def trace(a, b):
            hit = u.SystemLibrary.line_trace_single(game, a, b, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn], u.DrawDebugTrace.NONE, True)
            return hit.to_tuple() if hit else None

        def aim_at(box):
            centre = u.Vector(*[(a + b) / 2 for a, b in zip(box["min"], box["max"])])
            choices = []
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                reach = ((box["max"][0] - box["min"][0]) / 2 if dx else (box["max"][1] - box["min"][1]) / 2) + 70
                stand = u.Vector(centre.x + dx * reach, centre.y + dy * reach, centre.z + 60)
                down = trace(stand, u.Vector(stand.x, stand.y, stand.z - 200))
                floor = down[4].z if down and down[0] else None  # (Location)
                if floor is None or floor > centre.z - 20:
                    continue
                eye = u.Vector(stand.x, stand.y, floor + 165)
                look = trace(eye, centre)
                choices.append((0 if not look or not look[0] or abs(look[4].z - centre.z) < 30 else 1, reach, stand, floor))
            check("#3383: a standing place beside the soft top", bool(choices), box=box)
            _, _, stand, floor = sorted(choices, key=lambda c: (c[0], c[1]))[0]
            pawn.set_actor_location(u.Vector(stand.x, stand.y, floor + half + 5), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from seconds(0.5)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), centre))
            yield from seconds(0.4)
            hand.call_method("Look")
            hand.call_method("FindSpot")
            return int(hand.get_editor_property("SpotTop"))

        bed = max(range(len(SOFT_TOPS)), key=lambda i: SOFT_TOPS[i]["min"][2])  # (the big bed upstairs; the sofa's two are downstairs)
        sofa = min(range(len(SOFT_TOPS)), key=lambda i: SOFT_TOPS[i]["min"][2])
        top = yield from aim_at(SOFT_TOPS[sofa])
        report["samples"]["sofa_top"] = top
        check("#3383: aimed at the sofa, he goes on its soft top", top >= HARD_TOPS and top_soft[top], top=top)
        top = yield from aim_at(SOFT_TOPS[bed])
        report["samples"]["bed_top"] = top
        check("#3383: aimed at the bed, he goes on its soft top", top == HARD_TOPS + bed, top=top)
        yield from press("E", 0.6)
        lay = actor.get_actor_location()
        box = SOFT_TOPS[bed]
        report["samples"]["on_bed"] = [lay.x, lay.y, lay.z]
        check("#3383: E puts him down on the bed", cv("Plushes") == plush + 2 and box["min"][0] - 1 <= lay.x <= box["max"][0] + 1
              and box["min"][1] - 1 <= lay.y <= box["max"][1] + 1 and -1 <= lay.z - box["min"][2] <= 15 and wire() != "plush",
              at=[lay.x, lay.y, lay.z], top=box, row=wire())
        yield from picture("bed")
        owl = u.GameplayStatics.get_all_actors_with_tag(game, "furn_secretary_owl")
        if owl:
            owl_box, owl_home, owl_rot = box_of(owl[0]), owl[0].get_actor_location(), owl[0].get_actor_rotation()
            hand.call_method("Take", (tags.index("furn_secretary_owl"), owl[0], owl_box))
            yield from seconds(0.3)
            top = yield from aim_at(SOFT_TOPS[bed])
            check("#3383: a hard thing (the owl) never goes on the bed's soft top", top < HARD_TOPS, top=top)
            hand.call_method("Release", (owl_home, owl_rot, True))
            yield from seconds(0.3)
        hand.call_method("Take", (tags.index(CONTRACT["id"]), ping, box_of(ping)))
        yield from seconds(0.4)
        plush = cv("Plushes") - 1  # (taken again: the put-down below counts from here)

        # 5. put down at home
        hand.call_method("Release", (home, home_rot, True))
        yield from seconds(0.4)
        yield from press("RightMouseButton", 0.3)
        scale = actor.get_actor_scale3d()
        check("put down: the plush, his own size, no prompt, no hug", cv("Plushes") == plush + 2 and cv("Hugs") == 3
              and str(cv("Shown")) == "" and abs(scale.x - home_scale.x) < 0.01 and abs(scale.y - home_scale.y) < 0.01,
              plushes=cv("Plushes"), hugs=cv("Hugs"), scale=[scale.x, scale.y])
        report["counters"] = {k: v for k, v in counters().items() if k == "pingpingHugs"}
        u.log("LUNDEN_PINGPING_OK")
    finally:
        (OUT / "pingping-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
