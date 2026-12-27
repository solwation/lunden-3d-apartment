"""#2356: the hot-air balloon on the ordinary L_Lunden (-WithRhi), from the ordinary game camera.

build_balloon.py puts the balloon, its basket's collision and BP_LundenBalloon into Level_kvarteret_interaction
(balloon-contract.mjs: the web's own mesh and answers). The test:
  * the schedule and the circle: ScaleAt / PosAt against the web's balloonScale / balloonPos at the contract's times;
  * in the middle of a window (ClockOffset moves the controller's wall clock): drawn at full size where PosAt says, solid;
    a picture from the courtyard looking up at it;
  * standing in the basket (the contract's ride: 30 cm east, 20 cm north of its middle): Aboard, carried along on the
    circle for 3 s at the same place in the basket, a picture from the basket; a jump inside it lands in it again
    (carried in the air too);
  * the start of the fade out with a visitor aboard: within a second the basket stops carrying and holding (the web's
    0.999), and the visitor falls;
  * out of the window: not drawn, no collision.
  * #3343: a jump inside the basket lands in it again (Carries counts the carried frames in the air); the four beers ride on
    their spots and can be taken while it is up; the first gulp of a basket beer in an appearance says the toast once
    (BP_LundenBalloon.Toasts, main.js's badge), the next does not; one put down is back on its spot, full, at the next
    appearance (Stock), with the toast cleared.
Writes Saved/Balloon2356/result.json and pictures; logs LUNDEN_BALLOON_PIE_OK.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

C = json.loads((REPO / "tools/unreal-engine/balloon-contract.json").read_text(encoding="utf-8"))
B = C["balloon"]
WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Balloon2356"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
SPOT = (-2500.0, 2250.0)  # cm: the courtyard between the row-house patios and Hus A (test_jetpack.py's spot)
BASE = 749267 * B["period"]  # a period start in December 2026 (the web captures for the comparison use the same wall clock)
u.AutomationScheduler.set_latent_command_timeout(900)


def xyz(p):
    return [round(v, 1) for v in (p.x, p.y, p.z)]


@u.AutomationScheduler.add_latent_command
def balloon_test():
    source_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not source_world:
        raise RuntimeError("The composed map is required")
    sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 880
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}}
    world = pawn = controller = ctrl = None

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result)[:1500]}")
        yield

    def now():
        return u.GameplayStatics.get_time_seconds(world)

    def frames(seconds, minimum=0):
        end = now() + seconds
        while minimum > 0 or now() < end:
            minimum -= 1
            yield from wait("waiting for game frames")

    def require(ok, message):
        if not ok:
            raise RuntimeError(f"{message}: {json.dumps(result)[:2500]}")

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(world, tag)

    def prop(name):
        return ctrl.get_editor_property(name)

    def feet():
        return pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())

    def clock_to(t):
        """The controller's wall clock reads t now (and runs on in real time)."""
        ctrl.set_editor_property("ClockOffset", t - time.time())

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            who = u.GameplayStatics.get_player_character(game, 0) if game else None
            if who and u.GameplayStatics.get_all_actors_with_tag(game, "balloon:controller"):
                return game, who, who.get_controller()
            yield from wait("starting the ordinary map")

    def stand_at(location):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(location + u.Vector(0, 0, half + 3), False, True)
        pawn.character_movement.set_editor_property("velocity", u.Vector(0, 0, 0), u.PropertyAccessChangeNotifyMode.NEVER)  # no editor notify: it reran the player's construction script and left the hand with TRASH_ components

    def aim(target):
        camera = controller.player_camera_manager
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.15, 2)

    def ground(x, y, top=5000):
        hit = u.SystemLibrary.line_trace_single(world, u.Vector(x, y, top), u.Vector(x, y, -3000), u.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                False, [pawn], u.DrawDebugTrace.NONE, True)
        return hit.to_tuple()[4].z if hit and hit.to_tuple()[0] else None

    def shot(name):
        if not RHI:
            return
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        requested = viewport_capture.request(world, path, controller, (1280, 720))
        while not path.is_file() or path.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(path, requested)
        yield from frames(.15, 4)

    def call(name, *args):
        out = ctrl.call_method(name, args)
        return out[0] if isinstance(out, tuple) else out

    def offset():
        d = feet() - prop("Pos")
        return [round(d.x, 1), round(d.y, 1), round(d.z, 1)]

    def board(t):
        """The clock at t, then the player stands in the basket at the contract's ride offset."""
        ctrl.set_editor_property("HeldT", t)
        ctrl.set_editor_property("Held", True)
        yield from frames(.2, 3)
        at = prop("Pos") + u.Vector(*C["rides"]["mid"]["offset"], 0)
        stand_at(at)
        yield from frames(.6, 6)
        require(prop("Aboard"), "standing in the held basket")
        clock_to(t)  # the clock runs on from t
        ctrl.set_editor_property("Held", False)

    try:
        world, pawn, controller = yield from play()
        ctrl, = tagged("balloon:controller")
        body, = tagged("balloon:body")
        basket, = tagged("balloon:basket")
        basket_mesh = basket.static_mesh_component

        # the web's answers
        worst = {"scale": 0.0, "posCm": 0.0}
        for s in C["samples"]:
            scale = call("ScaleAt", s["t"])
            pos = call("PosAt", s["t"])
            worst["scale"] = max(worst["scale"], abs(scale - s["scale"]))
            worst["posCm"] = max(worst["posCm"], (pos - u.Vector(*s["at"])).length())
        result["samples"] = {k: round(v, 5) for k, v in worst.items()}
        require(worst["scale"] < 1e-3 and worst["posCm"] < 0.5, "ScaleAt / PosAt must answer as balloonScale / balloonPos")

        # mid window, seen from the courtyard
        mid = BASE + 600
        clock_to(mid)
        floor = ground(*SPOT) or 0.0
        stand_at(u.Vector(SPOT[0], SPOT[1], floor))
        yield from frames(.6, 6)
        expected = call("PosAt", prop("T"))
        result["mid"] = {"scale": round(prop("Scale"), 4), "active": prop("Active"), "hidden": body.get_editor_property("hidden"),
                         "bodyErrorCm": round((body.get_actor_location() - expected).length(), 1),
                         "collision": str(basket_mesh.get_collision_enabled()), "pos": xyz(prop("Pos"))}
        require(prop("Scale") == 1 and prop("Active") and not body.get_editor_property("hidden") and result["mid"]["bodyErrorCm"] < 60
                and "QUERY_AND_PHYSICS" in result["mid"]["collision"], "mid window the balloon must be up, full size and solid")
        yield from aim(prop("Pos") + u.Vector(0, 0, B["envLow"] + B["envR"] * .5))
        yield from shot("from-courtyard")

        # aboard: carried along the circle at the same place in the basket
        yield from board(mid + 20)
        rows = []
        p0 = prop("Pos")
        start_pos = u.Vector(p0.x, p0.y, p0.z)
        for _ in range(30):
            yield from frames(.1, 1)
            rows.append({"aboard": prop("Aboard"), "offset": offset(), "base": (lambda b: b.get_name() if b else None)(pawn.character_movement.get_movement_base()),
                         "t": round(prop("T"), 2), "body": xyz(body.get_actor_location()), "game": round(now(), 2),
                         "pos": xyz(prop("Pos")), "basket": xyz(basket.get_actor_location()), "pawn": xyz(pawn.get_actor_location()),
                         "carries": prop("Carries"), "inside": prop("Inside"), "scale": prop("Scale")})
        travelled = (prop("Pos") - start_pos).length()
        drift = max(abs(r["offset"][0] - rows[0]["offset"][0]) + abs(r["offset"][1] - rows[0]["offset"][1]) for r in rows)
        result["ride"] = {"travelledCm": round(travelled, 1), "worstDriftCm": round(drift, 1), "rows": rows[::5]}
        require(all(r["aboard"] for r in rows) and travelled > 500 and drift < 15 and all(abs(r["offset"][2]) < 15 for r in rows),
                "standing in the basket the visitor must be aboard and carried along at the same place")
        controller.set_control_rotation(u.Rotator(roll=0, pitch=-25, yaw=200))
        yield from frames(.3, 3)
        yield from shot("aboard")

        # #3343: a jump inside the basket lands in it again, carried along in the air (Carries)
        carries = prop("Carries")
        before = offset()
        pawn.jump()
        airborne = False
        trace = []
        for _ in range(40):
            yield from frames(.05, 1)
            falling = pawn.character_movement.is_falling()
            trace.append({"falling": falling, "offset": offset(), "carries": prop("Carries"), "aboard": prop("Aboard"), "inside": prop("Inside"),
                          "v": xyz(pawn.character_movement.velocity)})
            airborne = airborne or falling
            if airborne and not falling:
                break
        yield from frames(.3, 3)
        after = offset()
        result["jump"] = {"airborne": airborne, "carries": prop("Carries") - carries, "aboard": prop("Aboard"), "before": before, "after": after,
                          "trace": trace}
        require(airborne and prop("Carries") > carries and prop("Aboard") and abs(after[0] - before[0]) + abs(after[1] - before[1]) < 25
                and abs(after[2]) < 15, "a jump inside the basket must land in it again, carried along")

        # #3343: the beers on the basket's floor (balloonbeer.js): riding the balloon, taken from it while it is up, the first
        # gulp of the appearance says the toast once, and a new appearance puts a beer that is not in the hand back, full
        hand = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"][0]
        drinks, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenDrinks.BP_LundenDrinks_C"))
        beers, picks = list(prop("Beers")), list(prop("Picks"))
        riding = [b.get_attach_parent_actor() == body and not b.get_editor_property("hidden") for b in beers]
        spots = [round((b.get_actor_location() - u.MathLibrary.transform_location(body.get_actor_transform(), l)).length(), 1)
                 for b, l in zip(beers, prop("SpotLoc"))]
        open_ = [p.get_actor_enable_collision() for p in picks]
        slot = [i for i, b in enumerate(drinks.get_editor_property("Beers")) if b == beers[0]]
        result["beers"] = {"riding": riding, "spotErrorCm": spots, "pickable": open_, "drinksSlot": slot}
        require(len(beers) == 4 and all(riding) and max(spots) < 1 and all(open_) and slot, "four beers must ride the basket, takeable")
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        index = tags.index("furn_balloon_beer_0")
        hand.call_method("Take", (index, beers[0], picks[0]))
        yield from frames(.4, 4)
        gulps, toasts = drinks.get_editor_property("BeerGulps"), prop("Toasts")

        def click():
            u.SystemLibrary.execute_console_command(world, "Input.+key LeftMouseButton 1", controller)
            yield
            u.SystemLibrary.execute_console_command(world, "Input.-key LeftMouseButton", controller)
            yield from frames(1.0, 4)

        yield from click()
        ml = list(drinks.get_editor_property("BeerMl"))[slot[0]]
        first = {"held": hand.get_editor_property("Held") == index, "gulps": drinks.get_editor_property("BeerGulps") - gulps,
                 "toasts": prop("Toasts") - toasts, "toasted": prop("Toasted"), "ml": round(ml, 1)}
        yield from click()
        first["toastsAfterSecond"] = prop("Toasts") - toasts
        result["beerGulp"] = first
        require(first["held"] and first["gulps"] == 1 and first["toasts"] == 1 and first["toasted"] and first["toastsAfterSecond"] == 1
                and abs(ml - C["beer"]["ml"] * .8) < 0.5, "the first gulp of a basket beer must say the toast once")
        yield from shot("balloon-beer-in-hand")
        # put down in the basket (the hand's release), then the next appearance: back on its spot, full, not toasted
        hand.call_method("Release", (feet() + u.Vector(20, 0, 2), u.Rotator(0, 0, 0), False))
        yield from frames(.3, 3)
        stock = prop("Stock")
        yield from board(mid + B["period"] + 20)
        yield from frames(.5, 5)
        result["restock"] = {"stock": prop("Stock") - stock, "home": beers[0].get_attach_parent_actor() == body,
                             "ml": list(drinks.get_editor_property("BeerMl"))[slot[0]], "toasted": prop("Toasted"),
                             "restocks": prop("Restocks"), "hidden": beers[0].get_editor_property("hidden")}
        require(result["restock"]["stock"] == 1 and result["restock"]["home"] and abs(result["restock"]["ml"] - C["beer"]["ml"]) < .5
                and not prop("Toasted") and not result["restock"]["hidden"], "a new appearance must put the beer back in the basket, full")
        controller.set_control_rotation(u.Rotator(roll=0, pitch=-60, yaw=200))
        yield from frames(.3, 3)
        yield from shot("balloon-beers-in-basket")

        # the fade out: within a second the basket stops carrying and holding, and the visitor falls
        yield from board(BASE + B["window"] - B["fadeIn"] - 1)
        yield from frames(2.5, 10)
        result["fadeOut"] = {"scale": round(prop("Scale"), 4), "active": prop("Active"), "aboard": prop("Aboard"),
                             "collision": str(basket_mesh.get_collision_enabled()), "feetBelowFloorCm": round(prop("Pos").z - feet().z, 1),
                             "hidden": body.get_editor_property("hidden")}
        require(not prop("Active") and not prop("Aboard") and result["fadeOut"]["feetBelowFloorCm"] > 50 and not body.get_editor_property("hidden"),
                "fading out, the basket must let the visitor fall (the balloon still shrinking in sight)")

        # out of its window: gone
        stand_at(u.Vector(SPOT[0], SPOT[1], floor))
        clock_to(BASE + B["window"] + 100)
        yield from frames(.5, 5)
        result["gap"] = {"hidden": body.get_editor_property("hidden"), "active": prop("Active"), "scale": prop("Scale"),
                         "collision": str(basket_mesh.get_collision_enabled())}
        require(body.get_editor_property("hidden") and not prop("Active") and "NO_COLLISION" in result["gap"]["collision"], "out of its window it is gone")
        result["ok"] = True
        u.log("LUNDEN_BALLOON_PIE_OK " + json.dumps(result)[:1500])
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
