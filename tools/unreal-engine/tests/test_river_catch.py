"""#2697: kept catches in the ordinary hand, saved with the player and cooked in the pan by the web's rules.

Two catches are kept (the station's Keep, as LandCatch does after a struck bite: a roach and a perch with their river
fish's species and caught length). With real E, F1-F6 and the mouse: the roach goes into a place of the inventory and out
again, the perch is put down on the bank; PIE stops and starts again with the same profile: both are back (the roach in
its place, the perch where it lay) with the same identity. In the kitchen the pan is taken out of its drawer, stood on the
hob and the hob switched on (as test_hob does); E with the raw roach and nothing to put it on says it is raw; E on the pan
lays it in; it fries at cookRate('caughtFish', 'pan') to cooked, its tint following CaughtFish.paint
(tools/unreal-engine/fishing-contract.json); taken out it stops; four bites eat it. Saved/RiverCatch2697/result.json and
pictures; logs LUNDEN_RIVER_CATCH_OK.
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
OUT = PROJECT / "Saved/RiverCatch2697"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
FLOOR = 0.0  # L1007's floor (test_hob.py)
SLOT_KEYS = ("F1", "F2", "F3", "F4", "F6")
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    OUT.mkdir(parents=True, exist_ok=True)
    m = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec, hob_spec = m["interaction"]["riverFishing"], m["interaction"]["hob"]
    contract = json.loads((TOOLS / "fishing-contract.json").read_text(encoding="utf-8"))
    keep = contract["keep"]
    names = [s["name"] for s in spec["species"]]
    roach_id = next(f["id"] for f in contract["fish"] if f["species"] == "mört")
    perch_id = next(f["id"] for f in contract["fish"] if f["species"] == "abborre")
    weather = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": []}
    state = {}
    deadline = time.monotonic() + 420
    u.EditorLoadingAndSavingUtils.load_map(MAP)
    original = save_isolation.isolate()

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("River catch test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        u.log(f"LUNDEN_RIVER_CATCH_CHECK {label}: {bool(ok)} {details}")
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def tagged(tag):
        found = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        return found[0] if len(found) == 1 else None

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = WORLDS.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            station = u.GameplayStatics.get_all_actors_with_tag(game, "river-fishing:station") if game else []
            if pawn and station:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                if hands and hands[0].get_editor_property("HomeReady") and station[0].get_editor_property("KeepLoaded"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), station=station[0])
        state["hob"] = tagged("lunden:hob")
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 1)
        yield from seconds(.4)

    def stop():
        LEVELS.editor_request_end_play()
        while WORLDS.get_game_world():
            yield from wait()

    def press(key="E"):
        pc, game = state["pc"], state["game"]
        if key == "E":  # #3258: a one-tick console E can be lost (the perch's put-down was); pressed until counted
            yield from press_counted(game, pc, log=result.setdefault("retries", []))
        else:  # (the places' F keys are read in the hand's own tick, not by the use dispatcher)
            u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(.35)

    def look(point):
        pc = state["pc"]
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(.15)

    def stand(where, z=None):
        pawn = state["pawn"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        if z is None:
            hit = u.SystemLibrary.line_trace_single(state["game"], where + u.Vector(0, 0, 120), where - u.Vector(0, 0, 400),
                                                  u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True)
            hit = hit[-1] if isinstance(hit, tuple) else hit
            z = hit.to_tuple()[5].z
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

    def identity(k):
        return {f: st(v)[k] for f, v in (("used", "KeptUsed"), ("species", "KeptSpecies"), ("cm", "KeptCm"), ("cook", "KeptCook"),
                                          ("bites", "KeptBites"), ("pan", "KeptPan"), ("id", "KeptId"))}

    def tint(k):
        mid = st("KeptMids")[k]
        name = st("TintParam")
        get = getattr(mid, "get_vector_parameter_value", None) or getattr(mid, "k2_get_vector_parameter_value", None)
        c = get(name) if get else u.MaterialEditingLibrary.get_material_instance_vector_parameter_value(mid, name)
        return [c.r, c.g, c.b]

    def surface(k):
        mid = st("KeptMids")[k]
        get = getattr(mid, "get_scalar_parameter_value", None) or getattr(mid, "k2_get_scalar_parameter_value")
        return [round(get(st("RoughParam")), 4), round(get(st("MetalParam")), 4)]

    def expected_surface(species, cook):
        look = keep["species"][species]["looks"][0 if cook <= 0 else 1]
        return [look["roughness"], look["metalness"]]

    def expected_tint(species, cook):
        lum = keep["species"][species]["lum"]
        k = keep["skin"] / max(.15, lum)
        g, ch = keep["goldenLinear"], keep["charLinear"]
        if cook < keep["done"]:
            return [1 + (g[n] * k - 1) * cook / keep["done"] for n in range(3)]
        a = min(1, (cook - keep["done"]) / (keep["burn"] - keep["done"]))
        return [(g[n] + (ch[n] - g[n]) * a) * k for n in range(3)]

    def picture(name):
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    try:
        # 1. two catches kept by the station (the bite itself: test_river_fishing.py), on the bank by the road bridge
        yield from play()
        spot = u.Vector(*spec["castSpotCm"])
        yield from stand(spot - u.Vector(0, 435, -65))
        state["station"].call_method("Keep", (roach_id,))
        yield from seconds(.3)
        kept = list(st("Kept"))
        roach = held()
        check("the landed roach is a kept catch in the hand", roach in kept, held=str(roach))
        r = kept.index(roach)
        want = contract["fish"][roach_id]
        check("its identity is the river fish's: species and caught length", identity(r)["species"] == names.index("mört")
              and identity(r)["cm"] == want["cm"] and identity(r)["cook"] == 0 and identity(r)["bites"] == 0, identity=identity(r))
        check("its own species model at its length, raw-white", roach.static_mesh_component.static_mesh == st("SpeciesMeshes")[names.index("mört")]
              and abs(roach.get_actor_scale3d().y - want["cm"] / 100) < 1e-4
              and max(abs(a - b) for a, b in zip(tint(r), [1, 1, 1])) < 1e-3
              and surface(r) == expected_surface(names.index("mört"), 0), tint=tint(r), surface=surface(r))
        yield from picture("unreal-kept-roach-in-hand")
        # stow it: another (empty) place, then its own again
        slots = list(state["hand"].get_editor_property("SlotItems"))
        own = state["hand"].get_editor_property("ActiveSlot")
        other = next(i for i, v in enumerate(slots) if v < 0 and i != own)
        yield from press(SLOT_KEYS[other])
        check("selecting another place stows the roach (hidden, carried)", held() is None and roach.get_editor_property("hidden")
              and carried(roach))
        yield from press(SLOT_KEYS[own])
        check("its place takes it out again", held() == roach)
        # a second catch: the roach goes into a free place, the perch comes into the hand
        state["station"].call_method("Keep", (perch_id,))
        yield from seconds(.3)
        perch = held()
        p = kept.index(perch) if perch in kept else -1
        check("the perch is kept in another catch and the roach stays carried", p >= 0 and p != r
              and carried(roach), perch=p)
        # into the kitchen: the perch is put down on the worktop beside the hob (the hand's E)
        hob = state["hob"]
        worktop = hob.get_editor_property("PanOnHobLocation") + u.Vector(0, 75, 0)
        yield from stand(u.Vector(430, worktop.y, 0), FLOOR)
        yield from look(worktop)
        yield from press()
        lying = perch.get_actor_location()
        check("the perch is put down on the worktop", held() is None and not perch.get_editor_property("hidden")
              and (lying - worktop).length() < 60, at=[lying.x, lying.y, lying.z])
        yield from picture("unreal-kept-perch-on-worktop")
        before = {"roach": identity(r), "perch": identity(p), "perchAt": [lying.x, lying.y, lying.z]}
        result["beforeRestart"] = before
        # 2. the same profile again
        yield from seconds(1.2)
        saved = u.GameplayStatics.load_game_from_slot("LundenSave", 0)
        if saved:
            homes = {str(k): v for k, v in saved.get_editor_property("HomeTransforms").items()}
            result["saved"] = {"homes": [k for k in homes if "kept" in k], "inventory": {str(k): str(v) for k, v in saved.get_editor_property("InventorySlots").items()},
                               "kitchen": {str(k): v for k, v in saved.get_editor_property("KitchenValues").items() if "fishing" in str(k)}}
            u.log("LUNDEN_RIVER_CATCH_SAVED " + json.dumps(result["saved"], ensure_ascii=False))
        yield from stop()
        yield from play()
        roach, perch = st("Kept")[r], st("Kept")[p]
        again = {"roach": identity(r), "perch": identity(p), "perchAt": list(perch.get_actor_location().to_tuple())}
        result["afterRestart"] = again
        check("both catches come back with the same identity", again["roach"] == before["roach"] and again["perch"] == before["perch"], again=again)
        check("the roach is in its place, the perch where it lay on the worktop",
              carried(roach)
              and math.dist(again["perchAt"], before["perchAt"]) < 2 and not perch.get_editor_property("hidden"))
        check("the look comes back too", abs(perch.get_actor_scale3d().y - before["perch"]["cm"] / 100) < 1e-4
              and perch.static_mesh_component.static_mesh == st("SpeciesMeshes")[names.index("abborre")])
        # 3. the kitchen: the pan out of its drawer onto the hob, switched on (test_hob.py's way)
        hob = state["hob"]  # (the new world's)
        h = lambda name: hob.get_editor_property(name)  # noqa: E731
        drawer = tagged("interact:" + hob_spec["pan"]["drawer"])
        front = tagged("storage-use:" + hob_spec["pan"]["drawer"])
        pan = h("Pan")

        def use(at, x=430):
            yield from stand(u.Vector(x, at.y, 0), FLOOR)
            yield from look(at)
            yield from press()
        yield from use(front.get_actor_location(), 400)
        yield from seconds(.8)
        yield from use(pan.get_actor_location() + u.Vector(0, 0, 2), 400)
        check("the pan is taken out of its drawer", held() == pan, held=str(held()))
        glass = h("HobBox").get_actor_location() + u.Vector(18, 14, 0)
        yield from use(glass)
        check("the pan stands on the hob", held() is None and (pan.get_actor_location() - h("PanOnHobLocation")).length() < 1)
        yield from use(glass)
        check("the hob is switched on", h("HobOn"))
        # the roach out of its place; raw, it cannot be eaten
        slots = state["hand"].get_editor_property("SlotItems")
        slot = next(i for i, a in enumerate(state["hand"].get_editor_property("SlotActors")) if a == roach and slots[i] >= 0)
        yield from press(SLOT_KEYS[slot])
        check("the roach is taken out of its place in the kitchen", held() == roach)
        yield from seconds(.6)  # (a catch just taken ignores a use for river_fishing_keep.SETTLE s)
        yield from look(state["pc"].player_camera_manager.get_camera_location() + u.Vector(0, 0, 500))
        yield from press()
        check("raw, a bite is refused", held() == roach and identity(r)["bites"] == 0 and keep["rawWords"] in notice(), notice=notice())
        # into the pan
        yield from use(h("PanBox").get_actor_location())
        check("E on the pan lays the roach in it", held() is None and identity(r)["pan"]
              and (roach.get_actor_location() - pan.get_actor_location()).length() < 12, identity=identity(r))
        yield from seconds(.3)
        check("it rides with the pan", roach.get_attach_parent_actor() == pan)
        start, t0 = identity(r)["cook"], u.GameplayStatics.get_time_seconds(state["game"])
        yield from seconds(2)
        fried, spent = identity(r)["cook"] - start, u.GameplayStatics.get_time_seconds(state["game"]) - t0
        # (per elapsed game second; at 2-3 fps the tick's own sample may be one frame apart from the test's)
        frame = u.GameplayStatics.get_world_delta_seconds(state["game"])
        check("it fries at cookRate('caughtFish', 'pan')", abs(fried - keep["panRate"] * spent) <= keep["panRate"] * (frame + .05),
              perSecond=fried / spent, seconds=spent)
        yield from picture("unreal-roach-frying")
        u.GameplayStatics.set_global_time_dilation(state["game"], 4)
        while identity(r)["cook"] < keep["done"] + 2:
            yield from wait()
        u.GameplayStatics.set_global_time_dilation(state["game"], 1)
        cook = identity(r)["cook"]
        want_tint = expected_tint(names.index("mört"), cook)
        check("cooked, its tint and surface are CaughtFish.paint's", max(abs(a - b) for a, b in zip(tint(r), want_tint)) < 2e-3
              and surface(r) == expected_surface(names.index("mört"), cook), cook=cook, tint=tint(r), want=want_tint, surface=surface(r))
        yield from picture("unreal-roach-fried")
        # a second catch into the busy pan is refused (main.js fryCatch)
        yield from use(perch.get_actor_bounds(False)[0])
        check("the perch is taken from the worktop", held() == perch, held=str(held()))
        yield from seconds(.6)
        yield from use(h("PanBox").get_actor_location())
        check("a second catch into the busy pan is refused", held() == perch and not identity(p)["pan"] and keep["busyWords"] in notice(),
              notice=notice())
        yield from use(worktop)
        check("the perch goes back on the worktop", held() is None and not perch.get_editor_property("hidden"))
        yield from use(roach.get_actor_location())
        stopped = identity(r)["cook"]
        yield from seconds(1)
        check("taken out of the pan it stops cooking", held() == roach and not identity(r)["pan"] and identity(r)["cook"] == stopped)
        # four bites eat it
        yield from look(state["pc"].player_camera_manager.get_camera_location() + u.Vector(0, 0, 500))
        lengths = []
        for n in range(keep["bites"]):
            yield from press()
            lengths.append(roach.get_actor_scale3d().x)
        counted = {str(key): int(value) for key, value in state["pc"].get_component_by_class(u.load_class(None, "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C")).call_method("LoadStats").get_editor_property("Counters").items()}
        check("#2876: the eaten catch counts", counted.get("fishEaten") == 1, eaten=counted.get("fishEaten"))
        check("four bites eat it up, each shortening it", held() is None and not identity(r)["used"] and roach.get_editor_property("hidden")
              and lengths[0] < want["cm"] / 100, lengths=lengths)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_CATCH_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if state.get("game"):
            u.GameplayStatics.set_global_time_dilation(state["game"], 1)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, WORLDS)
