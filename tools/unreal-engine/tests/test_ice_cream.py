"""Ice cream cones out of the freezer's box with ordinary E presses, with a PIE restart half way through a cone (#2341,
build_frozen_meals.py BP_LundenFrozenMeals; src/icecreammodels.js, src/cooking.js dispense / eat, src/life.js open).

Copy to Content/Python and run run-tests.ps1 -WithRhi with filter Editor.Python.Lunden.test_ice_cream on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure. It sets the box down on
the kitchen floor by moving it (carrying a box is test_storage's ground); every other step is an E press.

1. The box outside the freezer: E takes a wrapped vanilla cone (collar and paper, no scoop showing through the gates).
2. E with no place takes the paper off; two bites: the swirl gone, the scoop smaller.
3. Restart: the cone is still in the hand or where it was, two bites taken.
4. Two more bites eat it up; the next cone out of the box is strawberry.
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
    out = project / "Saved" / "IceCream2341"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 390
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Ice cream test timed out")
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

    cone = SPEC["kinds"]["cone"]
    first = cone["first"]

    def parts(i):
        """The piece's part actors by role: waffle, scoop, swirl, collar."""
        of = list(fm("PartOf"))
        return [p for n, p in enumerate(fm("Parts")) if of[n] == i]

    def shown(i):
        return [not p.get_editor_property("hidden") for p in parts(i)]

    def wrap(i):
        return not list(fm("Wraps"))[i].get_editor_property("hidden")

    def state_of(i):
        return arr("PState", i), arr("POpen", i), arr("PBites", i)

    def size(i):
        return [round(v, 3) for v in parts(i)[1].get_actor_scale3d().to_tuple()]

    try:
        yield from play()
        pieces = list(fm("Pieces"))
        check("six cones wait hidden in the box", len(pieces) == len(SPEC["pieces"]) and cone["count"] == 6
              and not any(shown(first)) and not wrap(first))
        box = list(fm("Boxes"))[2]
        turn = mw("Turntable")
        box.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        box.set_actor_location(u.Vector(turn.x - 65, turn.y - 35, FLOOR + 1), False, True)
        box.set_actor_rotation(u.Rotator(0, 0, 0), True)
        yield from seconds(0.3)
        yield from use(list(fm("BoxBoxes"))[2].get_actor_location(), 385)
        check("E on the box takes a wrapped vanilla cone", held() == pieces[first] and state_of(first) == (1, 0, 0)
              and wrap(first) and shown(first)[3], hit=result["lastAim"], state=state_of(first), shown=shown(first))
        yield from seconds(0.4)
        yield from picture("cone-wrapped")
        yield from sky()
        check("E with no place takes the paper off", state_of(first) == (1, 1, 0) and not wrap(first)
              and shown(first) == [True, True, True, False], state=state_of(first), shown=shown(first))
        yield from seconds(0.4)
        yield from picture("cone-open")
        whole = size(first)
        yield from sky()
        yield from sky()
        check("two bites: the swirl gone, the scoop smaller, the waffle left", arr("PBites", first) == 2
              and shown(first) == [True, True, False, False] and size(first)[2] < whole[2] * 0.5, shown=shown(first),
              whole=whole, scoop=size(first))
        yield from seconds(0.4)
        yield from picture("cone-two-bites")
        yield from stop()
        yield from play()
        pieces = list(fm("Pieces"))
        yield from seconds(0.3)
        check("after a restart the bitten cone is out, open, two bites taken", state_of(first) == (1, 1, 2)
              and held() == pieces[first] and shown(first) == [True, True, False, False], state=state_of(first),
              held=str(held()), shown=shown(first))
        yield from sky()
        check("a third bite leaves the waffle", shown(first) == [True, False, False, False], shown=shown(first))
        yield from sky()
        check("the fourth eats it up", state_of(first) == (3, 1, 4) and held() is None and not any(shown(first)),
              state=state_of(first), shown=shown(first))
        # (the box moved by the script is not saved: set it out on the floor again)
        box, turn = list(fm("Boxes"))[2], mw("Turntable")
        box.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        box.set_actor_location(u.Vector(turn.x - 65, turn.y - 35, FLOOR + 1), False, True)
        box.set_actor_rotation(u.Rotator(0, 0, 0), True)
        yield from seconds(0.3)
        yield from use(list(fm("BoxBoxes"))[2].get_actor_location(), 385)
        check("the next cone is strawberry", held() == pieces[first + 1] and state_of(first + 1) == (1, 0, 0),
              hit=result["lastAim"], state=state_of(first + 1))
        u.log("LUNDEN_ICE_CREAM_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
