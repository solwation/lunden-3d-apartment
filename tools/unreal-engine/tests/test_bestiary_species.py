"""#2666: the web's species and variant cards in Djurbok, its sight rule (near, in frame, not hidden, not occluded) for
the ported animals, and a separate collection per profile, in D3D12 PIE on the normal map.

A mallard is first hidden, then behind a test wall (traced and blocked), then seen; a pony, a squirrel and a fish are
then looked at. The book shows the seen cards with name and information and the others as ???; a second profile's book
is empty while the first profile's save keeps its collection. Saves are isolated (save_isolation.py).
Copy to Content/Python and run Editor.Python.Lunden.test_bestiary_species with -d3d12 -RenderOffScreen.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation
import viewport_capture
from build_bestiary import watch_rows

OUT = PROJECT / "Saved/Bestiary2666"
MAP = "/Game/Lunden/Maps/L_Lunden"
MENU = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
WIDGET = "/Game/Lunden/Bestiary/WBP_LundenBestiary.WBP_LundenBestiary_C"
BOOK = "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
VISIBLE = u.SlateVisibility.VISIBLE
WALL = "test:2666-wall"
FAR = u.Vector(0, 0, 200000)  # parked high above the site, out of every sight line

u.AutomationScheduler.set_latent_command_timeout(600)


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
    yield from wait_for(lambda: u.GameplayStatics.get_time_seconds(world) >= until, seconds + 20, "PIE ticks")


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def button(widget, key):
    clicked = widget.get_editor_property(key).get_editor_property("on_clicked")
    need(clicked.is_bound(), f"No native handler on {key}")
    clicked.broadcast()


def active_call(name, *args):
    context = EDITOR.get_game_world() or EDITOR.get_editor_world()
    return u.get_default_object(u.load_class(None, SAVE)).call_method(name, (*args, context))


def seen_ids(book):
    saved = book.get_editor_property("Book")
    return [str(i) for i in saved.get_editor_property("SeenIds")] if saved else []


def found_ids(book):
    saved = book.get_editor_property("Book")
    return {"found": [str(i) for i in saved.get_editor_property("FoundIds")],
            "actions": [str(i) for i in saved.get_editor_property("ActionKeys")]} if saved else {}


def saved_ids(profile):
    import uuid
    stored = u.GameplayStatics.load_game_from_slot("LundenBestiary-" + uuid.UUID(profile).hex.upper(), 0)
    return [str(i) for i in stored.get_editor_property("SeenIds")] if stored else []


def capture(world, pc, name):
    path = OUT / (name + ".png")
    path.unlink(missing_ok=True)
    for _ in range(10):
        yield
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
    yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, 15, name)
    return viewport_capture.verify(path, None)


def open_book(world, menu):
    menu.call_method("Open", (False,))
    button(menu, "ExtBestiary")
    cls = u.load_class(None, WIDGET)
    panels = yield from wait_for(
        lambda: [w for w in u.ObjectIterator(cls) if w.get_world() == world and w.is_in_viewport()], 8, "Djurbok")
    need(len(panels) == 1, f"{len(panels)} books open")
    return panels[0]


def text_of(panel, key):
    return str(panel.get_editor_property(key).get_content().get_text())


def book_state(panel, cards):
    """Each card's shown state and text, as the player sees the book."""
    rows = {}
    for n, card in enumerate(cards):
        known = panel.get_editor_property(f"CardNameBox{n}").get_visibility() == VISIBLE
        unknown = panel.get_editor_property(f"CardUnknownBox{n}").get_visibility() == VISIBLE
        need(known != unknown, f"Card {card['id']} shows both or neither name and ???")
        info = panel.get_editor_property(f"CardInfoBox{n}").get_visibility() == VISIBLE
        need(info == known, f"Card {card['id']} shows its information while not seen, or hides it while seen")
        rows[card["id"]] = {"seen": known, "name": text_of(panel, f"CardNameBox{n}")}
    return {"count": text_of(panel, "CountBox"), "cards": rows}


def gameplay():
    LEVELS.editor_request_begin_play()
    world = yield from wait_for(EDITOR.get_game_world, 40, "the composed Lunden game")
    pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(world, 0), 20, "the ordinary player")
    pc = pawn.get_controller()
    ui = pc.get_component_by_class(u.load_class(None, MENU))
    menu = yield from wait_for(lambda: ui.get_editor_property("Menu"), 10, "the start menu")
    book = pc.get_component_by_class(u.load_class(None, BOOK))
    need(book, "The player has no BPC_LundenBestiary")
    yield from wait_for(lambda: book.get_editor_property("Book"), 10, "the profile's open book")
    return world, pawn, pc, menu, book


def pause(book, paused, seconds=.75):
    """Stop or restart the book's own observation timer while the test walks into place."""
    if paused:
        u.SystemLibrary.clear_timer(book, "Observe")
    else:
        u.SystemLibrary.set_timer(book, "Observe", seconds, True)


def stand(pawn, pc, at, eye_offset, aim):
    pawn.set_actor_location(at + eye_offset, False, True)
    pawn.character_movement.stop_movement_immediately()
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), aim))


def find_view(world, pawn, pc, book, actor, aim_cm, reach=650):
    """A place near the animal from which the book's own Visible() sees it (the test pauses the observation meanwhile)."""
    for lift in (160, 320, 60):
        for step in range(12):
            turn = math.radians(step * 30)
            offset = u.Vector(math.cos(turn) * reach, math.sin(turn) * reach, lift)
            point = actor.get_actor_location() + u.Vector(0, 0, aim_cm)
            stand(pawn, pc, actor.get_actor_location(), offset, point)
            yield from advance(world, .08)
            stand(pawn, pc, actor.get_actor_location(), offset, point)
            yield from advance(world, .05)
            visible, traced, eye, _ = book.call_method("Visible", (actor, float(aim_cm)))
            if visible:
                return offset
    raise RuntimeError(f"No clear view of {actor.get_actor_label()} within {reach} cm; first hits {blockers(world, pawn, pc, actor, aim_cm)}")


def blockers(world, pawn, pc, actor, aim_cm):
    """What the book's sight trace hits first, from the last place tried (for the failure message)."""
    eye = pc.player_camera_manager.get_camera_location()
    point = actor.get_actor_location() + u.Vector(0, 0, aim_cm)
    hits, ignore = [], [pawn, actor]
    for _ in range(4):
        hit = u.SystemLibrary.line_trace_single(world, eye, point, u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore,
                                                u.DrawDebugTrace.NONE, True)
        if not hit:
            break
        t = hit.to_tuple()
        other = next((v for v in t if isinstance(v, u.Actor)), None)
        part = next((v for v in t if isinstance(v, u.PrimitiveComponent)), None)
        if not other:
            break
        hits.append({"actor": other.get_actor_label(), "class": other.get_class().get_name(),
                     "tags": [str(x) for x in other.tags][:3], "component": part.get_name() if part else None,
                     "profile": str(part.get_collision_profile_name()) if part else None})
        ignore.append(other)
    return hits


@u.AutomationScheduler.add_latent_command
def run():
    need("-d3d12" in u.SystemLibrary.get_command_line().lower(), "Run with D3D12 (the book's capture and the shots)")
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["interaction"]["bestiary"]
    watch = watch_rows(measurements, spec)
    shown = {row[1] for row in watch}
    cards = [card for card in spec["cards"] if card["id"] in shown]
    aims = {row[0]: row[2] for row in watch}
    OUT.mkdir(parents=True, exist_ok=True)
    authored = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky = one(authored, "lunden:sky")
    need(sky, "The sky is missing from the normal map")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    wall = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.StaticMeshActor, FAR)
    wall.tags = [u.Name(WALL)]
    wall.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    wall.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube.Cube"))
    wall.static_mesh_component.set_collision_profile_name("BlockAll")
    isolation = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "cards": len(cards), "watchedTags": len(watch),
              "source": measurements["sourceCommit"]}
    try:
        world, pawn, pc, menu, book = yield from gameplay()
        profile_a = active_call("GetPlayerId")
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pause(book, True)

        # A mallard: hidden, then behind a wall, then in plain sight.
        duck = yield from wait_for(lambda: one(world, "river-duck:0"), 40, "the streamed mallard 0")
        duck_id = [row[1] for row in watch if row[0] == "river-duck:0"][0]
        same = [one(world, row[0]) for row in watch if row[1] == duck_id and row[0] != "river-duck:0"]
        yield from advance(world, 2.3)
        def candidates():
            return {"watchTags": len(book.get_editor_property("WatchTags")), "actors": len(book.get_editor_property("Actors")),
                    "seen": seen_ids(book), "duckTags": [str(t) for t in duck.tags]}
        result["candidatesByTimer"] = candidates()
        if duck not in list(book.get_editor_property("Actors")):
            book.call_method("Resolve")
            result["candidatesByCall"] = candidates()
            u.log("LUNDEN_BESTIARY_SPECIES_DIAG " + json.dumps(result, ensure_ascii=False))
        need(duck in list(book.get_editor_property("Actors")), f"The mallard is not among the book's candidates: {result}")
        offset = yield from find_view(world, pawn, pc, book, duck, aims["river-duck:0"])
        for other in same:  # the other bird of the same card must not count for this one
            other.set_actor_hidden_in_game(True)
        duck.set_actor_hidden_in_game(True)
        hidden_view = book.call_method("Visible", (duck, float(aims["river-duck:0"])))
        need(not hidden_view[0] and not hidden_view[1], f"A hidden mallard was observable: {hidden_view}")
        pause(book, False, spec["observeSeconds"])
        yield from advance(world, 2.0)
        need(duck_id not in seen_ids(book), "A hidden mallard was recorded")
        duck.set_actor_hidden_in_game(False)

        eye = pc.player_camera_manager.get_camera_location()
        point = duck.get_actor_location() + u.Vector(0, 0, aims["river-duck:0"])
        middle = (eye + point) * .5
        look = u.MathLibrary.find_look_at_rotation(eye, point)
        world_wall = one(world, WALL)
        world_wall.set_actor_location_and_rotation(middle, look, False, True)
        world_wall.set_actor_scale3d(u.Vector(.1, 2.5, 2.5))
        yield from advance(world, .1)
        blocked = book.call_method("Visible", (duck, float(aims["river-duck:0"])))
        need(not blocked[0] and blocked[1], f"The wall did not block the traced sight: {blocked}")
        yield from advance(world, 2.0)
        need(duck_id not in seen_ids(book), "A mallard behind a wall was recorded")
        result["mallard"] = {"id": duck_id, "hidden": list(hidden_view[:2]), "behindWall": list(blocked[:2]),
                             "eyeCm": [eye.x, eye.y, eye.z], "pointCm": [point.x, point.y, point.z]}

        world_wall.set_actor_location(FAR, False, True)
        looked = time.monotonic()
        placed = duck.get_actor_location()
        try:
            # #3119: counted in game time (several observeSeconds ticks), so a slow, hitching PIE frame rate on a shared GPU
            # does not run out the wait before the book's timer has had its turns; the wall clock only stops a hang.
            until = u.GameplayStatics.get_time_seconds(world) + 4
            yield from wait_for(lambda: duck_id in seen_ids(book) or u.GameplayStatics.get_time_seconds(world) > until,
                                40, "the mallard in plain sight to be recorded")
            need(duck_id in seen_ids(book), "Timed out waiting for the mallard in plain sight to be recorded")
        except RuntimeError as error:
            now = book.call_method("Visible", (duck, float(aims["river-duck:0"])))
            moved = duck.get_actor_location()
            raise RuntimeError(f"{error}: visible {list(now[:2])}, candidate {duck in list(book.get_editor_property('Actors'))}, "
                               f"duck moved {[round(moved.x - placed.x), round(moved.y - placed.y), round(moved.z - placed.z)]} cm, "
                               f"eye {list(map(round, [eye.x, eye.y, eye.z]))}, game time {u.GameplayStatics.get_time_seconds(world):.2f}")
        result["mallard"]["seenAfterMs"] = round((time.monotonic() - looked) * 1000)
        for other in same:
            other.set_actor_hidden_in_game(False)
        # The Resolve timer drops a seen card's animals from the candidates.
        yield from advance(world, 2.5)
        need(duck not in list(book.get_editor_property("Actors")) and len(book.get_editor_property("Actors")) > 0,
             "The Resolve timer did not refresh the candidates")
        result["mallard"]["timerDroppedSeen"] = True
        yield from advance(world, .2)
        result["viewMallard"] = yield from capture(world, pc, "mallard-seen")

        # A pony, a squirrel and a fish, each looked at from a clear view.
        result["species"] = {}
        for tag, wait in (("paddock-pony:Zoey", 40), ("squirrel:Gårdsekorren", 40), ("river-fish-species:river-fish-gadda", 40)):
            pause(book, True)
            ident = [row[1] for row in watch if row[0] == tag][0]
            animal = yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(world, tag), wait, tag)
            animal = next((a for a in animal if not a.get_editor_property("hidden")), animal[0])
            try:
                yield from find_view(world, pawn, pc, book, animal, aims[tag])
            except RuntimeError as error:
                result["species"][ident] = {"seen": False, "why": str(error)}
                continue
            pause(book, False, spec["observeSeconds"])
            yield from wait_for(lambda: ident in seen_ids(book), 6, f"{ident} to be recorded")
            result["species"][ident] = {"seen": True}
        pause(book, False, spec["observeSeconds"])
        need(result["species"]["pony:Zoey"]["seen"] and result["species"]["squirrel:Gårdsekorren"]["seen"],
             f"Pony or squirrel not recorded: {result['species']}")

        stored = saved_ids(profile_a)
        need(duck_id in stored and "pony:Zoey" in stored, f"Profile A's save lacks its sightings: {stored}")
        panel = yield from open_book(world, menu)
        state = book_state(panel, cards)
        count = sum(1 for row in state["cards"].values() if row["seen"])
        need(state["cards"][duck_id]["seen"] and state["cards"]["pony:Zoey"]["seen"], "The book does not show the seen cards")
        # #2667's found count. #3365: walking the player up to the animals may scare a squirrel, and a scare is an
        # ordinary play action (#2947: Record 'scare'), so it is found; any other recorded action is a fault.
        found = found_ids(book)
        need(all(key.endswith("|scare") and key.startswith("squirrel:") for key in found.get("actions", [])),
             f"Unexpected play action recorded: {found}")
        found_count = len(set(found.get("found", [])) & shown)
        need(state["count"] == f"Sedda djur: {count} av {len(cards)} · Hittade: {found_count} av {len(cards)}",
             f"Wrong count line {state['count']}; found {found}")
        result["incidentalFinds"] = found
        need(set(i for i, row in state["cards"].items() if row["seen"]) == set(stored) & shown, "Book and save disagree")
        result["profileA"] = {"profile": profile_a, "saved": stored, "count": state["count"]}
        n = [card["id"] for card in cards].index("squirrel:Gårdsekorren")
        target = panel.get_editor_property(f"CardNameBox{n}")
        scroll = target
        while scroll and not isinstance(scroll, u.ScrollBox):
            scroll = scroll.get_parent()
        need(scroll, "The cards are not in a scroll box")
        scroll.scroll_widget_into_view(target, False)
        result["viewBookA"] = yield from capture(world, pc, "profile-a-book")
        scroll.scroll_to_start()
        result["viewBookATop"] = yield from capture(world, pc, "profile-a-book-top")
        # #2971: the last cards scroll wholly into view, and the menu's card is gone under the book and back after it
        scroll.scroll_to_end()
        result["viewBookAEnd"] = yield from capture(world, pc, "profile-a-book-end")
        need(abs(scroll.get_scroll_offset() - scroll.get_scroll_offset_of_end()) < 1, "The last cards stay below the book's edge")
        menu_front = menu.get_editor_property("Front")  # (#3122: the page and its dialogs; the picture stays)
        need(menu_front.get_visibility() == u.SlateVisibility.HIDDEN, "The menu shows behind the book")
        button(panel, "CloseButton")
        for _ in range(3):
            yield
        need(menu_front.get_visibility() != u.SlateVisibility.HIDDEN, "The menu did not come back after the book")

        # Profile B: its own, empty collection; A's save is untouched.
        profile_b = active_call("CreatePlayer", "Djurbok art B")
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
        need(active_call("GetPlayerId") == profile_b, "The player selector did not switch to B")
        panel = yield from open_book(replaced, new_menu)
        state_b = book_state(panel, cards)
        need(not state_b["cards"][duck_id]["seen"] and not state_b["cards"]["pony:Zoey"]["seen"], "B sees A's cards")
        need(saved_ids(profile_a) == stored, "Switching to B changed A's collection")
        result["profileB"] = {"profile": profile_b, "saved": saved_ids(profile_b), "count": state_b["count"]}
        result["viewBookB"] = yield from capture(replaced, new_pc, "profile-b-book")
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_BESTIARY_SPECIES_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
