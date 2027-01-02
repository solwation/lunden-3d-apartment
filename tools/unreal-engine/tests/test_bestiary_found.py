"""#2667: Djurbok's Hittad (found) and its counted actions from the animals' real interactions, in D3D12 PIE on the
normal map: src/bestiarystore.js record(id, action) as discoverCreature calls it on a fresh pat.

Every pat is the real E press (Input.+key E) aimed at the animal (BPC_LundenHand.TryUse -> pony_hand.py / cat_hand.py):
1. Zoey in the paddock: one pat makes `pony:Zoey` seen and found with one pat; a second E during the pat (it renews the
   pat, the web counts nothing) changes nothing; a fresh pat after it counts a second; the card stays one row.
2. The indoor cat behind a real door (#2655's draw pinned as test_cat_carry.py does, #3183: as a kitten): one pat finds
   its breed/coat kitten card;
   #2975: a second E takes it up and a click hugs it, counted once as the card's 'hug'.
3. The book shows both tiles as Hittad and counts them, and their cards list the actions (the cat's with Kramar: 1).
4. PIE started again (a restart): the same collection from the profile's save, nothing counted twice.
5. A second profile (the ordinary player selector): its own book without a found card; profile A's save is unchanged.
Saves are isolated (save_isolation.py). Copy to Content/Python and run Editor.Python.Lunden.test_bestiary_found with
-d3d12 -RenderOffScreen.
"""
import json
import math
from pathlib import Path
import sys
import time
import uuid

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import bestiary_page  # noqa: E402
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402
from build_bestiary import watch_rows  # noqa: E402

OUT = PROJECT / "Saved/BestiaryFound2667"
MAP = "/Game/Lunden/Maps/L_Lunden"
MENU = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
WIDGET = "/Game/Lunden/Bestiary/WBP_LundenBestiary.WBP_LundenBestiary_C"
BOOK = "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
VISIBLE = u.SlateVisibility.VISIBLE
PONY = "pony:Zoey"
FIGURES = (("santa:l1007", "figure:santa"), ("car:olof-driver", "figure:olof"))  # #3183

u.AutomationScheduler.set_latent_command_timeout(900)


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def wait_for(predicate, seconds, what):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out waiting for {what}")


def advance(world, seconds):
    until = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from wait_for(lambda: u.GameplayStatics.get_time_seconds(world) >= until, seconds + 30, "PIE ticks")


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def xyz(p):
    return [round(p.x, 1), round(p.y, 1), round(p.z, 1)]


def button(widget, key):
    clicked = widget.get_editor_property(key).get_editor_property("on_clicked")
    need(clicked.is_bound(), f"No native handler on {key}")
    clicked.broadcast()


def active_call(name, *args):
    context = EDITOR.get_game_world() or EDITOR.get_editor_world()
    return u.get_default_object(u.load_class(None, SAVE)).call_method(name, (*args, context))


def collection(saved):
    """The book's rows as the web's: seen ids, found ids and each counted action."""
    if not saved:
        return {"seen": [], "found": [], "actions": {}}
    keys = [str(k) for k in saved.get_editor_property("ActionKeys")]
    counts = list(saved.get_editor_property("ActionCounts"))
    need(len(keys) == len(counts), f"ActionKeys and ActionCounts differ in length: {keys} {counts}")
    return {"seen": [str(i) for i in saved.get_editor_property("SeenIds")],
            "found": [str(i) for i in saved.get_editor_property("FoundIds")], "actions": dict(zip(keys, counts))}


def live(book):
    return collection(book.get_editor_property("Book"))


def stored(profile):
    return collection(u.GameplayStatics.load_game_from_slot("LundenBestiary-" + uuid.UUID(profile).hex.upper(), 0))


def open_book(world, menu):
    menu.call_method("Open", (False,))
    button(menu, "ExtBestiary")
    cls = u.load_class(None, WIDGET)
    panels = yield from wait_for(
        lambda: [w for w in u.ObjectIterator(cls) if w.get_world() == world and w.is_in_viewport()], 8, "Djurbok")
    need(len(panels) == 1, f"{len(panels)} books open")
    return panels[0]


def card_lines(panel, cards, wanted):
    """{card id: its page's "Dina möten" after Första mötet}; leaves the book on all animals."""
    ids, lines = [card["id"] for card in cards], {}
    for ident in wanted:
        panel.call_method("ShowDetail", (ids.index(ident),))
        first, *lines[ident] = bestiary_page.meetings(panel).split("\n")
        need(first.startswith("Första mötet: "), f"{ident}: {first}")
    panel.call_method("ShowView", (0,))
    return lines


def capture(world, pc, name):
    path = OUT / (name + ".png")
    path.unlink(missing_ok=True)
    for _ in range(10):
        yield
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
    yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, 15, name)
    return viewport_capture.verify(path, None)


def show_card(panel, cards, ident):
    n = [card["id"] for card in cards].index(ident)
    target = panel.get_editor_property(f"CardNameBox{n}")
    scroll = target
    while scroll and not isinstance(scroll, u.ScrollBox):
        scroll = scroll.get_parent()
    need(scroll, "The cards are not in a scroll box")
    scroll.scroll_widget_into_view(target, False)


def start(world_hint=None):
    LEVELS.editor_request_begin_play()
    world = yield from wait_for(lambda: EDITOR.get_game_world() if EDITOR.get_game_world() != world_hint else None, 60,
                                "the composed Lunden game")
    pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(world, 0), 30, "the ordinary player")
    pc = yield from wait_for(lambda: pawn.get_controller(), 10, "the player controller")
    menu = yield from wait_for(lambda: pc.get_component_by_class(u.load_class(None, MENU)).get_editor_property("Menu"),
                               15, "the start menu")
    book = pc.get_component_by_class(u.load_class(None, BOOK))
    need(book, "The player has no BPC_LundenBestiary")
    yield from wait_for(lambda: book.get_editor_property("Book"), 15, "the profile's open book")
    u.SystemLibrary.execute_console_command(world, "DisableAllScreenMessages", pc)
    return world, pawn, pc, menu, book


def stop():
    LEVELS.editor_request_end_play()
    yield from wait_for(lambda: EDITOR.get_game_world() is None, 60, "PIE to end")


@u.AutomationScheduler.add_latent_command
def run():
    need("-d3d12" in u.SystemLibrary.get_command_line().lower(), "Run with D3D12 (the shots)")
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["interaction"]["bestiary"]
    watch = watch_rows(measurements, spec)
    shown = {row[1] for row in watch}
    cards = [card for card in spec["cards"] if card["id"] in shown]
    paddock = measurements["site"]["paddockPonies"]
    pat, rows = paddock["pet"], {row["name"]: row for row in paddock["ponies"]}
    feed = paddock["feed"]
    cats = measurements["interaction"]["indoorCats"]
    doors = {d["id"]: (i, d) for i, d in enumerate(cats["doors"])}
    scenes = json.loads((TOOLS / "tests/indoor-cats-scenes.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    authored = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky = one(authored, "lunden:sky")
    need(sky, "The sky is missing from the normal map")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    isolation = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "cards": len(cards), "source": measurements["sourceCommit"],
              "checks": {}}

    def check(name, ok, detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        u.log(f"LUNDEN_BESTIARY_FOUND {name} {json.dumps(result['checks'][name], ensure_ascii=False)}")
        if not ok:
            raise RuntimeError(f"{name}: {detail}")

    try:
        world, pawn, pc, menu, book = yield from start()
        profile_a = active_call("GetPlayerId")
        camera = pc.player_camera_manager
        check("empty-at-start", not live(book)["found"], live(book))

        def press(key="E"):
            u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
            yield
            u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
            yield from advance(world, .1)

        def click(counted):
            """#3261: a click held for one frame of game time, as a real click is, pressed again (at most three times) while
            `counted()` has not seen it. A console Input.+key let go in the tick it was pressed (press()'s single yield
            can end within the same frame) never reached the controller's LeftMouseButton (UsePrimaryClick); the
            tests/pie_input.py press_counted pattern of #3214. Held < the hug's cooldown, so one click never hugs twice."""
            for attempt in range(3):
                u.SystemLibrary.execute_console_command(world, "Input.+key LeftMouseButton 1", pc)
                yield from advance(world, .04)
                u.SystemLibrary.execute_console_command(world, "Input.-key LeftMouseButton", pc)
                yield from advance(world, .1)
                if counted():
                    return attempt + 1
            return 3

        def aim(target):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))

        def trace(a, b, ignore):
            hit = u.SystemLibrary.line_trace_single(world, a, b, u.TraceTypeQuery.ECC_VISIBILITY, False, ignore,
                                                    u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            parts = hit.to_tuple() if hit else None
            return parts if parts and parts[0] else None

        # 1. Zoey: the paddock streams in round the player.
        first = rows["Zoey"]["frames"][0]["cm"]
        pawn.set_actor_location(u.Vector(first[0], first[1] - 1500, first[2] + 200), False, True)
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        patrol = yield from wait_for(lambda: (p := one(world, "paddock-pony-patrol:Zoey")) and p.get_editor_property("Hay")
                                     and hand.get_editor_property("HomeReady") and p, 90, "the paddock streaming in")
        other = one(world, "paddock-pony-patrol:Princess")
        for each in (patrol, other):  # the local cursor (as test_paddock_petting.py)
            each.set_editor_property("ClockDriven", False)
            each.set_editor_property("Curiosity", False)  # #2950: the pats are checked on the baked day
        other.set_editor_property("Rate", 0.0)
        pony = patrol.get_editor_property("Bird")
        frames = rows["Zoey"]["frames"]
        shelter = feed["slots"][0]["cm"]
        walk = next(i for i in range(10, len(frames) - 20) if all(f["gait"] == "walk" for f in frames[i:i + 20])
                    and math.hypot(frames[i]["cm"][0] - shelter[0], frames[i]["cm"][1] - shelter[1]) > 1500)
        patrol.set_editor_property("Cursor", float(walk))
        yield from advance(world, .5)

        def nose():
            yaw = math.radians(pony.get_actor_rotation().yaw + 90)
            return u.Vector(math.cos(yaw), math.sin(yaw), 0)

        def pick_centre():
            return pony.get_actor_location() + nose() * pat["pickAheadCm"] + u.Vector(0, 0, pat["pickLiftCm"])

        def stand_beside(distance=165):
            at, n = pony.get_actor_location(), nose()
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            for turn in (0, 30, -30, 60, -60, 120, -120, 180):
                a = math.atan2(n.x, -n.y) + math.radians(turn)
                x, y = at.x + distance * math.cos(a), at.y + distance * math.sin(a)
                ground = trace(u.Vector(x, y, at.z + 300), u.Vector(x, y, at.z - 300), [pawn, patrol, other])
                z = ground[5].z if ground else at.z
                seen = trace(u.Vector(x, y, z + 160), pick_centre(), [pawn])
                if abs(z - at.z) < 60 and seen and seen[9] == patrol:
                    pawn.set_actor_location(u.Vector(x, y, z + half + 3), False, True)
                    pawn.character_movement.stop_movement_immediately()
                    return
            raise RuntimeError(f"No clear place beside Zoey at {xyz(at)}")

        def pet_pony():
            stand_beside()
            yield from advance(world, .2)
            aim(pick_centre())
            yield from advance(world, .05)
            yield from press()

        def settle():
            """Two observe ticks: the book reads the interaction's counter on its own timer."""
            yield from advance(world, 2 * spec["observeSeconds"] + .2)

        yield from pet_pony()
        check("pony-pat", patrol.get_editor_property("Pets") == 1, {"pets": patrol.get_editor_property("Pets"),
                                                                     "id": patrol.get_editor_property("DiscoveryId")})
        clock = u.GameplayStatics.get_time_seconds(world)
        yield from wait_for(lambda: PONY in live(book)["found"], 6, "Zoey to be found")
        after = round(u.GameplayStatics.get_time_seconds(world) - clock, 2)
        row = live(book)
        check("pony-found", PONY in row["seen"] and row["actions"].get(PONY + "|pet") == 1,
              {"afterSeconds": after, "row": row})

        # A second E while she is still petted renews the pat; the web neither counts nor finds it again. #3204: pressed
        # before the shot, which can take longer than the pat (pet.seconds 2.6 s of game time) on a slow frame rate.
        left = patrol.get_editor_property("PetT")
        need(left > 0.3, f"Zoey's pat ran out before the renewing E ({left:.2f} s left)")
        aim(pick_centre())
        yield from press()
        renewed = patrol.get_editor_property("Pets")
        result["viewPonyPat"] = yield from capture(world, pc, "pony-pat")
        yield from settle()
        row = live(book)
        check("pat-renewed-not-counted", renewed == 1 and patrol.get_editor_property("Pets") == 1 and row["actions"].get(PONY + "|pet") == 1
              and row["found"].count(PONY) == 1 and row["seen"].count(PONY) == 1, {"row": row})

        # A fresh pat once she walks on counts again; the card is still one row.
        yield from wait_for(lambda: patrol.get_editor_property("PetT") <= 0 and not patrol.get_editor_property("Returning"),
                            40, "Zoey to walk on")
        yield from advance(world, .5)
        yield from pet_pony()
        yield from settle()
        row = live(book)
        check("second-pat-counted", patrol.get_editor_property("Pets") == 2 and row["actions"].get(PONY + "|pet") == 2
              and row["found"].count(PONY) == 1, {"row": row})

        # 2. The indoor cat on the floor behind a real door.
        cat, = u.GameplayStatics.get_all_actors_with_tag(world, "indoor-cat")
        figures = cat.get_editor_property("FigureActors")
        scene = next(s for s in scenes["scenes"] if s["set"] == 0)
        _, door = doors[scene["door"]]
        leaf, = u.GameplayStatics.get_all_actors_with_tag(world, "interact:" + scene["door"])
        sign = 1 if scene["side"] == 0 else -1
        c, n = door["centreCm"], door["normal"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def stand(at):
            pawn.set_actor_location(u.Vector(at.x, at.y, at.z + half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()

        leaf.call_method("CloseDoor")
        yield from advance(world, .2)
        door_at = u.Vector(c[0] + n[0] * 90 * sign, c[1] + n[1] * 90 * sign, c[2])
        stand(door_at)
        yield from advance(world, .3)
        kitten = cats["kittenOf"][scene["figure"]]  # #3183: the scene's breed and coat as a kitten, its own card
        cat.set_editor_properties({"ForceRoll": 0.0, "ForceSet": 0, "ForceSpot": scene["spot"], "ForceFigure": kitten, "Pounce": 0.0})
        leaf.call_method("OpenDoor")
        yield from advance(world, .4)
        check("cat-shown", cat.get_editor_property("Visible") and cat.get_editor_property("Figure") == kitten
              and cat.get_editor_property("IsKitten"), {})
        cat.set_editor_properties({"ForceRoll": -1.0, "ForceSet": -1, "ForceSpot": -1, "ForceFigure": -1, "IgnoredSeconds": 600.0})
        model = figures[kitten]
        tags = [str(t) for t in model.tags]
        cat_id = "cat:{}:{}:{}".format(tags[1].split(":", 1)[1], tags[2].split(":", 1)[1], tags[3].split(":", 1)[1])
        need(cat_id.endswith(":kitten"), f"The kitten model must carry its age tag: {tags}")
        need(cat_id in shown, f"The indoor cat's card {cat_id} is not in the book")
        at = model.get_actor_location()
        towards = u.Vector(door_at.x - at.x, door_at.y - at.y, 0)
        gap = max(towards.length(), 1.0)
        stand(u.Vector(at.x + towards.x / gap * min(110.0, gap), at.y + towards.y / gap * min(110.0, gap), door_at.z))
        yield from advance(world, .3)
        aim(at + u.Vector(0, 0, 18))
        yield from advance(world, .2)
        yield from press()
        check("cat-pat", cat.get_editor_property("Pets") == 1, {"pets": cat.get_editor_property("Pets"), "card": cat_id})
        yield from wait_for(lambda: cat_id in live(book)["found"], 6, "the indoor cat to be found")
        result["viewCatPat"] = yield from capture(world, pc, "cat-pat")
        row = live(book)
        check("cat-found", row["actions"].get(cat_id + "|pet") == 1 and cat_id in row["seen"], {"row": row})

        # #2975: a second E takes it up; a click hugs it (cat_care.py Hug) and the card counts one 'hug'.
        yield from press()
        check("cat-carried", cat.get_editor_property("Carried"), {})
        clicks = yield from click(lambda: cat.get_editor_property("Hugs") > 0)
        check("cat-hug", cat.get_editor_property("Hugs") == 1, {"hugs": cat.get_editor_property("Hugs"), "clicks": clicks})
        yield from wait_for(lambda: live(book)["actions"].get(cat_id + "|hug"), 6, "the hug to be counted")
        result["viewCatHug"] = yield from capture(world, pc, "cat-hug")
        yield from settle()
        row = live(book)
        check("cat-hug-counted", row["actions"].get(cat_id + "|hug") == 1 and row["actions"].get(cat_id + "|pet") == 1
              and row["found"].count(cat_id) == 1, {"row": row})

        # #3183: the figures. A greeting of Santa or of Olof (their Blueprints' Greet, as E calls it; test_santa.py and
        # test_olof.py press the real key) counts one 'greet' and finds the card.
        for tag, figure_id in FIGURES:
            figure = yield from wait_for(lambda: one(world, tag), 20, tag)
            figure.call_method("Greet")
            yield from wait_for(lambda: figure_id in live(book)["found"], 6, figure_id + " to be found")
            row = live(book)
            check(f"greet-{figure_id}", row["actions"].get(figure_id + "|greet") == 1 and figure_id in row["seen"]
                  and figure_id in shown, {"row": row})

        # 3. The book and the save.
        saved_a = stored(profile_a)
        check("saved-at-once", saved_a == live(book), {"saved": saved_a})
        panel = yield from open_book(world, menu)
        state = bestiary_page.state(panel, cards)
        seen = sum(1 for r in state["cards"].values() if r["seen"])
        met = card_lines(panel, cards, (PONY, cat_id, *(i for _, i in FIGURES)))
        check("book-shows-found", state["cards"][PONY]["state"] == "Hittad" and met[PONY] == ["Hittad: 2", "Klappningar: 2"]
              and state["cards"][cat_id]["state"] == "Hittad" and met[cat_id] == ["Hittad: 2", "Klappningar: 1", "Kramar: 1"]
              and all(state["cards"][i]["state"] == "Hittad" and met[i] == ["Hittad: 1", "Hälsningar: 1"] for _, i in FIGURES)
              and (state["seen"], state["found"]) == (seen, 4)
              and all(r["state"] == "Sedd" for i, r in state["cards"].items() if r["seen"] and i not in (PONY, cat_id, *dict((v, k) for k, v in FIGURES))),
              {"seen": state["seen"], "found": state["found"], "meetings": met})
        show_card(panel, cards, PONY)
        result["viewBookA"] = yield from capture(world, pc, "profile-a-found")
        show_card(panel, cards, cat_id)
        result["viewBookACat"] = yield from capture(world, pc, "profile-a-found-cat")
        show_card(panel, cards, FIGURES[1][1])
        result["viewBookFigures"] = yield from capture(world, pc, "profile-a-found-figures")
        button(panel, "CloseButton")
        yield from stop()

        # 4. A restart: the same profile's book from its save; the new world's counters start again without counting.
        world, pawn, pc, menu, book = yield from start(world)
        check("restart-same-profile", active_call("GetPlayerId") == profile_a, {})
        yield from advance(world, 3 * spec["observeSeconds"])
        check("restart-keeps-collection", live(book) == saved_a and stored(profile_a) == saved_a, {"live": live(book)})
        panel = yield from open_book(world, menu)
        state = bestiary_page.state(panel, cards)
        met = card_lines(panel, cards, (PONY, cat_id, *(i for _, i in FIGURES)))
        check("restart-book", state["cards"][PONY]["state"] == "Hittad" and met[PONY] == ["Hittad: 2", "Klappningar: 2"]
              and state["cards"][cat_id]["state"] == "Hittad" and met[cat_id] == ["Hittad: 2", "Klappningar: 1", "Kramar: 1"]
              and all(state["cards"][i]["state"] == "Hittad" and met[i] == ["Hittad: 1", "Hälsningar: 1"] for _, i in FIGURES), {"seen": state["seen"], "found": state["found"], "meetings": met})
        show_card(panel, cards, PONY)
        result["viewRestart"] = yield from capture(world, pc, "restart-found")
        button(panel, "CloseButton")

        # 5. Profile B: its own collection.
        profile_b = active_call("CreatePlayer", "Djurbok hittad B")
        button(menu, "ExtPlayers")
        selector_class = u.load_class(None, "/Game/Lunden/Save/WBP_LundenPlayers.WBP_LundenPlayers_C")
        selectors = yield from wait_for(lambda: [w for w in u.ObjectIterator(selector_class)
                                                  if w.get_world() == world and w.is_in_viewport()], 8, "the player selector")
        button(selectors[0], "BtnPick1")
        replaced = yield from wait_for(lambda: EDITOR.get_game_world() if EDITOR.get_game_world() != world else None,
                                       40, "the real profile change")
        new_pc = yield from wait_for(lambda: u.GameplayStatics.get_player_controller(replaced, 0), 20, "player B")
        new_menu = yield from wait_for(lambda: new_pc.get_component_by_class(u.load_class(None, MENU)).get_editor_property("Menu"),
                                       10, "B's menu")
        check("profile-b-active", active_call("GetPlayerId") == profile_b, {})
        new_book = new_pc.get_component_by_class(u.load_class(None, BOOK))
        yield from wait_for(lambda: new_book.get_editor_property("Book"), 15, "B's book")
        panel = yield from open_book(replaced, new_menu)
        state_b = bestiary_page.state(panel, cards)
        check("profile-b-own", not live(new_book)["found"] and not state_b["cards"][PONY]["seen"]
              and not state_b["cards"][cat_id]["seen"] and state_b["found"] == 0
              and stored(profile_a) == saved_a, {"seen": state_b["seen"], "b": live(new_book)})
        show_card(panel, cards, PONY)
        result["viewBookB"] = yield from capture(replaced, new_pc, "profile-b-book")
        result["profiles"] = {"a": profile_a, "b": profile_b, "savedA": saved_a}
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_BESTIARY_FOUND_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
