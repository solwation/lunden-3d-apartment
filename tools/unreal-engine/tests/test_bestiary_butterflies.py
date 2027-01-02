"""PIE: sight of a cat's butterfly, one find per successful spell, and the three cards in the player's book (#3293)."""
import sys
import time
from pathlib import Path

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import bestiary_page
import save_isolation
import viewport_capture

EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
ROOT = "/Game/Lunden/Bestiary/"
MAGIC = "butterfly:magic"
OUT = PROJECT / "Saved/BestiaryButterflies"


def wait(check, reason):
    until = time.monotonic() + 40
    while time.monotonic() < until:
        result = check()
        if result:
            return result
        yield
    raise RuntimeError("Timed out waiting for " + reason)


@u.AutomationScheduler.add_latent_command
def run():
    world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    # Place a reliable surface within the wand's reach, away from moving figures and geometry.
    wall = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.StaticMeshActor, u.Vector(300, 0, 50000))
    wall.tags = [u.Name("butterfly-test:surface")]
    wall.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube.Cube"))
    wall.static_mesh_component.set_collision_profile_name("BlockAll")
    isolation = save_isolation.isolate()
    try:
        LEVELS.editor_request_begin_play()
        world = yield from wait(EDITOR.get_game_world, "the composed game")
        pawn = yield from wait(lambda: u.GameplayStatics.get_player_character(world, 0), "the player")
        pc = pawn.get_controller()
        book = pc.get_component_by_class(u.load_class(None, ROOT + "BPC_LundenBestiary.BPC_LundenBestiary_C"))
        saved = yield from wait(lambda: book.get_editor_property("Book"), "the profile's Djurbok")
        casters = yield from wait(lambda: u.GameplayStatics.get_all_actors_with_tag(world, "nerf:controller"), "the wand")
        caster, = casters
        pool = yield from wait(lambda: caster.get_editor_property("FlyActors"), "the spell's butterflies")
        assert list(book.call_method("WatchActors", ("bestiary:wand-butterflies",))) == list(pool)
        yield from wait(lambda: len(caster.get_editor_property("FlyMids")) == len(pool), "the butterfly materials")
        start = u.Vector(0, 0, 50000)
        caster.call_method("Magic", (start, u.Vector(-1, 0, 0)))
        book.call_method("ObserveActs")
        assert MAGIC not in list(saved.get_editor_property("FoundIds")), "A missed spell counted as a find"
        caster.call_method("Magic", (start, u.Vector(1, 0, 0)))
        book.call_method("ObserveActs")
        book.call_method("ObserveActs")
        assert MAGIC in list(saved.get_editor_property("FoundIds"))
        keys = list(saved.get_editor_property("ActionKeys"))
        assert saved.get_editor_property("ActionCounts")[keys.index(MAGIC + "|find")] == 1

        # Wait for save/home initialization so the player's location is not reset during the sight checks.
        hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
        if hands:
            yield from wait(lambda: hands[0].get_editor_property("HomeReady"), "home ready")
        # Use the actual placed butterflies, frozen at a repeatable point in open air above the courtyard.
        u.SystemLibrary.clear_timer(book, "Observe")
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        camera = pc.player_camera_manager
        tags = list(map(str, book.get_editor_property("WatchTags")))
        ids = list(map(str, book.get_editor_property("WatchIds")))
        for ident in ("butterfly:yellow", "butterfly:orange"):
            tag = tags[ids.index(ident)]
            actor, = (yield from wait(lambda: u.GameplayStatics.get_all_actors_with_tag(world, tag), tag))
            cat, = u.GameplayStatics.get_all_actors_with_tag(world, tag.replace("outdoor-cat-butterfly:", "outdoor-cat-day:"))
            cat.set_actor_tick_enabled(False)
            pawn.set_actor_location(u.Vector(0, 1500, 900), False, True)
            pawn.character_movement.stop_movement_immediately()
            pc.set_control_rotation(u.Rotator(0, 0, 0))
            for _ in range(5):
                yield
            eye = camera.get_camera_location()
            rot = camera.get_camera_rotation()
            point = eye + u.MathLibrary.get_forward_vector(rot) * 120
            actor.set_actor_location(point + u.Vector(1500, 0, 0), False, True)
            assert not book.call_method("InDrawRange", (ident, actor))
            actor.set_actor_location(point, False, True)
            assert book.call_method("InDrawRange", (ident, actor))
            actor.set_actor_hidden_in_game(True)
            assert not book.call_method("Visible", (actor, 0.0))[0]
            assert ident not in list(saved.get_editor_property("SeenIds"))
            actor.set_actor_hidden_in_game(False)
            yield
            vis = book.call_method("Visible", (actor, 0.0))
            if not vis[0]:
                proj = pc.project_world_location_to_screen(actor.get_actor_location(), False)
                vp = pc.get_viewport_size()
                hit = u.SystemLibrary.line_trace_single(world, eye, actor.get_actor_location(),
                                                        u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn, actor],
                                                        u.DrawDebugTrace.NONE, True)
                hit_info = [(type(x).__name__, str(x)) for x in hit.to_tuple()] if hit else None
                raise AssertionError(
                    f"{ident} not visible: vis={vis} pawn={pawn.get_actor_location()} view={pc.get_view_target()} "
                    f"eye={eye} rot={rot} loc={actor.get_actor_location()} proj={proj} vp={vp} hit={hit_info}")
            book.call_method("Resolve")
            book.call_method("ObserveAll")
            yield from wait(lambda: ident in list(saved.get_editor_property("SeenIds")), ident)
            assert ident not in list(saved.get_editor_property("FoundIds"))
            actor.set_actor_hidden_in_game(True)

        ui = pc.get_component_by_class(u.load_class(None, "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"))
        menu = ui.get_editor_property("Menu")
        menu.call_method("Open", (False,))
        menu.get_editor_property("ExtBestiary").get_editor_property("on_clicked").broadcast()
        cls = u.load_class(None, ROOT + "WBP_LundenBestiary.WBP_LundenBestiary_C")
        panels = yield from wait(lambda: [w for w in u.ObjectIterator(cls) if w.get_world() == world and w.is_in_viewport()], "the open book")
        panel, = panels
        first_box = None
        for ident, state in (("butterfly:yellow", "Sedd"), ("butterfly:orange", "Sedd"), (MAGIC, "Hittad")):
            index = list(panel.get_editor_property("CardIds")).index(ident)
            box = panel.get_editor_property(f"CardSeenBox{index}")
            if first_box is None:
                first_box = box
            assert bestiary_page.tile(panel, index) == state, ident
        if "-nullrhi" not in u.SystemLibrary.get_command_line().lower():
            scroller = first_box.get_parent()
            while not isinstance(scroller, u.ScrollBox):
                scroller = scroller.get_parent()
            scroller.scroll_widget_into_view(first_box, False, u.DescendantScrollDestination.TOP_OR_LEFT)
            for _ in range(12):
                yield
            OUT.mkdir(parents=True, exist_ok=True)
            shot = OUT / "cards.png"
            shot.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'shot showui filename="{shot.as_posix()}" -nosuffix', pc)
            yield from wait(lambda: shot.exists() and shot.stat().st_size > 32, "the three cards' screenshot")
            viewport_capture.verify(shot, None)
        u.log("LUNDEN_BESTIARY_BUTTERFLIES_OK yellow/ orange seen, magic found once")
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
