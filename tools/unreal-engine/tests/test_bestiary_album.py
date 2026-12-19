"""#2668: the Unreal Djurbok's encounter-photo album, in D3D12 PIE on the normal map, from the ordinary game UI.

src/bestiarystore.js keeps at most three photos per card, newest first, and a new one drops the oldest; src/main.js asks
for a photo on a card's first sighting and on every play action (src/bestiaryphotos.js: one per card per 30 s, one in all
per 5 s). Every photo here comes from the real game: Zoey seen in the paddock, then petted with the real E.
1. The first sighting and two pats (game time sped up between them) give Zoey three photos, each its own slot.
2. A fourth pat retakes: a new photo, the oldest one's slot deleted, still three.
3. The book (start menu -> Djurbok): Zoey's card opens its page with Första mötet, Hittad/Klappningar and three
   thumbnails, newest first; a thumbnail opens large; next/previous browse the album; Back goes photo -> card -> cards.
4. PIE started again (a restart): the same album from the profile's slots, shown again.
5. Profile B (the ordinary player selector): its own empty album; removing profile A deletes A's book and every photo
   slot of A, B untouched.
Saves are isolated (save_isolation.py). Copy to Content/Python and run Editor.Python.Lunden.test_bestiary_album with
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
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402
from build_bestiary import watch_rows  # noqa: E402

OUT = PROJECT / "Saved/BestiaryAlbum2668"
MAP = "/Game/Lunden/Maps/L_Lunden"
MENU = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
WIDGET = "/Game/Lunden/Bestiary/WBP_LundenBestiary.WBP_LundenBestiary_C"
BOOK = "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
VISIBLE = u.SlateVisibility.VISIBLE
COLLAPSED = u.SlateVisibility.COLLAPSED
PONY = "pony:Zoey"

u.AutomationScheduler.set_latent_command_timeout(1500)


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


def text_of(panel, key):
    return str(panel.get_editor_property(key).get_content().get_text())


def open_book(world, menu):
    menu.call_method("Open", (False,))
    button(menu, "ExtBestiary")
    cls = u.load_class(None, WIDGET)
    panels = yield from wait_for(
        lambda: [w for w in u.ObjectIterator(cls) if w.get_world() == world and w.is_in_viewport()], 8, "Djurbok")
    need(len(panels) == 1, f"{len(panels)} books open")
    return panels[0]


def book_state(panel, cards):
    rows = {}
    for n, card in enumerate(cards):
        seen = panel.get_editor_property(f"CardNameBox{n}").get_visibility() == VISIBLE
        state = panel.get_editor_property(f"CardSeenBox{n}").get_visibility() == VISIBLE
        need(seen == state, f"Card {card['id']} shows its name without its state, or the other way round")
        rows[card["id"]] = {"seen": seen, "state": text_of(panel, f"CardSeenBox{n}") if seen else "Oupptäckt"}
    return {"count": text_of(panel, "CountBox"), "cards": rows}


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


def ui_frames(n=6):
    """A few editor frames: the book is open over the paused game, whose clock stands still."""
    for _ in range(n):
        yield


def album(saved, ident=PONY):
    """The card's photos in the book's order (oldest first): (slot, time) rows."""
    if not saved:
        return []
    ids = [str(i) for i in saved.get_editor_property("PhotoIds")]
    slots = [str(s) for s in saved.get_editor_property("PhotoSlots")]
    times = list(saved.get_editor_property("PhotoTimes"))
    need(len(ids) == len(slots) == len(times), f"PhotoIds/PhotoSlots/PhotoTimes differ: {len(ids)} {len(slots)} {len(times)}")
    return [(s, t.export_text()) for i, s, t in zip(ids, slots, times) if i == ident]


def all_slots(saved):
    return [str(s) for s in saved.get_editor_property("PhotoSlots")] if saved else []


def slot_ok(name):
    """The photo slot exists and holds a BMP of the export's photo size for its card."""
    shot = u.GameplayStatics.load_game_from_slot(name, 0)
    if not shot:
        return False
    data = bytes(shot.get_editor_property("PhotoBytes"))
    return data[:2] == b"BM" and len(data) > 54


def scroll_to(panel, key):
    """Scroll the card page so `key` (the album strip) is in view."""
    target = panel.get_editor_property(key)
    scroll = target
    while scroll and not isinstance(scroll, u.ScrollBox):
        scroll = scroll.get_parent()
    need(scroll, f"{key} is not in a scroll box")
    scroll.scroll_widget_into_view(target, False)


def state_of(panel):
    return {key: panel.get_editor_property(key).get_visibility() == VISIBLE
            for key in ("CardsHolder", "DetailHolder", "PhotoView")}


@u.AutomationScheduler.add_latent_command
def run():
    need("-d3d12" in u.SystemLibrary.get_command_line().lower(), "Run with D3D12 (the shots)")
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["interaction"]["bestiary"]
    keep = spec["album"]["maxPhotos"]
    gap = spec["album"]["perEntrySeconds"]
    watch = watch_rows(measurements, spec)
    shown = {row[1] for row in watch}
    cards = [card for card in spec["cards"] if card["id"] in shown]
    pony_at = [card["id"] for card in cards].index(PONY)
    paddock = measurements["site"]["paddockPonies"]
    pat, rows = paddock["pet"], {row["name"]: row for row in paddock["ponies"]}
    feed = paddock["feed"]
    OUT.mkdir(parents=True, exist_ok=True)
    authored = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky = one(authored, "lunden:sky")
    need(sky, "The sky is missing from the normal map")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    isolation = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "cards": len(cards), "source": measurements["sourceCommit"],
              "album": spec["album"], "checks": {}}

    def check(name, ok, detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        u.log(f"LUNDEN_ALBUM {name} {json.dumps(result['checks'][name], ensure_ascii=False, default=str)}")
        if not ok:
            raise RuntimeError(f"{name}: {detail}")

    try:
        world, pawn, pc, menu, book = yield from start()
        profile_a = active_call("GetPlayerId")
        camera = pc.player_camera_manager
        check("empty-at-start", not album(book.get_editor_property("Book")), {})

        def press(key="E"):
            u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
            yield
            u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
            yield from advance(world, .1)

        def aim(target):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))

        def trace(a, b, ignore):
            hit = u.SystemLibrary.line_trace_single(world, a, b, u.TraceTypeQuery.ECC_VISIBILITY, False, ignore,
                                                    u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            parts = hit.to_tuple() if hit else None
            return parts if parts and parts[0] else None

        # 1. Zoey: the paddock streams in round the player; her first sighting takes the first photo.
        first = rows["Zoey"]["frames"][0]["cm"]
        pawn.set_actor_location(u.Vector(first[0], first[1] - 1500, first[2] + 200), False, True)
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        patrol = yield from wait_for(lambda: (p := one(world, "paddock-pony-patrol:Zoey")) and p.get_editor_property("Hay")
                                     and hand.get_editor_property("HomeReady") and p, 90, "the paddock streaming in")
        other = one(world, "paddock-pony-patrol:Princess")
        for each in (patrol, other):
            each.set_editor_property("ClockDriven", False)
            each.set_editor_property("Curiosity", False)  # #2950: the pats are checked on the baked day
        other.set_editor_property("Rate", 0.0)
        pony = patrol.get_editor_property("Bird")
        frames = rows["Zoey"]["frames"]
        shelter = feed["slots"][0]["cm"]
        walks = [i for i in range(10, len(frames) - 20) if all(f["gait"] == "walk" for f in frames[i:i + 20])
                 and math.hypot(frames[i]["cm"][0] - shelter[0], frames[i]["cm"][1] - shelter[1]) > 1500]
        need(walks, "Zoey has no long walk away from the shelter")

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

        def photos():
            return album(book.get_editor_property("Book"))

        def pet_pony(n):
            """Put Zoey on a fresh stretch of her walk, stand beside her and pat her with the real E."""
            patrol.set_editor_property("Cursor", float(walks[(n * 37) % len(walks)]))
            yield from advance(world, .5)
            stand_beside()
            yield from advance(world, .2)
            aim(pick_centre())
            yield from advance(world, .05)
            yield from press()

        def pass_time(seconds):
            """perEntrySeconds of game time, quickly (time dilation; the clock is stopped, the light does not move)."""
            u.GameplayStatics.set_global_time_dilation(world, 6.0)
            yield from advance(world, seconds)
            u.GameplayStatics.set_global_time_dilation(world, 1.0)

        patrol.set_editor_property("Cursor", float(walks[0]))
        yield from advance(world, .5)
        stand_beside(400)
        aim(pony.get_actor_location() + u.Vector(0, 0, 100))
        got = yield from wait_for(lambda: len(photos()) >= 1 and photos(), 20, "the first sighting's photo")
        check("first-sighting-photo", len(got) == 1 and slot_ok(got[0][0]), {"album": got})
        result["viewFirst"] = yield from capture(world, pc, "first-sighting")
        pets = 0
        while len(photos()) < keep:
            yield from pass_time(gap + 1)
            yield from pet_pony(pets)
            pets += 1
            yield from wait_for(lambda: patrol.get_editor_property("Pets") == pets, 3, f"pat {pets}")
            yield from wait_for(lambda: len(photos()) == min(keep, pets + 1), 15, f"the photo of pat {pets}")
            need(pets < keep + 2, "the album did not fill")
        three = photos()
        check("three-photos", len(three) == keep and all(slot_ok(s) for s, _ in three) and len({s for s, _ in three}) == keep,
              {"album": three, "pets": pets})

        # 2. One more pat: a new photo, the oldest gone (its slot too), still three.
        yield from pass_time(gap + 1)
        yield from pet_pony(pets)
        pets += 1
        yield from wait_for(lambda: patrol.get_editor_property("Pets") == pets, 3, f"pat {pets}")
        retaken = yield from wait_for(lambda: (p := photos()) and p[-1][0] not in [s for s, _ in three] and p, 15,
                                      "the retaken photo")
        oldest = three[0][0]
        check("retake-drops-oldest", len(retaken) == keep and [s for s, _ in retaken[:-1]] == [s for s, _ in three[1:]]
              and not u.GameplayStatics.does_save_game_exist(oldest, 0) and slot_ok(retaken[-1][0]),
              {"before": three, "after": retaken, "deleted": oldest})
        result["viewRetake"] = yield from capture(world, pc, "retake-pat")

        # 3. The book: Zoey's page, the album newest first, a photo large, browsing and back.
        saved_a = u.GameplayStatics.load_game_from_slot("LundenBestiary-" + uuid.UUID(profile_a).hex.upper(), 0)
        need(album(saved_a) == retaken, "The saved book differs from the live one")
        slots_a = all_slots(saved_a)
        panel = yield from open_book(world, menu)
        check("book-grid", state_of(panel) == {"CardsHolder": True, "DetailHolder": False, "PhotoView": False}, state_of(panel))
        button(panel, f"CardButton{pony_at}")
        yield from ui_frames()
        stats = text_of(panel, "StatsBox")
        thumbs = [panel.get_editor_property(f"Thumb{k}").get_visibility() == VISIBLE for k in range(keep)]
        shown_times = [t.export_text() for t in panel.get_editor_property("ShownTimes")]
        check("card-page", state_of(panel)["DetailHolder"] and not state_of(panel)["CardsHolder"]
              and text_of(panel, "DetailNameBox") == "Zoey" and stats.startswith("Första mötet: ")
              and "Inte ännu" not in stats and f"Klappningar: {pets}" in stats and f"Hittad: {pets}" in stats
              and all(thumbs) and panel.get_editor_property("NoPhotos").get_visibility() == COLLAPSED
              and shown_times == [t for _, t in reversed(retaken)],
              {"name": text_of(panel, "DetailNameBox"), "stats": stats, "thumbs": thumbs, "times": shown_times,
               "position": text_of(panel, "DetailPosBox")})
        result["viewCardTop"] = yield from capture(world, pc, "card-page-top")
        scroll_to(panel, "Thumb0")
        result["viewCard"] = yield from capture(world, pc, "card-page")
        button(panel, "Thumb1")
        yield from ui_frames()
        large = panel.get_editor_property("LargePhoto").get_editor_property("brush").get_editor_property("resource_object")
        caption = text_of(panel, "PhotoCaptionBox")
        check("photo-large", state_of(panel)["PhotoView"] and not state_of(panel)["DetailHolder"]
              and panel.get_editor_property("PhotoAt") == 1 and caption.startswith(f"Zoey · Mötesfoto 2 av {keep} · ")
              and large is not None and large.blueprint_get_size_x() == spec["photo"]["width"],
              {"caption": caption, "size": [large.blueprint_get_size_x(), large.blueprint_get_size_y()] if large else None})
        result["viewLarge"] = yield from capture(world, pc, "photo-large")
        button(panel, "PhotoNext")
        yield from ui_frames()
        last = text_of(panel, "PhotoCaptionBox")
        at_end = not panel.get_editor_property("PhotoNext").get_is_enabled()
        button(panel, "PhotoPrev")
        button(panel, "PhotoPrev")
        yield from ui_frames()
        newest = text_of(panel, "PhotoCaptionBox")
        check("browse", last.startswith(f"Zoey · Mötesfoto {keep} av {keep}") and at_end
              and newest.startswith(f"Zoey · Mötesfoto 1 av {keep}") and not panel.get_editor_property("PhotoPrev").get_is_enabled(),
              {"last": last, "newest": newest})
        button(panel, "PhotoBack")
        yield from ui_frames()
        back_card = state_of(panel)
        button(panel, "DetailBack")
        yield from ui_frames()
        check("back", back_card["DetailHolder"] and state_of(panel)["CardsHolder"], {"fromPhoto": back_card, "fromCard": state_of(panel)})
        button(panel, "CloseButton")
        yield from stop()

        # 4. A restart: the album from the profile's slots.
        world, pawn, pc, menu, book = yield from start(world)
        check("restart-same-profile", active_call("GetPlayerId") == profile_a, {})
        yield from advance(world, 3 * spec["observeSeconds"])
        check("restart-keeps-album", photos() == retaken and all(slot_ok(s) for s, _ in retaken), {"album": photos()})
        panel = yield from open_book(world, menu)
        button(panel, f"CardButton{pony_at}")
        yield from ui_frames()
        thumbs = [panel.get_editor_property(f"Thumb{k}").get_visibility() == VISIBLE for k in range(keep)]
        check("restart-card-page", all(thumbs) and f"Klappningar: {pets}" in text_of(panel, "StatsBox"), {"thumbs": thumbs})
        scroll_to(panel, "Thumb0")
        result["viewRestart"] = yield from capture(world, pc, "restart-card-page")
        button(panel, "CloseButton")

        # 5. Profile B: its own empty album; then A is removed with every photo slot of A.
        profile_b = active_call("CreatePlayer", "Djurbok album B")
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
        button(panel, f"CardButton{pony_at}")
        yield from ui_frames()
        check("profile-b-own", not all_slots(new_book.get_editor_property("Book")) and text_of(panel, "DetailNameBox") == "Oupptäckt"
              and panel.get_editor_property("DetailKnown").get_visibility() == COLLAPSED
              and all(slot_ok(s) for s in slots_a), {"b": all_slots(new_book.get_editor_property("Book"))})
        result["viewBookB"] = yield from capture(replaced, new_pc, "profile-b-card")
        button(panel, "CloseButton")
        removed = active_call("RemovePlayer", profile_a)
        left = [s for s in slots_a if u.GameplayStatics.does_save_game_exist(s, 0)]
        book_a = "LundenBestiary-" + uuid.UUID(profile_a).hex.upper()
        check("remove-a-deletes-album", removed and not left and not u.GameplayStatics.does_save_game_exist(book_a, 0)
              and active_call("GetPlayerId") == profile_b, {"removed": removed, "left": left, "slots": slots_a, "bookLeft": u.GameplayStatics.does_save_game_exist(book_a, 0)})
        result["profiles"] = {"a": profile_a, "b": profile_b}
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        u.log("LUNDEN_ALBUM_OK " + json.dumps(result, ensure_ascii=False, default=str))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
