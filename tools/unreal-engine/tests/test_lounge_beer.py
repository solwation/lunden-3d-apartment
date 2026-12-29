"""PIE test of #3413: the big beer served in the patio's lounge sofa (BP_LundenLoungeBeer, build_lounge_beer.py): nothing
before you sit down; each of the seven seats gets it where src/beer.js placeForSpot puts it; taken, five gulps with the level
following Beer.setLevel, one life for the whole serving and no more; put back it is full again; put down it stays there when
you sit down again; shattered it is served anew; hidden with the furniture and not to be taken then; kept over a restart.

Run with -WithRhi. LUNDEN_LOUNGE_BEER_CAPTURE=<folder> writes viewport pictures.
"""
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

C = json.loads((PROJECT.parents[1] / "tools/unreal-engine/lounge-beer-contract.json").read_text(encoding="utf-8"))
FLOOR = 1.4  # cm: the patio's ground, dropped onto
MAP = "/Game/Lunden/Maps/L_Lunden"
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Compose L_Lunden first")
    capture = os.environ.get("LUNDEN_LOUNGE_BEER_CAPTURE")
    isolated = save_isolation.isolate()
    state, out = {}, {}
    deadline = time.monotonic() + 500

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError(f"Lounge beer test timed out: {out}")
        yield

    def settle(seconds):
        start = u.GameplayStatics.get_time_seconds(state["game"])
        while u.GameplayStatics.get_time_seconds(state["game"]) - start < seconds:
            yield from wait()

    def check(label, ok):
        if not ok:
            out["ml"] = list(state["drinks"].get_editor_property("BeerMl"))
            out["held"] = state["hand"].get_editor_property("Held")
            raise RuntimeError(f"{label}: {out}")
        u.log("LUNDEN_LOUNGE_BEER_CHECK " + label)

    def find(game, name):
        return [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor) if a.get_class().get_name() == name]

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = next((c for c in pawn.get_components_by_class(u.ActorComponent)
                             if c.get_class().get_name() == "BPC_LundenHand_C"), None)
                drinks = find(game, "BP_LundenDrinks_C")
                if hand and hand.get_editor_property("HomeReady") and drinks and drinks[0].get_editor_property("Loaded"):
                    break
                if drinks and u.GameplayStatics.get_time_seconds(game) > 15:
                    raise RuntimeError(f"The drinks never loaded: {len(drinks[0].get_editor_property('Beers'))} beers")
            yield from wait()
        pc = pawn.get_controller()
        rest = next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenRest_C")
        while not (own := find(game, "BP_LundenLoungeBeer_C")) or not own[0].get_editor_property("Ready"):
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hand, pc=pc, drinks=drinks[0], rest=rest, own=own[0])
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                                   "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(330, 1500, FLOOR + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        state["pc"].set_control_rotation(u.Rotator(pitch=-10, yaw=180))
        yield from settle(1.0)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def press(key, after=0.9):
        game, pc = state["game"], state["pc"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield
        yield from settle(after)

    def shot(name):
        if not capture:
            return
        folder = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
        before = set(folder.rglob("*.png"))
        u.SystemLibrary.execute_console_command(state["game"], "shot showui", state["pc"])
        while not (added := set(folder.rglob("*.png")) - before):
            yield from wait()
        yield from settle(0.5)
        Path(capture).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(max(added, key=lambda p: p.stat().st_mtime), Path(capture) / (name + ".png"))

    def held():
        return state["hand"].get_editor_property("Held")

    def mine(name):
        return state["own"].get_editor_property(name)

    def slot(name):
        return list(state["drinks"].get_editor_property(name))[mine("Slot")]

    def shown():
        return not mine("Glass").get_editor_property("hidden")

    def takeable():
        return mine("Pick").get_actor_enable_collision()

    def at(point, limit=0.6):
        return u.Vector.distance(mine("Glass").get_actor_location(), u.Vector(*point)) < limit

    def sit(seat):
        state["rest"].call_method("BeginRest", (mine("SeatSpots")[seat],))
        yield from settle(1.2)

    def up():
        state["rest"].call_method("StandUp")
        yield from settle(1.2)

    def take():
        state["hand"].call_method("Take", (mine("HandIndex"), mine("Glass"), mine("Pick")))
        yield from settle(0.6)

    def level(row):
        """Beer.setLevel: the beer's height and middle, the foam's middle over the bottom."""
        beer, foam = mine("Beer").root_component, mine("Foam").root_component
        return (abs(beer.get_editor_property("relative_scale3d").z * 100 - row["height"]) < 0.05
                and abs(beer.get_editor_property("relative_location").z - row["beerZ"]) < 0.05
                and abs(foam.get_editor_property("relative_location").z - row["foamZ"]) < 0.05
                and mine("Beer").get_editor_property("hidden") != row["visible"])

    try:
        yield from play()
        check("nothing on the table before you sit down", not shown() and not takeable() and slot("BeerAway") and mine("Serves") == 0)

        for seat, row in enumerate(C["seats"]):
            yield from sit(seat)
            out["seat"] = [seat, str(mine("Glass").get_actor_location())]
            check(f"seat {seat}: a full beer in front of it", shown() and takeable() and at(row["home"]["location"]) and level(C["levels"][0]))
            if seat in (1, 5):
                state["pc"].set_control_rotation(u.Rotator(pitch=-32, yaw=[90, 180][seat == 5]))
                yield from settle(0.5)
                yield from shot(f"seat-{seat}")
            yield from up()

        # a life short, so the portion has something to give (Lives is no instance setting: the test's own fall, test_beer.py)
        pawn, game = state["pawn"], state["game"]
        combat = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Combat/BPC_LundenCombat.BPC_LundenCombat_C"))
        combat.set_editor_property("HealSeconds", 100000.0, u.PropertyAccessChangeNotifyMode.NEVER)
        top = pawn.get_editor_property("MaxLives")
        nerf = [a for a in u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller")
                if len(a.get_editor_property("Blasters")) == 3][0]
        mid = nerf.get_editor_property("FaceCentre") + nerf.get_editor_property("FaceNormal") * 250
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(mid.x, mid.y, mid.z - 150 + half + 450), False, True)
        pawn.character_movement.stop_movement_immediately()
        while pawn.get_editor_property("Lives") >= top:
            yield from wait()
        yield from settle(3.0)
        hurt = pawn.get_editor_property("Lives")
        pawn.set_actor_location(u.Vector(330, 1500, FLOOR + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from settle(1.0)

        yield from sit(1)
        yield from take()
        check("in the hand", held() == mine("HandIndex"))
        yield from shot("in-hand")
        portions = state["drinks"].get_editor_property("BeerPortions")
        for i in range(1, 6):
            yield from press("LeftMouseButton")
            out["gulp"] = [i, slot("BeerMl")]
            check(f"gulp {i}: the level follows", level(C["levels"][i]) and held() == mine("HandIndex"))
            check(f"gulp {i}: the life comes with the last", pawn.get_editor_property("Lives") == hurt + (i == 5)
                  and state["drinks"].get_editor_property("BeerPortions") == portions + (i == 5))
            if i == 3:
                yield from shot("half-empty")
        yield from press("LeftMouseButton")
        tags = [str(t) for t in mine("Glass").root_component.component_tags]
        check("empty it gives nothing more and is no waste", pawn.get_editor_property("Lives") == hurt + 1 and "waste:package" not in tags)

        hand, k = state["hand"], mine("HandIndex")
        hand.call_method("Release", (hand.get_editor_property("HomeLocation")[k], hand.get_editor_property("HomeRotation")[k], True))
        yield from settle(0.6)
        check("back on the table it is full again", at(C["seats"][1]["home"]["location"]) and level(C["levels"][0]) and slot("BeerDrunk") == 0)

        # put down elsewhere with a gulp gone: sitting down again leaves it there (Beer.serve `this.placed`)
        yield from take()
        yield from press("LeftMouseButton")
        away = [250.0, 1500.0, FLOOR]
        hand.call_method("Release", (u.Vector(*away), u.Rotator(), False))
        yield from up()
        yield from sit(5)
        check("put down it stays with its level", at(away) and level(C["levels"][1]) and shown())
        yield from take()
        hand.call_method("Release", (hand.get_editor_property("HomeLocation")[k], hand.get_editor_property("HomeRotation")[k], True))
        yield from settle(0.6)
        check("its home followed to the new seat", at(C["seats"][5]["home"]["location"]) and level(C["levels"][0]))

        # hidden with the furniture (main.js toggleFurniture), back once served
        state["pc"].tags = [*state["pc"].tags, u.Name("lunden:furniture-off")]
        yield from settle(0.5)
        check("hidden and out of reach with the furniture", not shown() and not takeable() and mine("Beer").get_editor_property("hidden"))
        state["pc"].tags = [t for t in state["pc"].tags if str(t) != "lunden:furniture-off"]
        yield from settle(0.5)
        check("back with the furniture", shown() and takeable() and not mine("Beer").get_editor_property("hidden"))

        # shot to pieces (BREAK.kinds.beer): gone, and a new one when you sit down again
        index = [str(t) for t in nerf.get_editor_property("ThingTags")].index(str(mine("CarryTag")))
        broken = nerf.get_editor_property("ThingShattered")
        centre = mine("Glass").get_actor_location() + u.Vector(0, 0, 8)
        # (from a clear side: the two summer beers stand on the same table)
        ways = [u.Vector(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.4) for a in range(0, 360, 30)]
        way = next((w for w in ways if nerf.call_method("ThingOnPath", (centre + w * 60, centre - w * 5)) == index), None)
        if way is None:  # what stops the shots
            glass, pick = mine("Glass"), mine("Pick")
            stops = set()
            for w in ways:
                hit = u.SystemLibrary.line_trace_single(game, centre + w * 60, centre - w * 5, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                        [pawn, glass, pick], u.DrawDebugTrace.NONE, True)
                row = (hit[-1] if isinstance(hit, tuple) else hit)
                row = row.to_tuple() if row else None
                stops.add(str((row[9].get_actor_label(), [str(x) for x in row[9].tags], round(row[3], 1))) if row and row[0] else "free")
            out["stops"] = sorted(stops)
            out["found"] = [nerf.call_method("ThingOnPath", (centre + w * 60, centre - w * 5)) for w in ways]
            origin, extent = pick.get_actor_bounds(True)
            out["pick"] = [str(origin), str(extent), str(centre), index]
        check("a clear line to it", way is not None)
        for name, value in (("ShotFrom", centre + way * 60), ("ShotTo", centre - way * 5), ("ShotSaber", False)):
            nerf.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
        nerf.call_method("ShotCup")
        yield from settle(0.3)
        yield from shot("broken")
        out["broken"] = [nerf.get_editor_property("ShotBroke"), nerf.get_editor_property("ThingShattered"), list(nerf.get_editor_property("ThingBackAt"))[index]]
        check("a shot breaks it", nerf.get_editor_property("ThingShattered") == broken + 1 and not shown() and not takeable()
              and mine("Beer").get_editor_property("hidden"))
        yield from up()
        yield from sit(0)
        check("sitting down serves a new one", shown() and takeable() and at(C["seats"][0]["home"]["location"]) and level(C["levels"][0]))

        # over a restart: once served it stays out (Beer.keepState)
        yield from up()
        yield from stop()
        yield from play()
        check("served before, it is still out after a restart", not slot("BeerAway") and shown() and level(C["levels"][0]))
        # a start with the furniture already off (#3419's case): out, but neither seen nor taken before it is shown again
        state["pc"].tags = [*state["pc"].tags, u.Name("lunden:furniture-off")]
        yield from settle(0.3)
        yield from sit(2)
        check("served with the furniture off it stays hidden", not slot("BeerAway") and not shown() and not takeable())
        u.log("LUNDEN_LOUNGE_BEER_TEST_OK " + json.dumps(out, ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
