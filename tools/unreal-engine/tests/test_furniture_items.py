"""#3409. Editor.Python.Lunden.test_furniture_items, -WithRhi.

Use real TryTake, Release, SelectSlot, Step and menu calls with an isolated save.
Step receives fixture rows directly. No real room is joined.
"""
import json
from pathlib import Path
import sys
import tempfile
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

OUT = PROJECT / "Saved/FurnitureItems3409"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
G = u.GameplayStatics
NEVER = u.PropertyAccessChangeNotifyMode.NEVER
u.AutomationScheduler.set_latent_command_timeout(420)


def component(owner, kind):
    return next(c for c in owner.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == kind + "_C")


@u.AutomationScheduler.add_latent_command
def run():
    assert "-lundenplayersbridge=" not in u.SystemLibrary.get_command_line().lower()
    assert "-lundendrawingsbridge=" not in u.SystemLibrary.get_command_line().lower()
    assert u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").unlink(missing_ok=True)
    deadline = time.monotonic() + 240
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}}
    paper = PROJECT / "Saved/LundenDeskPaper.png"
    saved = save_isolation.isolate()
    sheet = save_isolation.isolate(paper)

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("Timed out testing furniture " + str(result))
        yield

    def wait(seconds):
        until = G.get_time_seconds(game) + seconds
        while G.get_time_seconds(game) < until:
            yield from frame()

    def shot(name):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        path = OUT / (name + ".png")
        path.unlink(missing_ok=True)
        size = viewport_capture.request(game, path, pc)
        while not path.exists() or path.stat().st_size < 24:
            yield from frame()
        result["shots"][name] = viewport_capture.verify(path, size)

    def toggle():
        menu.call_method("Open", (False,))
        menu.call_method("ShowSettings")
        assert menu.get_editor_property("IsOpen")
        menu.call_method("ToggleFurniture")
        menu.call_method("Close")
        assert not menu.get_editor_property("IsOpen") and not G.is_game_paused(game)

    def disk():
        saved = G.load_game_from_slot("LundenSave", 0)
        return {"slots": {int(i): str(t) for i, t in saved.get_editor_property("InventorySlots").items()},
                "placed": sorted(str(key) for key in dict(saved.get_editor_property("HomeTransforms")))}

    def status(key):
        row = result[key] = {"off": menu.get_editor_property("FurnitureOff"), "held": get("Held"),
                             "slots": list(get("SlotItems")), "disk": disk()}
        for name, thing in things.items():
            pos = thing.get_actor_location()
            row[name] = {"hidden": thing.get_editor_property("hidden"),
                         "pick": boxes[name].get_actor_enable_collision(),
                         "at": [round(v, 2) for v in (pos.x, pos.y, pos.z)]}
        u.log("LUNDEN_ITEMS " + key + " " + json.dumps(row))
        return row

    def aim_box(box):
        # Trace the actual grab box without moving its owner. Restore it
        # synchronously before TryTake caches anything or a tick can run.
        cam = pc.player_camera_manager
        eye = cam.get_camera_location()
        ahead = u.MathLibrary.get_forward_vector(cam.get_camera_rotation())
        origin = box.get_actor_location()
        try:
            assert box.get_actor_enable_collision(), box
            assert box.set_actor_location(eye + ahead * 54., False, True), box
            hand.call_method("Look")
            assert get("HitActor") == box, (get("HitActor"), box)
        finally:
            box.set_actor_location(origin, False, True)

    def take(name, allowed=True):
        if allowed:
            aim_box(boxes[name])
        else:
            assert get("HitActor") == boxes[name]
        assert bool(hand.call_method("TryTake")) == allowed, name
        assert get("Held") == (indices[name] if allowed else -1), name

    def hidden(row, name):
        return row[name]["hidden"] and not row[name]["pick"]

    def visible(row, name):
        return not row[name]["hidden"] and row[name]["pick"]

    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = G.get_player_character(game, 0) if game else None
            if pawn and pawn.get_controller():
                break
            yield from frame()
        for _ in range(20):
            yield from frame()
        pc = pawn.get_controller()
        hand = component(pawn, "BPC_LundenHand")
        get = hand.get_editor_property
        share = component(pawn, "BPC_LundenSharedThings")
        menu = component(pc, "BPC_LundenUI").get_editor_property("Menu")
        if menu.get_editor_property("IsOpen"):
            menu.call_method("Close")
        yield from wait(1)
        while not (menu.get_editor_property("FurnitureReady") and get("HomeReady") and share.get_editor_property("Ready")):
            yield from frame()
        assert not menu.get_editor_property("FurnitureOff") and not share.get_editor_property("Live")
        u.SystemLibrary.clear_timer(share, "Sync")
        tags = {"remote": "furn_remote_l0_x398_z1072", "ball": "furn_basketball_l1_x33_z1108",
                "tool": "furn_screwdriver_l1007"}
        boxes = {k: G.get_all_actors_with_tag(game, "carry:" + v)[0] for k, v in tags.items()}
        things = {k: box.get_attach_parent_actor() for k, box in boxes.items()}
        ids = [str(n) for n in get("ItemTags")]
        indices = {k: ids.index(v) for k, v in tags.items()}
        home = {k: thing.get_actor_location() for k, thing in things.items()}
        at = u.Vector(420, 990, .1)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(398, 920, half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait(.5)
        assert pawn.character_movement.is_moving_on_ground()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))
        yield from wait(.25)

        # ToiletPaper.reset clears both loose states, preserving the hanging
        # strip and the spare stock. The towel aim uses boxes, not collision.
        toilet = component(pawn, "BPC_LundenToilet")
        while not toilet.get_editor_property("Ready") or not toilet.get_editor_property("SpareReady"):
            yield from frame()
        bowls = G.get_all_actors_of_class(game, u.load_class(None, "/Game/Lunden/Toilet/BP_LundenToilet.BP_LundenToilet_C"))
        first, second = list(bowls)[:2]
        first.call_method("Pull")
        yield from wait(.5)
        first.call_method("TakeWad", (2,))
        second.call_method("WadIntoBowl", (1,))
        assert [b.get_editor_property("WadState") for b in (first, second)] == [1, 2]

        def rolls():
            return [first.get_editor_property("Left"), first.call_method("Hang"), toilet.get_editor_property("SpareGone")]

        result["rolls"] = rolls()
        assert result["rolls"][1] == 1
        wash = component(pawn, "BPC_LundenHandWash")
        w = wash.get_editor_property
        wash.call_method("CacheTowels")
        towels = list(w("TowelTags"))
        meshes = list(w("TowelActors"))
        assert meshes and any(str(tag).startswith("int_ugnen_") for tag in towels)
        assert any(str(tag).startswith("furn_towelhooks_") for tag in towels)
        aim = (w("TowelCentres")[0], u.Vector(1, 0, 0), 5.)
        kitchen_piece = next(m for m in meshes if any(str(t).startswith("int_ugnen_") for t in m.tags))
        kitchen = (kitchen_piece.get_actor_bounds(False)[0], u.Vector(1, 0, 0), 5.)
        assert all(wash.call_method("AimTowel", ray)[0] for ray in (aim, kitchen))
        tap, = G.get_all_actors_with_tag(game, "interact:tap_blandaren_l0_x42_z468")
        tap.call_method("OpenDoor")
        assert wash.call_method("TryUse", (False, tap.get_attached_actors()[0], *aim))
        assert w("Job") == 1
        wash.call_method("Step", (w("JobLeft") + .01,))
        tap.call_method("CloseDoor")
        assert w("Wet") > 0 and wash.call_method("TryUse", (False, None, *aim))
        assert w("Job") == 2 and w("HeldWet")
        assert w("SwingActor").root_component.get_editor_property("mobility") == u.ComponentMobility.MOVABLE
        toggle()
        yield from wait(.2)
        assert rolls() == result["rolls"]
        assert all(not b.get_editor_property("WadState") and not b.get_editor_property("Wad").is_visible()
                   for b in (first, second))
        assert not w("Job") and not w("Wet") and not w("HeldWet") and not w("WetShown")
        assert not any(wash.call_method("AimTowel", ray)[0] for ray in (aim, kitchen)) and not w("TowelTags")
        assert all(m.get_editor_property("hidden") for m in meshes)
        toggle()
        assert list(w("TowelTags")) == towels
        # The towel can still be swinging. Aim at its current bounds.
        aim = (meshes[0].get_actor_bounds(False)[0], *aim[1:])
        assert all(wash.call_method("AimTowel", ray)[0] for ray in (aim, kitchen))
        assert all(not m.get_editor_property("hidden") for m in meshes)
        result["towelParts"] = len(meshes)

        take("remote")
        hand.call_method("Release", (at, things["remote"].get_actor_rotation(), False))
        key = "L_Lunden:" + tags["remote"]
        assert key in disk()["placed"]
        take("tool")
        slot = get("ActiveSlot")
        take("ball")
        other = get("ActiveSlot")
        assert other != slot
        row = status("local")
        viewer = component(pc, "BPC_LundenDrawings")
        viewer.call_method("MarkHand", (True,))
        assert get("SheetHeld")
        toggle()
        assert status("denied") == row
        viewer.call_method("MarkHand", (False,))
        aim_box(boxes["remote"])
        toggle()
        row = status("returned")
        assert row["off"] and row["held"] == -1 and row["disk"]["slots"] == {slot: tags["tool"]}
        assert key not in row["disk"]["placed"]
        for k in ("ball", "remote"):
            assert hidden(row, k) and (things[k].get_actor_location() - home[k]).length() < .1, k
        take("remote", allowed=False)  # stale trace from just before F
        assert hand.call_method("SelectSlot", (slot,))
        row = status("equipped")
        assert row["held"] == indices["tool"] and not row["tool"]["hidden"] and not row["tool"]["pick"]
        assert hand.call_method("SelectSlot", (other,))
        assert hidden(status("stowed"), "tool")
        toggle()
        row = status("restored")
        assert not row["off"] and visible(row, "remote") and visible(row, "ball") and hidden(row, "tool")
        assert hand.call_method("SelectSlot", (slot,))
        hand.call_method("Release", (home["tool"], things["tool"].get_actor_rotation(), True))

        # Whole fruit after an offline reset, even after it was bitten
        # and moved. The hand, the mesh and the save must agree.
        fruit, = G.get_all_actors_with_tag(game, "lunden:fruit")
        station, = G.get_all_actors_with_tag(game, "river-fishing:station")
        st = station.get_editor_property
        fs = fruit.get_editor_property
        while not (fs("Loaded") and st("KeepLoaded") and st("FinLoaded")):
            yield from frame()
        apple = fs("Actors")[0]
        apple_home = apple.get_actor_location()
        whole = fs("Parts")[0].get_editor_property("static_mesh")
        aim_box(fs("Boxes")[0])
        assert hand.call_method("TryTake") and get("HeldActor") == apple
        fruit.call_method("Bite", (0,))
        yield from wait(.8)
        assert fs("Taken")[0] == 1 and fs("Parts")[0].get_editor_property("static_mesh") != whole
        hand.call_method("Release", (at, apple.get_actor_rotation(), False))
        yield from shot("apple-bitten")
        toggle()
        assert apple.get_editor_property("hidden") and not fs("Boxes")[0].get_actor_enable_collision()
        toggle()
        result["fruit"] = {"bites": fs("Taken")[0], "whole": fs("Parts")[0].get_editor_property("static_mesh") == whole,
                           "homeCm": (apple.get_actor_location() - apple_home).length()}
        assert result["fruit"]["bites"] == 0 and result["fruit"]["whole"] and result["fruit"]["homeCm"] < .1
        assert not apple.get_editor_property("hidden") and fs("Boxes")[0].get_actor_enable_collision()
        assert "L_Lunden:furn_fruit_0" not in disk()["placed"]

        # A real catch and a fin have no home. Both keep identity, and
        # landing the latter does not move the already placed catch.
        pc.set_control_rotation(u.Rotator(yaw=72, pitch=-15))
        station.call_method("Keep", (0,))
        yield from wait(.35)
        fish = get("HeldActor")
        n = list(st("Kept")).index(fish)
        assert get("Held") >= 0 and st("KeptUsed")[n]
        def identity():
            return [st(k)[n] for k in ("KeptSpecies", "KeptCm", "KeptCook", "KeptBites", "KeptId", "KeptDrop")]

        result["fish"] = identity()
        yield from shot("catch-held")
        yield from frame()
        yield from shot("catch-held-next")
        toggle()
        yield from wait(.3)
        landed = fish.get_actor_location()
        result["dropCm"] = (landed - pawn.get_actor_location()).length()
        assert get("Held") == -1 and st("KeptUsed")[n] and identity() == result["fish"]
        assert result["dropCm"] < half + 100 and not fish.get_editor_property("hidden")
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), landed))
        yield from wait(.25)
        yield from shot("catch-landed")
        toggle()
        station.call_method("AddFin", (True,))
        yield from wait(.3)
        fin = get("HeldActor")
        fi = list(st("Fins")).index(fin)
        assert st("FinUsed")[fi] and get("Held") >= 0
        toggle()
        yield from wait(.3)
        result["finCm"] = (fin.get_actor_location() - pawn.get_actor_location()).length()
        assert get("Held") == -1 and st("FinUsed")[fi] and result["finCm"] < half + 100
        assert (fish.get_actor_location() - landed).length() < .1 and identity() == result["fish"]
        toggle()
        # A rod in the hand uses a separate, geometric aiming path.
        rod = st("Rod")
        rod_home = rod.get_actor_location()
        station.call_method("SetPhase", (1,))
        toggle()
        yield from wait(.4)
        assert st("Phase") == 0 and rod.get_editor_property("hidden")
        assert (rod.get_actor_location() - rod_home).length() < .1
        toggle()
        assert not menu.get_editor_property("FurnitureOff")
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))
        yield from wait(.2)

        # The desk has its own local PNG outside SaveGames. Never exercise
        # shared drawing writes against a launcher bridge in this test.
        viewer = component(pc, "BPC_LundenDrawings")
        assert not viewer.get_editor_property("BridgePath")
        assert viewer.is_component_tick_enabled()
        desk = viewer.get_editor_property("DeskSheet")
        desk_visible = desk and not desk.get_editor_property("hidden")
        pc.set_control_rotation(u.Rotator(yaw=72, pitch=-15))
        viewer.call_method("Prepare")
        viewer.call_method("Stroke", (u.Vector2D(150, 100), u.Vector2D(350, 380)))
        viewer.call_method("TakeSheet")
        assert get("SheetHeld") and viewer.get_editor_property("Holding")
        yield from wait(.2)
        yield from shot("sheet-held")
        yield from frame()
        yield from shot("sheet-held-next")
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))
        toggle()
        assert menu.get_editor_property("FurnitureOff")
        assert not get("SheetHeld") and not viewer.get_editor_property("Holding")
        assert not viewer.get_editor_property("DeskBlank") and paper.stat().st_size > 64
        result["returnedSheetBytes"] = paper.stat().st_size
        assert not viewer.is_component_tick_enabled() and (not desk or desk.get_editor_property("hidden"))
        toggle()
        assert viewer.is_component_tick_enabled() and (not desk_visible or not desk.get_editor_property("hidden"))
        def tape(key):
            figure = viewer.call_method("FindOrSpawn", (key,))
            figure.call_method("SetDrawing", (str(paper), at, u.Vector(1, 0, 0), u.Vector(0, 0, 1), .2))
            assert not figure.get_editor_property("hidden")
            return figure

        first = tape("local-first")
        missing = viewer.call_method("FindOrSpawn", ("local-missing",))
        viewer.set_component_tick_enabled(False)
        toggle()
        assert menu.get_editor_property("FurnitureOff") and first.get_editor_property("hidden")
        count = len(menu.get_editor_property("FurnitureHidden"))
        new = tape("local-new")
        menu.call_method("CheckFurniture")
        menu.call_method("CheckFurniture")
        assert new.get_editor_property("hidden") and len(menu.get_editor_property("FurnitureHidden")) == count
        toggle()
        assert not first.get_editor_property("hidden") and not new.get_editor_property("hidden")
        assert missing.get_editor_property("hidden") and not viewer.is_component_tick_enabled()
        viewer.set_component_tick_enabled(True)

        # Some development maps have only the L1007 interactions installed.
        tables = G.get_all_actors_with_tag(game, "billiards:controller")
        result["cueTested"] = bool(tables)
        if tables:
            table, = tables
            table.call_method("ToggleCue")
            table.call_method("HudHand")
            assert get("CueHeld") and table.get_editor_property("HasCue")
            toggle()
            assert menu.get_editor_property("FurnitureOff")
            assert not get("CueHeld") and not table.get_editor_property("HasCue")
            assert table.get_editor_property("CueIndex") == -1
            toggle()

        santas = G.get_all_actors_with_tag(game, "santa:l1007")
        result["parcelTested"] = bool(santas)
        if santas:
            santa, = santas
            santa.call_method("Give")
            i = get("Held")
            assert i >= 0 and ids[i].startswith("santa-gift-")
            gift, pick = get("HeldActor"), get("HeldBox")
            placed = at + u.Vector(36, 12, 11)
            hand.call_method("Release", (placed, gift.get_actor_rotation(), False))
            hand.call_method("Take", (i, gift, pick))
            assert get("Held") == i
            toggle()
            slot = list(santa.get_editor_property("GiftAnchors")).index(gift)
            kinds = list(santa.get_editor_property("PartKind"))
            parts = list(santa.get_editor_property("GiftParts"))[slot * len(kinds):(slot + 1) * len(kinds)]
            yield from wait(.25)
            assert get("Held") == -1 and (gift.get_actor_location() - placed).length() < .1
            assert not pick.get_actor_enable_collision() and all(a.get_editor_property("hidden") for a in parts)
            toggle()
            yield from wait(.25)
            assert pick.get_actor_enable_collision() and (gift.get_actor_location() - placed).length() < .1
            assert 0 in kinds and [not a.get_editor_property("hidden") for a in parts] == [k == 0 for k in kinds]
            result["parcelVisibleParts"] = kinds.count(0)

        # The board and free throw line lose their E response only. Exercise
        # them during a real dart flight and a reload with an ejected magazine.
        nerf, = G.get_all_actors_with_tag(game, "nerf:controller")
        rifle, = G.get_all_actors_with_tag(game, "rifle:controller")
        n, r = nerf.get_editor_property, rifle.get_editor_property
        lines = list(G.get_all_actors_with_tag(game, "basket:freethrow"))
        result["freeLineTested"] = bool(lines)
        vis, body = u.CollisionChannel.ECC_VISIBILITY, u.CollisionChannel.ECC_PAWN
        block, ignore = u.CollisionResponseType.ECR_BLOCK, u.CollisionResponseType.ECR_IGNORE
        targets = []
        for actor in list(n("TargetParts")) + lines:
            mesh = actor.get_component_by_class(u.StaticMeshComponent)
            if mesh and mesh.get_collision_response_to_channel(vis) == block:
                targets.append((mesh, mesh.get_collision_response_to_channel(body)))
            else:
                assert actor not in lines
        result["maskedTargets"] = len(targets)
        assert len(targets) > len(lines)
        repaired = n("GlassMended")
        nerf.call_method("BreakGlass", (0, at, pawn.get_actor_location(), 0, False))
        nerf.call_method("ShardStep", (.01,))
        assert n("GlassBackAt")[0] > G.get_time_seconds(game)
        result["shards"] = sum(not part.get_editor_property("hidden") for part in n("ShardActors"))
        assert result["shards"] > 0
        score = [n(key) for key in ("Total", "Hits", "Best")]
        nerf.call_method("Fire", (at + u.Vector(0, 0, 100), u.Vector(1, 0, 0)))
        rifle.call_method("DropMag")
        for key, value in (("Ammo", 0), ("Reload", .1), ("ReloadIn", .5), ("MagHidden", True), ("FlashT", .1)):
            rifle.set_editor_property(key, value, NEVER)
        rifle.call_method("Pose")
        assert any(n("DFlying")) and any(r("DropLive")) and not r("Mag").static_mesh_component.is_visible()
        for off in (True, False):
            toggle()
            yield from wait(.25)
            assert menu.get_editor_property("FurnitureOff") == off
            for mesh, original in targets:
                assert mesh.get_collision_response_to_channel(vis) == (ignore if off else block)
                assert mesh.get_collision_response_to_channel(body) == original
            assert n("GlassBackAt")[0] < 0 and n("GlassMended") == repaired + 1
            assert all(part.get_editor_property("hidden") for part in n("ShardActors"))
            assert score == [n(key) for key in ("Total", "Hits", "Best")]
            assert not any(n("DFlying")) and not any(r("DropLive"))
            assert all(a.get_editor_property("hidden") for a in [*n("Darts"), *n("Tips"), *r("Drops")])
            assert r("Ammo") == r("MagSize") and r("Reload") < 0 and not r("MagHidden")
            assert not any(a.static_mesh_component.is_visible() for a in r("FlashParts"))
            if not off:
                assert r("Mag").static_mesh_component.is_visible()

        # Exercise the separate weapon owner. Shut the lid after taking
        # the harpoon: returning home must not make it reachable there.
        harpoon, = G.get_all_actors_with_tag(game, "harpoon:controller")
        hp = harpoon.get_editor_property
        lid = hp("Lid")
        lid.set_editor_property("TargetOpen", True, NEVER)
        harpoon.call_method("Idle")
        assert hp("Shown") and hp("GunPick").get_actor_enable_collision()
        aim_box(hp("GunPick"))
        assert hand.call_method("TryTake") and get("HeldActor") == hp("Gun")
        yield from wait(.25)
        assert hp("Held")
        lid.set_editor_property("TargetOpen", False, NEVER)
        toggle()
        yield from wait(.25)
        assert menu.get_editor_property("FurnitureOff") and not hp("Held") and get("Held") == -1
        assert hp("Gun").get_editor_property("hidden") and not hp("GunPick").get_actor_enable_collision()
        toggle()
        yield from wait(.25)
        assert not hp("Shown") and hp("Gun").get_editor_property("hidden")
        assert not hp("GunPick").get_actor_enable_collision()
        result["harpoonHomeCm"] = (hp("Gun").get_actor_location() - hp("HomeLocation")).length()
        assert result["harpoonHomeCm"] < .1

        # A detached suit must follow the actual drawer again. The outdoor
        # jetpack is independent of the hidden furniture and stays on its hook.
        suit, = G.get_all_actors_with_tag(game, "spidersuit:controller")
        jet, = G.get_all_actors_with_tag(game, "jetpack:controller")
        sp, jp = suit.get_editor_property, jet.get_editor_property
        suit_home = sp("FoldRoot").get_actor_location()
        suit.call_method("LayDown", (at, 31.))
        jet.call_method("Place", (at, 58.))
        jet.set_editor_property("State", 2, NEVER)
        yield from wait(.2)
        assert sp("Down") and not sp("FoldRoot").get_attach_parent_actor() and jp("State") == 2
        toggle()
        yield from wait(.25)
        assert menu.get_editor_property("FurnitureOff")
        assert sp("FoldRoot").get_attach_parent_actor() == sp("Drawer") and not sp("Down")
        assert not sp("Pick").get_actor_enable_collision()
        assert all(m.get_editor_property("hidden") for m in sp("Model"))
        assert jp("State") == jp("SavedState") == 0 and not jp("Pack").get_editor_property("hidden")
        result["jetHomeCm"] = (jp("Pack").get_actor_location() - jp("HomeLoc")).length()
        result["suitHomeCm"] = (sp("FoldRoot").get_actor_location() - suit_home).length()
        assert max(result["jetHomeCm"], result["suitHomeCm"]) < .1
        toggle()
        yield from wait(.25)
        assert all(not m.get_editor_property("hidden") for m in sp("Model"))
        suit.call_method("Wear")
        assert sp("Worn")
        toggle()
        yield from wait(.25)
        assert not sp("Worn") and sp("State") == sp("SavedState") == 0
        assert not sp("Pick").get_actor_enable_collision()
        toggle()
        yield from wait(.25)
        assert sp("Pick").get_actor_enable_collision() == sp("Drawer").get_editor_property("TargetOpen")

        # A loose balloon beer goes back into its moving basket. No refill.
        balloon, = G.get_all_actors_with_tag(game, "balloon:controller")
        air = balloon.get_editor_property
        beer = air("Beers")[0]
        liquid = air("Drinks").get_editor_property
        idx = list(liquid("Beers")).index(beer)
        amounts = list(liquid("BeerMl"))
        amounts[idx] *= .5
        air("Drinks").set_editor_property("BeerMl", amounts, NEVER)
        hand.call_method("Take", (ids.index(str(air("BeerIds")[0])), beer, air("Picks")[0]))
        assert get("HeldActor") == beer
        hand.call_method("Release", (at, beer.get_actor_rotation(), False))
        assert not beer.get_attach_parent_actor()
        toggle()
        assert beer.get_attach_parent_actor() == air("Body")
        result["beerMl"] = liquid("BeerMl")[idx]
        assert result["beerMl"] == amounts[idx] > 0
        toggle()

        # No frame or bridge process while SessionPath points at this private
        # directory. Observe the actual outgoing CSV, without faking a reply.
        picnic, = G.get_all_actors_with_tag(game, "picnic:controller")
        assert len(G.get_all_actors_with_tag(game, "lunden:furniture-picnic")) == 1
        network = component(pawn, "BPC_LundenNetwork")
        assert not network.get_editor_property("SessionPath")
        prop = picnic.get_editor_property
        original = {key: prop(key) for key in ("Ready", "Pending", "HeldNow", "Asked", "PutBacks", "PendingAt")}
        original.update({key: list(prop(key)) for key in ("ItemHeld", "ItemMine")})
        with tempfile.TemporaryDirectory(dir=OUT) as directory:
            def puts():
                packets = []
                for f in Path(directory).glob("game-*.csv"):
                    text = f.read_text(encoding="utf-8-sig").replace("\\t", "\t")
                    if "shared\tpk\t" in text:
                        packets.append(text[text.index("shared\tpk\t"):].split('"')[0].split("\t"))
                return packets

            try:
                network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + Path(directory).as_posix().replace(" ", "%20"),))
                assert network.get_editor_property("SessionPath")
                for key, value in (("Ready", True), ("Pending", False), ("HeldNow", 0),
                                   ("ItemHeld", [True, False, True]), ("ItemMine", [False] * 3)):
                    picnic.set_editor_property(key, value, NEVER)
                toggle()  # stale cached index points to another player
                picnic.set_editor_property("ItemMine", [False, False, True], NEVER)
                toggle()  # restoring furniture cannot send a put
                picnic.set_editor_property("Pending", True, NEVER)
                toggle()  # cannot overlap a request
                toggle()
                assert not puts() and prop("PutBacks") == original["PutBacks"]
                picnic.set_editor_property("Pending", False, NEVER)
                kept = {key: list(prop(key)) for key in ("ItemHeld", "ItemMine", "ItemAt", "ItemMl", "ItemYaw")}
                toggle()
                assert prop("Pending") and prop("Asked") == original["Asked"] + 1
                assert prop("PutBacks") == original["PutBacks"] + 1
                toggle()
                packet, = puts()
                assert packet[:4] == ["shared", "pk", "put", "2"] and packet[7:] == ["0"], packet
                assert (u.Vector(*map(float, packet[4:7])) - prop("Homes")[2]).length() < .1, packet
                assert all(list(prop(key)) == values for key, values in kept.items())
                result["picnicPut"] = packet
            finally:
                network.call_method("ConfigureBridge", ("",))
                for key, value in original.items():
                    picnic.set_editor_property(key, value, NEVER)

        # In a live room a remote world pose belongs to the room, not this
        # player's placement reset. An older revision must not undo the latest.
        rows = ["1\tme0000\t-1\t-1\t1\t", "things\t1",
                "th\te0\t1\tworld\t0\t0\t420\t990\t0.1\t0\t30\t0", "th\to0\t2\theld\t0\t0"]
        share.call_method("Step", ("\n".join(rows),))
        assert share.get_editor_property("Live")
        row = status("room")
        assert visible(row, "remote") and hidden(row, "ball")
        yield from wait(.2)
        yield from shot("room-before")
        toggle()
        row = status("masked")
        assert row["disk"] == result["room"]["disk"]
        assert hidden(row, "remote") and hidden(row, "ball") and row["remote"]["at"] == [420, 990, .1]
        rows.extend(["th\te0\t3\theld\t0\t0", "th\to0\t4\tworld\t0\t0\t420\t990\t11.5\t0\t0\t0",
                     "th\to0\t3\theld\t0\t0"])
        share.call_method("Step", ("\n".join(rows),))
        yield from wait(.2)
        row = status("moved")
        assert hidden(row, "remote") and hidden(row, "ball") and row["ball"]["at"] == [420, 990, 11.5]
        yield from shot("room-hidden")
        toggle()
        yield from wait(.2)
        row = status("latest")
        assert hidden(row, "remote") and visible(row, "ball") and row["ball"]["at"] == [420, 990, 11.5]
        # The authoritative room world update writes the new ball placement.
        # Neither the hide nor show action may write a different set of poses.
        assert "L_Lunden:" + tags["ball"] in row["disk"]["placed"]
        assert row["disk"] == result["moved"]["disk"]
        assert not any(str(cmd).startswith(("shared\tth\te0\t", "shared\tth\to0\t")) for cmd in share.get_editor_property("Sent"))
        assert all(len(get(field)) == 0 for field in ("FurnitureUpdates", "FurnitureInvisible", "FurnitureMask"))
        yield from shot("room-after")
    finally:
        LEVELS.editor_request_end_play()
        try:
            yield from save_isolation.restore_after_play(saved, EDITOR)
        finally:
            sheet.restore()
    (OUT / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log("LUNDEN_FURNITURE_ITEMS_OK " + json.dumps(result["shots"]))
