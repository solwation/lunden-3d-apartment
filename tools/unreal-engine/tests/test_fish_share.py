"""#2341: the fish fingers 'x<i>' in the shared room (main.js fishShare): another player's finger lying by the fryer with
its bites and cooking, the pack counted down for every finger out of the room's carton and up again for one put back,
ours taking the first free id when it leaves the pack, eaten as `used`, taken over by another player, and (#2341) another
player's finger lying by the fryer taken over by us with E. The script is
the launcher here: it feeds BPC_LundenSharedThings the Shared rows as the launcher writes them and reads what it sends."""

import json
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
manifest = json.loads((project / "Import/export-manifest.json").read_text(encoding="utf-8"))
hob_spec = measurements["interaction"]["hob"]
oven_spec = measurements["interaction"]["oven"]
freezer_tag = next(s["front"] for s in measurements["interaction"]["carry"]["stores"] if s["id"] == "freezer")
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden with the kitchen before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)
HEADER = "1\t\t-1\t-1\t7\t"  # a Shared table's first row, as the launcher writes it
SLOTS = 8  # fish_share.SLOTS
THINGS_BEFORE = 53  # the shared things before the fish fingers (0cae17acb); #2341's life items `z<i>` are not counted


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "exportHash": manifest["sourceHash"],
              "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved/FishShare2341"
    out.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 270
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The fish finger PIE test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}, aim: {result.get('lastAim')}")

    def actor(tag):
        actors = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(actors) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(actors)}")
        return actors[0]

    def ov(name):
        return state["oven"].get_editor_property(name)

    def hb(name):
        return state["hob"].get_editor_property(name)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:oven")
                hobs = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:hob")
                if hands and ovens and hobs and hands[0].get_editor_property("HomeReady") and ovens[0].get_editor_property("Hob"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), oven=ovens[0], hob=hobs[0])
        if capture_enabled:
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 1.0)
        yield from seconds(0.45)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def look(target, where):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], height + 3.4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def press():
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.45)

    def use(target, where):
        yield from look(target, where)
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None}
        yield from press()

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(name, target, where):
        if not capture_enabled:
            return
        yield from look(target, where)
        path = out / (name + ".png")
        path.unlink(missing_ok=True)
        with viewport_capture.scripted_look(state["pc"]):
            size = viewport_capture.request(state["game"], path, state["pc"])
            while not path.is_file():
                yield from wait()
        result.setdefault("pictures", {})[path.name] = viewport_capture.verify(path, size)

    try:
        yield from play()
        share = next(c for c in state["pawn"].get_components_by_class(u.ActorComponent)
                     if c.get_class().get_name() == "BPC_LundenSharedThings_C")
        u.SystemLibrary.clear_timer(share, "Sync")  # this script is the launcher's table now
        rows = {}

        def step(*more):
            for r in more:
                rows[r.split("\t")[1]] = r
            share.call_method("Step", ("\n".join([HEADER, "things\t1", *rows.values()]),))
            yield from seconds(0.3)

        def sent():
            return [str(x) for x in share.get_editor_property("Sent")]

        rev = [0]

        def row(wire, mode, at=None, data=None, used=False, mine=False):
            rev[0] += 1
            where = [f"{v:.3f}" for v in (at.x, at.y, at.z)] + ["0", "90", "0"] if at else []
            tail = [data] if data else (["used"] if used else [])
            return "\t".join(["th", wire, str(rev[0]), mode, "1" if mine else "0", "0", *where, *tail])

        def wire_of(item):
            ids = [str(i) for i in share.get_editor_property("ItemIds")]
            return str(share.get_editor_property("WireIds")[ids.index(item)])

        wires = [str(w) for w in share.get_editor_property("WireIds")]
        items = [str(i) for i in share.get_editor_property("ItemIds")]
        pools = [str(p) for p in share.get_editor_property("Pool")]
        result["sharedThings"] = len(wires)
        check("our fish finger is a pool without an id, and the room's x0 … x7 are view-only slots after the 53 things",
              len([w for w in wires if not w.startswith("z")]) == THINGS_BEFORE + 1 + SLOTS and wire_of("kitchen-fish-finger") == ""
              and pools[items.index("kitchen-fish-finger")] == "x"
              and all(f"x{i}" in wires for i in range(SLOTS)) and "x8" not in wires, count=len(wires))
        yield from step()  # the welcome: nothing out
        taken = hb("FishTaken")
        fish = hb("Fish")
        rooms = list(ov("FishRoom"))
        check("the slots are found and hidden", len(rooms) == SLOTS
              and all(p.get_editor_property("hidden") for p in ov("FishRoomParts")), rooms=len(rooms))

        # another player's finger lying in front of the fryer: one bite, cooked one and a half times golden
        worktop = 93.6  # cm: the worktop in front of the air fryer (test_fryer_fries)
        spot = u.Vector(522, 484, worktop + 0.2)  # (open worktop in front of the fryer)
        yield from step(row("x0", "world", spot, "{%22b%22:1,%22c%22:1.5}"))
        part = ov("FishRoomParts")[0]
        bites = oven_spec["fish"]["bites"]
        check("the room's finger lies there with its bite, out of our pack too",
              not part.get_editor_property("hidden") and (rooms[0].get_actor_location() - spot).length() < 0.5
              and abs(rooms[0].get_actor_scale3d().x - (1 - 1 / (bites + 0.5))) < 0.001 and hb("FishTaken") == taken + 1,
              taken=hb("FishTaken"), scale=rooms[0].get_actor_scale3d().x)
        yield from step(row("x2", "world", spot + u.Vector(-4, -6, 0), "{%22b%22:0,%22c%22:0.0}"))
        yield from picture("room-fish-fingers-by-the-fryer", spot + u.Vector(-2, -3, 0), (506, 458))
        check("a second one, raw and whole, counts the pack down again", hb("FishTaken") == taken + 2
              and abs(rooms[2].get_actor_scale3d().x - 1) < 0.001 and not ov("FishRoomParts")[2].get_editor_property("hidden"))
        # held by somebody else: not seen, out of the carton; eaten (home, used): not back; put back (home): back
        yield from step(row("x1", "held"))
        check("one held by another player is not seen and is out of our pack", ov("FishRoomParts")[1].get_editor_property("hidden")
              and hb("FishTaken") == taken + 3)
        yield from step(row("x1", "home", used=True))
        check("eaten by them it does not come back into our pack", hb("FishTaken") == taken + 3 and not ov("FishRoomOut")[1])
        yield from step(row("x2", "home"))
        check("put back into their carton it is back in ours", hb("FishTaken") == taken + 2
              and ov("FishRoomParts")[2].get_editor_property("hidden"))

        # ours out of the pack takes the first id the room has at home: x1 (x0 lies by the fryer)
        pack = u.Vector(*hob_spec["fish"]["packPick"]["centre"])
        front = (pack.x, pack.y - 110)
        freezer = actor("interact:" + freezer_tag)
        if not freezer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + freezer_tag).get_actor_location(), front)
            yield from seconds(0.7)
        yield from use(pack, front)
        check("E takes our fish finger out of the pack", held() == fish and hb("FishTaken") == taken + 3)
        yield from step()
        check("ours takes the room's first free id and tells it", wire_of("kitchen-fish-finger") == "x1"
              and "shared\tth\tx1\ttake" in sent(), sent=sent()[-4:])
        # what ours carries when it lies (fishShare.save): bites and cooking in eighths of the frying time
        state["oven"].set_editor_property("FishBitten", 1)
        state["oven"].set_editor_property("FishCook", oven_spec["fish"]["seconds"] * 0.5)
        told = str(state["oven"].call_method("ShareData", (fish,)))
        result["told"] = told
        check("ours is told as {b, c}", told in ("\t{%22b%22:1,%22c%22:0.5}",), told=told)
        state["oven"].set_editor_property("FishCook", 0.0)
        # eaten in two more bites: home, used up
        state["pc"].set_control_rotation(u.Rotator(0, 80, 0))
        yield from seconds(0.3)
        for _ in range(bites - 1):
            yield from press()
        check("the last bite eats it", held() is None and not hb("FishOut") and ov("FishEaten"))
        yield from step()
        own = [str(i) for i in share.get_editor_property("ItemIds")].index("kitchen-fish-finger")
        check("eaten, ours goes home used up", "shared\tth\tx1\thome\tused" in sent(), sent=sent()[-4:],
              local=str(share.call_method("LocalMode", (own,))), last=str(share.get_editor_property("LastMode")[own]),
              slots=list(state["hand"].get_editor_property("SlotItems")), index=share.get_editor_property("HandIndex")[own],
              other=share.get_editor_property("HeldByOther")[own], wire=wire_of("kitchen-fish-finger"),
              used=bool(state["oven"].call_method("ShareUsed", (fish,))))
        yield from step(row("x1", "home", mine=True))  # (the room's echo)

        # another one out keeps x1; another player takes it from us: it is theirs, shown by slot 1, and the count holds
        yield from use(pack, front)
        check("E takes the next fish finger", held() == fish and not ov("FishEaten"))
        yield from step()
        check("it keeps its id", wire_of("kitchen-fish-finger") == "x1" and sent()[-1] == "shared\tth\tx1\ttake", sent=sent()[-3:])
        before = hb("FishTaken")
        yield from step(row("x1", "held", mine=True))
        yield from step(row("x1", "held"))
        check("taken by another player it is out of our hand and pack, the id goes to the slot, the count holds",
              held() is None and not hb("FishOut") and wire_of("kitchen-fish-finger") == ""
              and ov("FishRoomOut")[1] and hb("FishTaken") == before, taken=hb("FishTaken"), before=before)
        yield from step(row("x1", "home"))
        check("they put it back into their carton: one more in ours", hb("FishTaken") == before - 1)

        # #2341: E with an empty hand on another player's finger lying by the fryer (x0: one bite, 1.5 x golden) takes it
        # over: ours becomes it there and takes its id; the pack's count stays (theirs was counted out already)
        before = hb("FishTaken")
        box = ov("FishRoomBoxes")[0]
        check("the room's lying finger can be aimed at", box.get_actor_enable_collision())
        yield from use(box.get_actor_location(), (506, 458))
        result["takeOverAim"] = result.get("lastAim")
        check("E takes the other player's finger over: ours in the hand with its bite and cooking, the slot empty",
              held() == fish and ov("FishBitten") == 1 and abs(ov("FishCook") - 1.5 * oven_spec["fish"]["seconds"]) < 0.01
              and hb("FishOut") and hb("FishTaken") == before and ov("FishRoomParts")[0].get_editor_property("hidden")
              and ov("FishTakenOver") == 1 and not box.get_actor_enable_collision(),
              held=str(held()), bitten=ov("FishBitten"), cook=ov("FishCook"), taken=hb("FishTaken"), before=before)
        yield from step()
        check("ours takes that finger's id and tells the take", wire_of("kitchen-fish-finger") == "x0"
              and "shared\tth\tx0\ttake" in sent() and ov("FishTakeOver") == -1, sent=sent()[-3:], wire=wire_of("kitchen-fish-finger"))
        yield from step(row("x0", "held", mine=True))
        check("the room's echo keeps it ours", held() == fish and wire_of("kitchen-fish-finger") == "x0")
        yield from look(spot, (505, 450))
        u.log("LUNDEN_FISH_SHARE_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            isolation.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
