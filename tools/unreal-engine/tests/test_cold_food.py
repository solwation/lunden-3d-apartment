"""#2847: the chicken and the beers in the fridge are taken, put down and put back like the remote, in PIE on L_Lunden.

1. The fridge opened with E; the chicken taken from its middle shelf, put down on the worktop, taken again and put back with
   E at its home (src/chicken.js: a Holdable whose home is fridge.shelfSpot).
2. The same for the first beer on the top shelf (src/beercan.js, the web's "ställa tillbaka … i kylskåpet").
3. The freezer opened; E on the fish finger pack takes one finger (FishTaken 1), a second E with it in the hand puts it back
   (src/fishfingers.js press / putIn); a finger put down on the worktop makes the pack refuse another.
4. #2848: the fridge's and freezer's doors sound like src/audio.js fridge; the door alarm (FRIDGE_ALARM from src/config.js,
   its wait shortened here to 1 s) beeps every `every` s while the door stands open and stops when it is shut.
Copy to Content/Python and run with filter Editor.Python.Lunden.test_cold_food (-RenderOffScreen for the pictures).
Run it with run-tests.ps1 -FixedFps 20 (#2341: in real time a key press was lost on a loaded machine).
The test owns a temporary save profile and puts the previous local save files back even on failure.
"""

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
carry = {i["id"]: i for i in measurements["interaction"]["carry"]["items"]}
FRIDGE = measurements["interaction"]["drinks"]["fridgeDoor"]
FREEZER = next(s["front"] for s in measurements["interaction"]["carry"]["stores"] if s["id"] == "freezer")
FISH = measurements["interaction"]["hob"]["fish"]
WORKTOP = u.Vector(*measurements["interaction"]["hob"]["pan"]["onHob"]["location"]) + u.Vector(0, 75, 0)  # test_hob's worktop
THINGS = ("furn_fridge_chicken", "furn_fridge_beer_0")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "checks": []}
    out = project / "Saved" / "ColdFood2847"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 250
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The cold food test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        # (#2341: and at least 10 frames: after a hitch one frame alone can span the whole wait)
        end, frames = u.GameplayStatics.get_time_seconds(game) + duration, 0
        while u.GameplayStatics.get_time_seconds(game) < end or frames < 10:
            frames += 1
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def actor(tag):
        actors = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(actors) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(actors)}")
        return actors[0]

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                if hands and hands[0].get_editor_property("HomeReady"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller())
        if capture_enabled:
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
        yield from seconds(0.3)

    def stand(target, where):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], FLOOR + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def press(key="E"):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(0.35)

    def use(target, where):
        yield from stand(target, where)
        yield from press()

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(file):
        if not capture_enabled:
            return
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    try:
        yield from play()
        fridge = actor("interact:" + FRIDGE)
        for n, thing_id in enumerate(THINGS):
            grab = actor("carry:" + thing_id)
            thing = grab.get_attach_parent_actor()
            home = thing.get_actor_location()
            front = (home.x, home.y - 110)
            if not fridge.get_editor_property("TargetOpen"):
                yield from use(actor("storage-use:" + FRIDGE).get_actor_location(), front)
                yield from seconds(0.9)
            check(f"{thing_id}: the fridge is open", fridge.get_editor_property("TargetOpen"))
            if n == 0:
                yield from stand(home, front)
                yield from picture("fridge-open")
            yield from use(grab.get_actor_location(), front)
            check(f"{thing_id} is taken from the fridge", held() == thing, aimed=str(state["hand"].get_editor_property("HitActor")))
            yield from picture(f"{thing_id}-held")
            yield from use(WORKTOP, (430, WORKTOP.y))
            down = thing.get_actor_location()
            check(f"{thing_id} is put down on the worktop", held() is None and abs(down.z - WORKTOP.z) < 40 and (down - home).length() > 30,
                  at=[down.x, down.y, down.z], held=str(held()), hit=str(state["hand"].get_editor_property("HitActor")),
                  valid=state["hand"].get_editor_property("PlaceValid"), worktop=[WORKTOP.x, WORKTOP.y, WORKTOP.z])
            yield from use(grab.get_actor_location(), (430, WORKTOP.y))
            check(f"{thing_id} is taken again from the worktop", held() == thing)
            if not fridge.get_editor_property("TargetOpen"):
                yield from use(actor("storage-use:" + FRIDGE).get_actor_location(), front)
                yield from seconds(0.9)
            yield from use(home, front)
            back = thing.get_actor_location()
            check(f"E at its place puts {thing_id} back in the fridge", held() is None and (back - home).length() < 3,
                  at=[back.x, back.y, back.z], home=[home.x, home.y, home.z])
        # 3. the fish finger pack in the freezer
        hob = actor("lunden:hob")
        pack = u.Vector(*FISH["packPick"]["centre"])
        finger = hob.get_editor_property("Fish")
        front = (pack.x, pack.y - 110)
        freezer = actor("interact:" + FREEZER)
        if not freezer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + FREEZER).get_actor_location(), front)
            yield from seconds(0.9)
        check("the freezer is open", freezer.get_editor_property("TargetOpen"), hit=str(state["hand"].get_editor_property("HitActor")),
              tags=[str(t) for t in state["hand"].get_editor_property("HitActor").tags] if state["hand"].get_editor_property("HitActor") else None,
              used=state["hand"].get_editor_property("LastUse"), now=u.GameplayStatics.get_time_seconds(state["game"]), held=str(held()))
        check("a fresh profile: the pack is full", hob.get_editor_property("FishTaken") == 0 and not hob.get_editor_property("FishOut"))
        yield from use(pack, front)
        check("E on the pack takes a fish finger", held() == finger and hob.get_editor_property("FishTaken") == 1
              and hob.get_editor_property("FishOut"), refusal=hob.get_editor_property("LastRefusal"))
        yield from picture("fish-finger-held")
        yield from use(pack, front)
        check("E on the pack with the finger puts it back", held() is None and hob.get_editor_property("FishTaken") == 0
              and not hob.get_editor_property("FishOut") and all(p.get_editor_property("hidden") for p in hob.get_editor_property("FishParts")))
        yield from seconds(0.5)
        yield from use(pack, front)
        check("E on the pack takes it again", held() == finger, refusal=hob.get_editor_property("LastRefusal"),
              taken=hob.get_editor_property("FishTaken"), out=hob.get_editor_property("FishOut"))
        yield from use(actor("storage-use:" + FREEZER).get_actor_location(), front)  # (its open door stands in front of the worktop)
        yield from seconds(0.9)
        check("the freezer is shut again with the finger in the hand, unbitten (E on a front is not a bite)",
              not freezer.get_editor_property("TargetOpen") and held() == finger,
              open=freezer.get_editor_property("TargetOpen"), held=str(held()))
        yield from use(WORKTOP, (430, WORKTOP.y))
        down = finger.get_actor_location()
        check("the finger is put down on the worktop", held() is None and hob.get_editor_property("FishOut"),
              held=str(held()), at=[down.x, down.y, down.z], hit=[str(t) for t in state["hand"].get_editor_property("HitActor").tags] if state["hand"].get_editor_property("HitActor") else None, hitat=str(state["hand"].get_editor_property("HitActor").get_actor_location()) if state["hand"].get_editor_property("HitActor") else None,
              valid=state["hand"].get_editor_property("PlaceValid"), spot=str(state["hand"].get_editor_property("PlaceLocation")),
              hitpoint=str(state["hand"].get_editor_property("HitPoint")), refusal=hob.get_editor_property("LastRefusal"))
        yield from use(actor("storage-use:" + FREEZER).get_actor_location(), front)
        yield from seconds(0.9)
        hob.set_editor_property("LastRefusal", "")
        yield from use(pack, front)
        check("while one finger is out the pack refuses another", held() is None
              and hob.get_editor_property("LastRefusal") == "Lägg tillbaka fiskpinnen du har tagit först")
        # 4. the doors' sounds and the alarm
        import re
        config = (project.parents[1] / "src/config.js").read_text(encoding="utf-8")
        after, every = (float(v) for v in re.search(r"FRIDGE_ALARM = \{ after: ([0-9.]+), every: ([0-9.]+) \}", config).groups())
        check("the alarm keeps the web's FRIDGE_ALARM", hob.get_editor_property("AlarmAfter") == after
              and hob.get_editor_property("AlarmEvery") == every, after=hob.get_editor_property("AlarmAfter"))
        for door in (fridge, freezer):
            sounds = [door.get_editor_property(k).get_name() for k in ("OpenSound", "CloseSound")]
            check("a fridge door sounds like the web's fridge", sounds == ["SW_LundenFridgeOpen", "SW_LundenFridgeClose"], sounds=sounds)
        if freezer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + FREEZER).get_actor_location(), front)
        if not fridge.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + FRIDGE).get_actor_location(), (home.x, home.y - 110))
        yield from seconds(0.9)
        check("only the fridge stands open", fridge.get_editor_property("TargetOpen") and not freezer.get_editor_property("TargetOpen"))
        hob.set_editor_property("AlarmAfter", 1.0)
        beeps = hob.get_editor_property("Beeps")
        leds = list(hob.get_editor_property("FridgeLeds"))
        check("both doors have their alarm LED", len(leds) == 2, leds=len(leds))
        led = leds[[d.get_name() for d in hob.get_editor_property("FridgeLedDoors")].index(fridge.get_name())]
        reds = []

        def red(mid):
            for name in ("k2_get_vector_parameter_value", "get_vector_parameter_value"):
                if hasattr(mid, name):
                    return getattr(mid, name)("BaseColorFactor").r
            return u.MaterialEditingLibrary.get_material_instance_vector_parameter_value(mid, "BaseColorFactor").r
        end = u.GameplayStatics.get_time_seconds(state["game"]) + 1.2 + 2 * every
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            reds.append(red(led))
            yield from wait()
        rang = hob.get_editor_property("Beeps") - beeps
        check("the LED flashes red while it rings (fridge.js ledMat)", max(reds) > 0.9 and min(reds) < 0.1,
              high=max(reds), low=min(reds))
        check("the open door's alarm beeps every FRIDGE_ALARM.every s", 2 <= rang <= 3 and any(hob.get_editor_property("FridgeRinging")),
              beeps=rang)
        yield from use(actor("storage-use:" + FRIDGE).get_actor_location(), (home.x, home.y - 110))
        yield from seconds(1.0)
        beeps = hob.get_editor_property("Beeps")
        yield from seconds(0.8 + every)
        check("shut, the LED is dark", red(led) < 0.1)
        check("shut, it is quiet", hob.get_editor_property("Beeps") == beeps and not any(hob.get_editor_property("FridgeRinging")),
              open=[d.get_editor_property("TargetOpen") for d in (fridge, freezer)])
        hob.set_editor_property("AlarmAfter", after)
        u.log("LUNDEN_COLD_FOOD_OK " + json.dumps(result["checks"], ensure_ascii=False))
    finally:
        try:
            if editor.get_game_world():
                levels.editor_request_end_play()
                while editor.get_game_world():
                    yield from wait()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str, ensure_ascii=False) + "\n", encoding="utf-8")
