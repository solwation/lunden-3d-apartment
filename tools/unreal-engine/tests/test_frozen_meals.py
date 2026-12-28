"""From the freezer to a warmed, eaten pizza with ordinary E presses, with a PIE restart in between (#2933,
build_frozen_meals.py BP_LundenFrozenMeals; src/cooking.js, src/microwave.js heatOne, src/frozenmealmodels.js).

Copy to Content/Python and run run-tests.ps1 -WithRhi with filter Editor.Python.Lunden.test_frozen_meals on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure. It sets the Billys box
down on the kitchen floor by moving it (carrying a box is test_storage's ground); every other step is an E press with the view
on its target.

1. A plate out of its cupboard onto the open microwave's turntable (as test_microwave).
2. The Billys box outside the freezer: E takes a wrapped pizza. E (no place) unwraps it; E again: "Pizzan är djupfryst – värm
   den först". It looks frosty.
3. E on the plate in the microwave lays it on the plate's middle, riding the plate (used).
4. The door shut, 1:00 on the panel: the pizza warms (60 display seconds: "varm", not "het"), looks baked; one 'microwaved'.
5. Restart: it still lies on the plate, unwrapped and warm.
6. E takes it off the plate, four bites eat it; the next piece out of the box is the second pizza.
#3172: out of the freezer the Billys box stands open (its lid turned by the web's angle) with its three wrapped pizzas in it
(a picture); the Gorby's box in the freezer stays shut with none shown. Taking one rustles once and leaves two in the box; each
bite chews once. The pizza's name follows the web's namer: wrapped, frozen, warm.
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
SPEC = measurements["interaction"]["frozenMeals"]
MW = measurements["interaction"]["microwave"]
carry = measurements["interaction"]["carry"]
PLATE_FRONT = next(i["store"]["front"] for i in carry["items"] if i["id"] == MW["plates"][0])
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the frozen meals before testing them")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(420)
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)
BILLYS = SPEC["kinds"]["billys"]


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "FrozenMeals2933"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 390
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Frozen meal test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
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

    def fm(name):
        return state["fm"].get_editor_property(name)

    def mw(name):
        return state["mw"].get_editor_property(name)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:microwave")
                meals = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:frozen-meals")
                if hands and ovens and meals and hands[0].get_editor_property("HomeReady") \
                        and len(meals[0].get_editor_property("Boxes")) == 3 and meals[0].get_editor_property("Microwave") \
                        and len(meals[0].get_editor_property("Mids")) > 0:
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), mw=ovens[0], fm=meals[0])
        if capture_enabled:  # a summer afternoon, as test_microwave
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 1)
        yield from seconds(0.3)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target, x=None, y=None):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        where = u.Vector(target.x, y, 0) if y is not None else u.Vector(x, target.y, 0)
        pawn.set_actor_location(u.Vector(where.x, where.y, FLOOR + height + 2), False, True)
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
        yield from seconds(0.35)

    def use(at, x=430, y=None):
        state["fm"].set_editor_property("LastRefusal", "")
        yield from stand(at, x, y)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [at.x, at.y, at.z], "handHit": hit.get_actor_label() if hit else None}

    def sky():
        """E with the view up at the ceiling's far side (no place: the held thing's own action)."""
        pawn, pc = state["pawn"], state["pc"]
        pc.set_control_rotation(u.Rotator(0, 80, 0))
        yield from seconds(0.25)
        state["fm"].set_editor_property("LastRefusal", "")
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

    def look():
        # into the open microwave from x 4.0 m on the turntable's line, facing east, 25 degrees down (the plate's top)
        turn = mw("Turntable")
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(400, turn.y + 8, FLOOR + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, turn))
        yield from seconds(0.5)

    def colour(n):
        c = fm("Mids")[n].get_vector_parameter_value("BaseColorFactor")
        return [round(c.r, 4), round(c.g, 4), round(c.b, 4)]

    def arr(name, i=0):
        return list(fm(name))[i]

    door_tag = "interact:" + MW["door"]
    door_box = "storage-use:" + MW["door"]
    panel = u.Vector(*MW["panel"]["centre"]) + u.Vector(0, 0, -6)
    turntable = u.Vector(*MW["turntable"])
    baked = [round(v, 4) for v in BILLYS["crust"]]
    try:
        yield from play()
        pieces = list(fm("Pieces"))
        check("the pieces wait hidden in their boxes", len(pieces) == len(SPEC["pieces"]) and list(fm("PState")) == [0] * len(pieces)
              and all(p.get_editor_property("hidden") for p in fm("Parts")), n=len(pieces))
        # 1. a plate onto the open microwave's turntable
        cupboard = actor("interact:" + PLATE_FRONT)
        if not cupboard.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + PLATE_FRONT).get_actor_location(), 440)
            yield from seconds(0.6)
        yield from use(actor("carry:" + MW["plates"][0]).get_actor_location() + u.Vector(0, 0, 1), 440)
        plate = held()
        check("a plate is taken from its cupboard", plate is not None, hit=result["lastAim"])
        door = actor(door_tag)
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.7)
        yield from use(turntable + u.Vector(0, 0, 6), 420)
        check("the plate stands on the turntable", held() is None and (plate.get_actor_location() - turntable).length() < 1,
              hit=result["lastAim"])
        # 2. the Billys box set down on the floor in front of the worktop (out of the freezer)
        box = list(fm("Boxes"))[0]
        box.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        box.set_actor_location(u.Vector(turntable.x - 65, turntable.y - 35, FLOOR + 1), False, True)
        box.set_actor_rotation(u.Rotator(0, 0, 0), True)
        yield from seconds(0.3)
        # #3172: open, with its three pizzas wrapped inside; the Gorby's box in the freezer shut
        hinges = list(fm("Hinges"))
        def turned(h, pitch):  # (the rotator may come back as an equal one, e.g. -108.9 as -71.1 with yaw and roll 180)
            q, want = h.root_component.get_editor_property("relative_rotation").quaternion(), u.Rotator(0, pitch, 0).quaternion()
            return abs(q.x * want.x + q.y * want.y + q.z * want.z + q.w * want.w) > 0.9999
        lid = [[turned(h, fm("LidPitch")), turned(h, 0)] if h else None for h in hinges]
        inside = [i for i, b in enumerate(fm("PInBox")) if b]
        billys = [i for i, k in enumerate(fm("PKind")) if k == 0]
        result["box"] = {"open": list(fm("BoxOpen")), "lid": lid, "inBox": inside, "pitch": fm("LidPitch")}
        check("out of the freezer the Billys box is open with its pizzas wrapped in it; the Gorby's box shut",
              list(fm("BoxOpen"))[:2] == [True, False] and lid[0] == [True, False] and lid[1] == [False, True]
              and inside == billys and all(pieces[i].get_attach_parent_actor() == box for i in billys)
              and all(not list(fm("Wraps"))[i].get_editor_property("hidden") for i in billys)
              and not any(list(fm("PBoxes"))[i].get_actor_enable_collision() for i in billys), **result["box"])
        if capture_enabled:  # (for the picture on the worktop beside the microwave: on the floor here it stands inside a bench)
            floor_at = box.get_actor_location()
            box.set_actor_location(u.Vector(turntable.x - 8, turntable.y + 110, FLOOR + 90.5), False, True)
            yield from look()
            pc = state["pc"]
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                         box.get_actor_location() + u.Vector(0, 0, 8)))
            yield from seconds(0.4)
            yield from picture("billys-box-open")
            box.set_actor_location(floor_at, False, True)
            yield from seconds(0.3)
        yield from use(list(fm("BoxBoxes"))[0].get_actor_location(), 385)
        grab = list(fm("BoxBoxes"))[0]
        check("E on the Billys box takes a wrapped pizza", held() == pieces[0] and arr("PState") == 1 and arr("POpen") == 0
              and not list(fm("Wraps"))[0].get_editor_property("hidden"), hit=result["lastAim"], held=str(held()),
              box=str(box.get_actor_location()), parent=str(box.get_attach_parent_actor()), grab=str(grab.get_actor_location()),
              collides=grab.get_actor_enable_collision(), refusal=fm("LastRefusal"), state=list(fm("PState")))
        check("frozen, it looks frosty", colour(0) != baked, colour=colour(0), baked=baked)
        left = [i for i, b in enumerate(fm("PInBox")) if b]
        check("taking it rustles once and leaves two in the box (#3172)", fm("Rustles") == 1 and left == billys[1:]
              and state["fm"].call_method("PieceName", (0,)) == BILLYS["texts"]["wrapped"],
              rustles=fm("Rustles"), left=left, name=state["fm"].call_method("PieceName", (0,)))
        yield from sky()
        check("E with no place unwraps it", arr("POpen") == 1 and fm("Unwraps") == 1 and list(fm("Wraps"))[0].get_editor_property("hidden")
              and held() == pieces[0] and state["fm"].call_method("PieceName", (0,)) == BILLYS["texts"]["frozen"],
              name=state["fm"].call_method("PieceName", (0,)))
        yield from sky()
        check("frozen, it refuses to be eaten", fm("LastRefusal") == BILLYS["texts"]["cook"] and arr("PBites") == 0,
              refusal=fm("LastRefusal"))
        # 3. onto the plate in the microwave
        plate_box = next(a for a in plate.get_attached_actors() if any(str(t).startswith("carry:") for t in a.tags))
        plate_id = str(plate_box.tags[0])[len("carry:"):]
        state["plate"] = MW["plates"].index(plate_id)
        yield from use(plate_box.get_actor_location() + u.Vector(0, 0, 1), 420)
        check("E on the plate lays the pizza on it, riding it", held() is None and arr("PState") == 2 and arr("PPlate") == state["plate"]
              and pieces[0].get_attach_parent_actor() == plate, hit=result["lastAim"], state=arr("PState"),
              parent=str(pieces[0].get_attach_parent_actor()))
        yield from look()
        yield from picture("frozen-pizza-on-plate")
        # 4. shut, 1:00, started: warm, not hot
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.7)
        check("the door is shut", not door.get_editor_property("TargetOpen"))
        yield from use(panel)
        check("the microwave runs", mw("Running"), refusal=mw("LastRefusal"))
        full = MW["presets"][MW["preset"]] / MW["clock"]
        yield from seconds(full + 0.6)
        heat = arr("PHeat")
        check("60 display seconds warm it (varm, not het) and it looks baked", not mw("Running")
              and SPEC["heat"]["warm"] <= heat < SPEC["heat"]["hot"] and fm("Microwaved") == 1 and colour(0) == baked
              and state["fm"].call_method("PieceName", (0,)) == BILLYS["texts"]["hot"],
              heat=heat, microwaved=fm("Microwaved"), colour=colour(0), name=state["fm"].call_method("PieceName", (0,)))
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.7)
        yield from look()
        yield from picture("warm-pizza-on-plate")
        # 5. restart
        result["beforeRestart"] = {"held": str(held()), "plate": str(plate.get_actor_location())}
        yield from stop()
        yield from play()
        pieces = list(fm("Pieces"))
        plate = actor("carry:" + MW["plates"][state["plate"]]).get_attach_parent_actor()
        check("after a restart it still lies on the plate, unwrapped and warm", arr("PState") == 2 and arr("POpen") == 1
              and arr("PHeat") >= SPEC["heat"]["warm"] and pieces[0].get_attach_parent_actor() == plate and held() is None
              and (plate.get_actor_location() - turntable).length() < 1,
              state=arr("PState"), heat=arr("PHeat"), held=str(held()), plate=str(plate.get_actor_location()))
        # 6. take it and eat it
        door = actor(door_tag)
        if not door.get_editor_property("TargetOpen"):
            yield from use(actor(door_box).get_actor_location())
            yield from seconds(0.7)
        yield from use(list(fm("PBoxes"))[0].get_actor_location(), 420)
        check("E takes the pizza off the plate", held() == pieces[0] and arr("PState") == 1 and arr("PFrom") == state["plate"], hit=result["lastAim"],
              held=str(held()), cavity=mw("CavityBox").get_actor_enable_collision(), door=door.get_editor_property("TargetOpen"),
              plates=[str(p.get_attach_parent_actor()) for p in mw("Plates") if p])
        chews = fm("Chews")
        for k in range(BILLYS["bites"]):
            yield from sky()
        check("each bite chews once (#3172)", fm("Chews") - chews == BILLYS["bites"], chews=fm("Chews") - chews)
        bitten = state["hand"].get_editor_property("BiteCount")  # (#2341: the last bite has nothing left to move)
        check("the pizza goes to the mouth for each bite", bitten >= BILLYS["bites"] - 1, bitten=bitten)
        check("four bites eat it up", arr("PState") == 3 and arr("PBites") == BILLYS["bites"] and held() is None,
              state=arr("PState"), bites=arr("PBites"))
        u.log("LUNDEN_FROZEN_MEALS_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
