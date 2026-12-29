"""#3409: test_furniture_media, L_Lunden with -WithRhi -WithSound.

Force the date and cat draws, exercise real controllers and the menu. No
external room, accounts or saved preferences. Restore the save after PIE.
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

OUT = PROJECT / "Saved/FurnitureMedia3409"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
G = u.GameplayStatics
u.AutomationScheduler.set_latent_command_timeout(360)


def get(actor, field):
    return actor.get_editor_property(field)


@u.AutomationScheduler.add_latent_command
def run():
    assert u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").unlink(missing_ok=True)
    limit = time.monotonic() + 315
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}}

    def frame():
        if time.monotonic() > limit:
            raise RuntimeError("Furniture media timeout " + str(result))
        yield

    def wait(seconds):
        until = G.get_time_seconds(game) + seconds
        while G.get_time_seconds(game) < until:
            yield from frame()

    def tagged(tag):
        return list(G.get_all_actors_with_tag(game, tag))

    def actor(tag):
        one, = tagged(tag)
        return one

    def toggle(off):
        menu.call_method("Open", (False,))
        menu.call_method("ShowSettings")
        menu.call_method("ToggleFurniture")
        assert get(menu, "FurnitureOff") == off
        menu.call_method("Close")
        assert not G.is_game_paused(game)

    def photograph(name):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        path = OUT / (name + ".png")
        path.unlink(missing_ok=True)
        size = viewport_capture.request(game, path, pc)
        while not path.exists() or path.stat().st_size < 24:
            yield from frame()
        result["shots"][name] = viewport_capture.verify(path, size)

    def clock(month, day, hour):
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2027 if month == 1 else 2026,
                                   "Month": month, "Day": day, "Hour": hour, "Wet": 0.0, "Rain": 0.0, "Snow": 0.0})
        sky.call_method("UpdateSky")

    def snapshot(key):
        row = result[key] = {
            "hiddenLamps": [str(a.tags[0]) for a in lamps if get(a, "hidden")],
            "fixedHidden": [get(a, "hidden") for a in fixed],
            "tv": [get(t, "Powered") for t in tvs], "feed": get(laptop, "FeedOn"),
            "session": get(desktop, "Session"), "radio": get(radio, "Playing"), "sonos": get(sonos, "Playing"),
            "channel": get(sonos, "Channel"), "volume": get(sonos, "Volume"), "open": get(sonos, "Open"),
            "talking": any(get(n, "Talking") for n in nests), "mode": get(hub, "Active"),
            "picks": sum(a.get_actor_enable_collision() for a in picks), "phase": get(year, "Phase"),
            "glasses": sum(not get(a, "hidden") for a in get(year, "Glasses")),
            "glassPicks": sum(a.get_actor_enable_collision() for a in get(year, "Picks")),
            "cat": [get(cat, k) for k in ("Visible", "Carried", "Released", "Leaving")],
        }
        u.log("LUNDEN_FURNITURE_MEDIA " + key + " " + json.dumps(row))
        return row

    def silence(row):
        assert not any(row["tv"]) and not any(row[k] for k in ("feed", "session", "radio", "sonos", "open", "talking")), row
        assert row["mode"] == -1 and row["channel"] == before["channel"] and row["volume"] == before["volume"], row

    saved = save_isolation.isolate()
    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = G.get_player_character(game, 0) if game else None
            if pawn and tagged("lunden:furniture-media") and tagged("car:radio"):
                break
            yield from frame()
        pc = pawn.get_controller()
        ui = next(a for a in pc.get_components_by_class(u.ActorComponent) if a.get_class().get_name() == "BPC_LundenUI_C")
        while not get(ui, "Menu"):
            yield from frame()
        menu = get(ui, "Menu")
        if get(menu, "IsOpen"):
            menu.call_method("Close")
        while not get(menu, "FurnitureReady"):
            yield from frame()
        yield from wait(1)
        if get(menu, "FurnitureOff"):
            toggle(False)
        sky, cat, year = actor("lunden:sky"), actor("indoor-cat"), actor("new-year:l1007")
        lamps = [a for a in tagged("kind:lamp") if str(a.tags[0]).startswith(("lamp:furn_", "lamp:lamp_spegelns-nattlampa_"))]
        fixed = [a for a in tagged("kind:lamp") if a not in lamps]
        assert len(lamps) == 18 and len(fixed) >= 5, (lamps, fixed)
        tube = actor("lamp:furn_tubelamp_l0_x539_z796")
        tvs = list(get(year, "Tvs"))
        radio, sonos = actor("car:radio"), actor("lunden:sonos")
        nests = sorted(tagged("lunden:nest"), key=lambda a: str(get(a, "BodyTag")))
        hub = nests[0]
        picks = tagged("nest-speaker:") + tagged("sonos-speaker:")
        assert len(tvs) == 3 and len(nests) == 3 and len(picks) > 3
        computers = [a for a in tagged("home-computers:3024") if a.get_class().get_name() == "BP_LundenLime_C"]
        stations = {str(get(a, "Station")): a for a in computers}
        assert set(stations) == {"pc-home", "pc-olof", "laptop-home"}
        laptop, desktop = stations["laptop-home"], stations["pc-home"]
        portals = [actor(f"clubhouse-blocks:{name}:pick") for name in sorted(stations)]
        portals.append(actor("clubhouse-blocks:laptop-home:keys"))
        # The secretary may start closed. Restore its original pick state too.
        initial = [a.get_actor_enable_collision() for a in portals]
        assert initial[0] and initial[1] and initial[3], initial
        picks.extend(portals)
        while not (get(hub, "ModesReady") and get(radio, "Recalled")):
            yield from frame()
        clock(6, 15, 14)
        yield from wait(.5)
        for t in tvs:
            if not get(t, "Powered"):
                t.call_method("Toggle")
        laptop.call_method("FeedStart")
        radio.call_method("Play", (True,))
        sonos.call_method("Play", (True,))
        sonos.call_method("OpenPanel")
        modes = json.loads((TOOLS / "nest-contract.json").read_text(encoding="utf-8"))["lightModes"]["modes"]
        hub.call_method("StartMode", (next(i for i, m in enumerate(modes) if m["id"] == "disco"),))
        hub.call_method("Press")
        cat.call_method("HideCat")
        cat.set_editor_properties({"ForceRoll": 0.0, "ForceSet": 0, "ForceSpot": 0, "ForceFigure": 2})
        door = actor("interact:door_l0_x335_z570")
        door.call_method("CloseDoor")
        door.call_method("OpenDoor")
        before = snapshot("playing")
        assert before["hiddenLamps"] == ["lamp:furn_xmastree_l0_x82_z846"], before
        assert all(before["tv"]) and all(before[k] for k in ("feed", "radio", "sonos", "open")), before
        assert before["mode"] >= 0 and before["picks"] and before["cat"][0], before
        toggle(True)
        row = snapshot("hidden")
        silence(row)
        assert not row["cat"][0] and not row["picks"] and not pc.is_move_input_ignored(), row
        assert not get(hub, "TalkT") and not get(hub, "ChimeT")
        door.call_method("CloseDoor")
        door.call_method("OpenDoor")
        yield from wait(.6)
        assert not get(cat, "Visible")
        toggle(False)
        yield from wait(.4)
        row = snapshot("restored")
        silence(row)
        assert row["hiddenLamps"] == before["hiddenLamps"] and row["fixedHidden"] == before["fixedHidden"], row
        assert row["picks"] == before["picks"]
        assert [a.get_actor_enable_collision() for a in portals] == initial
        desktop.call_method("BeginSession")
        assert get(desktop, "Session")
        # Simulate startup with a saved playing station before radio Tick.
        # Stop while Recalled is false leaves the isolated save untouched.
        radio.call_method("Next", (1,))
        station = get(radio, "Channel")
        radio.set_editor_property("Recalled", False)
        radio.call_method("Stop")
        radio.set_editor_property("Channel", 0)
        toggle(True)
        assert get(radio, "Recalled") and get(radio, "Channel") == station and not get(radio, "Playing")
        assert not get(desktop, "Session") and not pc.is_move_input_ignored()
        toggle(False)
        door.call_method("CloseDoor")
        door.call_method("OpenDoor")
        cat.call_method("PickUp")
        assert get(cat, "Carried")
        toggle(True)
        assert snapshot("released")["cat"] == [True, False, True, False]
        assert get(cat, "PurrT") == 0
        while get(cat, "Released"):
            yield from frame()
        assert get(cat, "Leaving") or not get(cat, "Visible")
        toggle(False)
        clock(12, 31, 24 - 5 / 3600)
        eye = pc.player_camera_manager.get_camera_location()
        pawn.set_actor_location(pawn.get_actor_location() + u.Vector(330, 1180, 150) - eye, False, True)
        pc.set_control_rotation(u.Rotator(yaw=-76, pitch=-8, roll=0))
        yield from wait(2.0)
        row = snapshot("countdown")
        assert row["phase"] == 1 and all(row["tv"]) and row["glasses"] == row["glassPicks"] == 4, row
        assert not get(tube, "hidden") and get(tube, "IsOn"), row
        lamps_before = row["hiddenLamps"]
        assert lamps_before == ["lamp:furn_floorlamp_l0_x39_z882"], row
        fixed_before = row["fixedHidden"]
        # A component override alone was lost on map reload. Invisible
        # champagne blocked walking even with no furniture or New Year.
        meshes = [a.static_mesh_component for a in tagged("new-year:part") if isinstance(a, u.StaticMeshActor)]
        assert len(meshes) > 8  # four glasses, four fills, plus firework shells
        for mesh in meshes:
            assert str(mesh.get_collision_profile_name()) == "NoCollision", mesh.get_path_name()
            assert mesh.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION, mesh.get_path_name()
        result["nonBlockingMeshes"] = len(meshes)
        for pick in get(year, "Picks"):
            shape = pick.get_component_by_class(u.BoxComponent)
            assert shape.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN) == u.CollisionResponseType.ECR_IGNORE
            assert shape.get_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY) == u.CollisionResponseType.ECR_BLOCK
        yield from photograph("countdown")
        year.set_editor_properties({"Holding": 0, "FluteState": [1, 2, 0, 0]})
        toggle(True)
        yield from wait(2.0)
        row = snapshot("offAtMidnight")
        assert len(row["hiddenLamps"]) == len(lamps) and row["fixedHidden"] == fixed_before and get(tube, "IsOn"), row
        assert not any(row["tv"]) and not row["glasses"] and not row["glassPicks"], row
        assert get(year, "Holding") == -1 and not any(get(year, "FluteState"))
        # On the dark floor, check the exact same view again after a
        # player turn. Distinguish stale temporal samples from visible rugs.
        yield from photograph("hidden-still")
        pc.set_control_rotation(u.Rotator(yaw=104, pitch=-8, roll=0))
        yield from wait(.6)
        pc.set_control_rotation(u.Rotator(yaw=-76, pitch=-8, roll=0))
        yield from wait(2)
        yield from photograph("hidden")
        shows = get(year, "Shows")
        clock(1, 1, .001)
        yield from wait(.6)
        row = snapshot("fireworks")
        assert row["phase"] == 2 and get(year, "Shows") == shows + 1 and not row["glasses"] and not any(row["tv"]), row
        toggle(False)
        yield from wait(2.0)
        row = snapshot("glassesBack")
        assert row["hiddenLamps"] == lamps_before and get(tube, "IsOn"), row
        assert row["glasses"] == row["glassPicks"] == 4, row
        yield from photograph("restored")

        # #3409: the capsule sweep past the old table also hit a hidden
        # Santa part. Only the visiting figure should take a sight trace.
        santa = actor("santa:l1007")
        parts = [a for a in tagged("santa:part") if isinstance(a, u.StaticMeshActor)]

        def blockers():
            return [a.get_name() for a in parts if a.get_actor_enable_collision()
                    and a.static_mesh_component.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
                    and a.static_mesh_component.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN)
                    == u.CollisionResponseType.ECR_BLOCK]

        assert parts and not blockers(), blockers()
        eye = pc.player_camera_manager.get_camera_location()
        pawn.set_actor_location(pawn.get_actor_location() + u.Vector(377, 905, 150) - eye, False, True)
        pc.set_control_rotation(u.Rotator(yaw=90, pitch=-12, roll=0))
        clock(12, 24, 15.5)
        yield from wait(1)
        assert get(santa, "State") == 1 and get(santa, "TvLocked") and not blockers(), blockers()
        body = get(santa, "BodyMesh")
        assert body.get_collision_enabled() == u.CollisionEnabled.QUERY_ONLY
        assert body.get_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY) == u.CollisionResponseType.ECR_BLOCK
        toggle(True)
        yield from wait(.8)
        assert not get(santa, "TvLocked") and not get(get(santa, "Tv"), "Powered") and not blockers(), blockers()
        assert get(santa, "State") == 0 and all(get(a, "hidden") for a in get(santa, "Parts"))
        toggle(False)
        yield from wait(.8)
        assert get(santa, "State") == 1 and get(santa, "TvLocked") and not blockers()
        clock(12, 24, 21.5)
        yield from wait(.8)
        assert get(santa, "State") == 0 and not blockers(), blockers()
        result["santaParts"] = len(parts)
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
    (OUT / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log("LUNDEN_FURNITURE_MEDIA_OK")
