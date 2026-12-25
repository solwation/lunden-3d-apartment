"""#2355: the shark fin carried and saved (the web's #1769: src/shark.js SharkFin, src/fishing.js landShark / addFin, keep.js `fins`).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_shark_fin.

PIE on L_Lunden at 13:00, on the bank by the road bridge, real E and F keys where the web has them:
1. The station's LandShark (the rod's landed shark, river_fishing_shark.py; the room's verdict: test_river_shark.py) puts a fin
   into the hand with the web's words, counts `sharkFin` and records the shark's Djurbok card; the fin is the swimming fin's
   mesh at SHARK.fin (shark-contract.json fin.meshScale). The landing press does not lay it down again.
2. Another place stows it (hidden, carried) and its own place takes it out again.
3. E aimed at the ground puts it down on the bank (lying on its side: fin.rest); a second fin (AddFin) comes into the hand
   and goes into a place.
4. PIE stops and starts with the same profile: the first fin lies where it lay, the second is in its place, both with their
   serial numbers; E takes the first one again.
5. Fishing.addFin's limit: with SHARK.keepFins fins in the world, a new one reuses the oldest lying about (not one in the hand
   or a place).
6. Both landings (the rod's LandShark in 1 and the harpoon's LandSpearedShark) play onSharkCatch's pling once (2D).
Saved/SharkFin2355/result.json and pictures; logs LUNDEN_SHARK_FIN_OK.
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
from pie_input import press_counted
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/SharkFin2355"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
SLOT_KEYS = ("F1", "F2", "F3", "F4", "F6")
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
BESTIARY = "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"
u.AutomationScheduler.set_latent_command_timeout(500)


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    OUT.mkdir(parents=True, exist_ok=True)
    m = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = m["interaction"]["riverFishing"]
    shark = json.loads((TOOLS / "shark-contract.json").read_text(encoding="utf-8"))
    fin_c = shark["fin"]
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": []}
    state = {}
    deadline = time.monotonic() + 400
    u.EditorLoadingAndSavingUtils.load_map(MAP)
    original = save_isolation.isolate()

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Shark fin test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        u.log(f"LUNDEN_SHARK_FIN_CHECK {label}: {bool(ok)} {details}")
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = WORLDS.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            station = u.GameplayStatics.get_all_actors_with_tag(game, "river-fishing:station") if game else []
            if pawn and station:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                if hands and hands[0].get_editor_property("HomeReady") and station[0].get_editor_property("FinLoaded"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), station=station[0])
        for sky in u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")):
            for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():  # (daylight for the pictures, as test_harpoon)
                sky.set_editor_property(name, value)
        yield from seconds(.4)

    def stop():
        LEVELS.editor_request_end_play()
        while WORLDS.get_game_world():
            yield from wait()

    def press(key="E"):
        pc, game = state["pc"], state["game"]
        if key == "E":
            yield from press_counted(game, pc, log=result.setdefault("retries", []))
        else:
            u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(.35)

    def look(point):
        pc = state["pc"]
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(.15)

    def ground(where):
        hit = u.SystemLibrary.line_trace_single(state["game"], where + u.Vector(0, 0, 150), where - u.Vector(0, 0, 400),
                                              u.TraceTypeQuery.ECC_VISIBILITY, True, [state["pawn"]], u.DrawDebugTrace.NONE, True)
        hit = hit[-1] if isinstance(hit, tuple) else hit
        return hit.to_tuple()[5]

    def stand(where):
        pawn = state["pawn"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        z = ground(where).z
        pawn.set_actor_location(u.Vector(where.x, where.y, z + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(.35)

    def st(name):
        return state["station"].get_editor_property(name)

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def carried(thing):
        hand = state["hand"]
        actors, items = list(hand.get_editor_property("SlotActors")), list(hand.get_editor_property("SlotItems"))
        return any(a == thing and items[i] >= 0 for i, a in enumerate(actors))

    def notice():
        return st("Notice") if st("NoticeUntil") > u.GameplayStatics.get_time_seconds(state["game"]) else ""

    def counters():
        stats = state["pc"].get_component_by_class(u.load_class(None, STATS))
        return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()}

    def card():
        book = state["pc"].get_component_by_class(u.load_class(None, BESTIARY))
        try:
            return str(book.call_method("Describe", ("fish:shark",)))
        except Exception:  # (no Describe: the record itself is checked through the save below)
            return None

    def picture(name):
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    try:
        yield from play()
        fins = list(st("Fins"))
        check("SHARK.keepFins fins stand ready, unused and hidden", len(fins) == len(fin_c["ids"]) and not any(st("FinUsed"))
              and all(f.get_editor_property("hidden") for f in fins), count=len(fins))
        check("each is the swimming fin's mesh at SHARK.fin", all(abs(f.get_actor_scale3d().z - fin_c["meshScale"]) < 1e-3
              and f.static_mesh_component.static_mesh.get_name() == "river-fish-shark-fin" for f in fins))
        before = counters()
        plings = st("SharkPlings")
        sound = st("SharkPling")
        check("the catch's pling is onSharkCatch's sfx.pling(null, 0.8), baked without attenuation",
              sound is not None and sound.get_name() == "SW_LundenSharkPling" and sound.get_editor_property("attenuation_settings") is None,
              sound=str(sound))
        # 1. the rod's landed shark: the fin in the hand
        spot = u.Vector(*spec["castSpotCm"])
        bank = spot - u.Vector(0, 435, -65)
        yield from stand(bank)
        state["station"].call_method("LandShark")
        yield from seconds(.3)
        a = held()
        check("LandShark puts a fin into the hand with the web's words", a in fins and st("FinUsed")[fins.index(a)]
              and shark["texts"]["landed"] in notice(), held=str(a), notice=notice())
        after = counters()
        check("it counts sharkFin (the score's first reward)", after.get("sharkFin", 0) == before.get("sharkFin", 0) + 1,
              before=before.get("sharkFin"), after=after.get("sharkFin"))
        check("the landing plings once", st("SharkPlings") == plings + 1, plings=st("SharkPlings"))
        result["card"] = card()
        yield from seconds(.8)
        check("the landing press does not lay it down", held() == a)
        yield from look(state["pc"].player_camera_manager.get_camera_location() + u.Vector(200, 0, -93))  # (east, 25 degrees down: the web view)
        yield from picture("unreal-fin-in-hand")
        # 2. stowed and out again
        slots = list(state["hand"].get_editor_property("SlotItems"))
        own = state["hand"].get_editor_property("ActiveSlot")
        other = next(i for i, v in enumerate(slots) if v < 0 and i != own)
        yield from press(SLOT_KEYS[other])
        check("another place stows the fin (hidden, carried)", held() is None and a.get_editor_property("hidden") and carried(a))
        yield from press(SLOT_KEYS[own])
        check("its place takes it out again", held() == a)
        yield from seconds(.6)  # (a thing just taken ignores a use for river_fishing_keep.SETTLE s, as a catch)
        # 3. put down on the bank
        # (a dry, walkable spot within reach: the hand's OutdoorSpot, hand_place.py; the bank slopes into the river)
        eye = state["pc"].player_camera_manager.get_camera_location()
        tried = []
        for k in range(16):
            turn = math.radians(22.5 * k)
            target = ground(eye + u.Vector(math.cos(turn), math.sin(turn), 0) * (120 if k < 8 else 90))
            yield from look(target)
            yield from seconds(.2)
            valid = state["hand"].get_editor_property("PlaceValid")
            tried.append([k, valid])
            if valid:
                break
        result["placeTries"] = tried
        yield from press()
        lying = a.get_actor_location()
        check("E on the ground puts it down on the bank", held() is None and not a.get_editor_property("hidden")
              and (lying - target).length() < 80, at=list(lying.to_tuple()), target=list(target.to_tuple()), held=str(held()), tried=tried)
        up = a.get_actor_up_vector()
        check("it lies on its side (fin.rest)", abs(up.z) < 0.3, up=list(up.to_tuple()))
        yield from look(state["pc"].player_camera_manager.get_camera_location() + u.Vector(200, 0, -93))
        yield from picture("unreal-fin-on-bank")
        state["station"].call_method("AddFin", (True,))
        yield from seconds(.3)
        b = held()
        check("a second fin comes into the hand", b in fins and b != a, held=str(b))
        yield from seconds(.6)
        slots = list(state["hand"].get_editor_property("SlotItems"))
        own = state["hand"].get_editor_property("ActiveSlot")
        other = next(i for i, v in enumerate(slots) if v < 0 and i != own)
        yield from press(SLOT_KEYS[other])
        check("it goes into a place", held() is None and carried(b))
        ia, ib = fins.index(a), fins.index(b)
        ids = list(st("FinId"))
        saved_before = {"aAt": list(lying.to_tuple()), "ids": ids, "used": list(st("FinUsed"))}
        result["beforeRestart"] = saved_before
        # 4. the same profile again
        yield from seconds(1.2)
        yield from stop()
        yield from play()
        fins = list(st("Fins"))
        a, b = fins[ia], fins[ib]
        again = {"aAt": list(a.get_actor_location().to_tuple()), "ids": list(st("FinId")), "used": list(st("FinUsed"))}
        result["afterRestart"] = again
        check("both fins come back with their serial numbers", again["used"] == saved_before["used"] and again["ids"] == saved_before["ids"],
              again=again)
        check("the first lies where it lay, the second is in its place", math.dist(again["aAt"], saved_before["aAt"]) < 2
              and not a.get_editor_property("hidden") and carried(b))
        yield from stand(bank)
        yield from look(a.get_actor_location() + u.Vector(0, 0, 10))
        yield from press()
        check("E takes the first one again", held() == a, held=str(held()))
        # 5. the limit: a third fin, put down; a fourth reuses the oldest lying about (the third: a in the hand, b in a place)
        yield from seconds(.6)
        state["station"].call_method("AddFin", (False,))
        yield from seconds(.3)
        used = list(st("FinUsed"))
        c = next((f for i, f in enumerate(fins) if used[i] and f not in (a, b)), None)
        check("a third fin is laid at the feet, on its side", c is not None and not c.get_editor_property("hidden") and held() == a
              and abs(c.get_actor_up_vector().z) < 0.3, up=list(c.get_actor_up_vector().to_tuple()) if c else None)
        ic = fins.index(c)
        id_c = st("FinId")[ic]
        state["station"].call_method("AddFin", (False,))
        yield from seconds(.3)
        check("a fourth reuses the oldest one lying about (not the held or stowed one)",
              all(st("FinUsed")) and st("FinId")[ic] > id_c and held() == a and carried(b), ids=list(st("FinId")))
        plings = st("SharkPlings")
        state["station"].call_method("LandSpearedShark")  # (the harpoon's fin at the feet: onSharkCatch too)
        yield from seconds(.3)
        check("the harpoon's landing plings once too", st("SharkPlings") == plings + 1, plings=st("SharkPlings"))
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_SHARK_FIN_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, WORLDS)
