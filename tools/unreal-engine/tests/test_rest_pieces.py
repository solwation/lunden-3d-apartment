"""#2363: sit in the L1007 armchair and lie on the upstairs daybed with E, get up with E, and check that no landing reacts.

The web side is tools/restpieces2363browser.cjs. It found a free entry that focuses each piece and showed that E sits or
lies down there, that E gets up again at exactly that entry on the same floor, and that no landing reaction (sfx.landing,
sfx.ouch, the eye dip or the red cover) comes with it. This test walks the same two seats (measurements.json spawn.rest
spots 4 and 27) from the web's entries and checks the Unreal answers:

- E picks the spot and rests there (BPC_LundenRest.Spot), and E again stands the pawn on walkable ground at the entry
  (neither seat has a spawn.restExit row, so the original safe entry is the answer, as on the web), in MOVE_WALKING,
  with a clear standing capsule on the same floor;
- BPC_LundenLanding (#2719) heard nothing, counted no landing kind and no hurt, the lives did not change and the eye is
  back at the standing BaseEyeHeight afterwards.

- the HUD names what E does (#2829): the web's words at the seat, at the rumpled bed and while resting, for the keyboard
  and for the gamepad;
- #3116: with the armchair's spot taken (BPC_LundenRest.SetTaken) E does not sit and the HUD says "Upptaget".

Three viewport captures per seat: before E, resting and standing. Copy to Content/Python and run
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_rest_pieces (no sound is played by a rest, so -NoSound is fine).
Writes Saved/RestPieces2363/result.json; logs LUNDEN_REST_PIECES_OK.
"""

import json
from pathlib import Path
import sys
import time
from typing import NamedTuple

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/RestPieces2363"
MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]
REST = u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C")
LANDING = u.load_class(None, "/Game/Lunden/Player/BPC_LundenLanding.BPC_LundenLanding_C")
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
HUD_UI = u.load_class(None, "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C")
GAMEPAD = u.load_class(None, "/Game/Lunden/Player/BPC_LundenGamepad.BPC_LundenGamepad_C")
HAND = u.load_class(None, "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C")
BED_CARE = u.load_class(None, "/Game/Lunden/BedCare/BPC_LundenBedCare.BPC_LundenBedCare_C")
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
# The web's entries (tools/restpieces2363browser.cjs result.json, web metres x 100 = Unreal cm; web z = Unreal y)
CASES = (("armchair", "furn_armchair_", "sit", (197.91, 865.99)),
         ("daybed", "furn_daybed_", "lie", (143.94, 1131.37)))
u.AutomationScheduler.set_latent_command_timeout(240)


class Contact(NamedTuple):
    initial_overlap: bool
    location: u.Vector
    impact_point: u.Vector
    impact_normal: u.Vector
    actor: u.Actor


def trace_result(hit):
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    if not hit:
        return None
    blocking, initial_overlap, _, _, location, impact_point, _, impact_normal, _, actor, *_ = hit.to_tuple()
    return Contact(initial_overlap, location, impact_point, impact_normal, actor) if blocking else None


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    prompts = {}
    results = {"map": MAP, "prompts": prompts, "engine": u.SystemLibrary.get_engine_version(), "cases": []}
    saves = save_isolation.isolate()
    deadline = time.monotonic() + 220

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("The rest pieces test timed out")
        yield

    try:
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                break
            yield from frame()
        pc = pawn.get_controller()
        move = pawn.character_movement
        rest = pawn.get_component_by_class(REST)
        landing = pawn.get_component_by_class(LANDING)
        assert rest and landing, "BP_LundenPlayer lacks BPC_LundenRest or BPC_LundenLanding"
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        radius = pawn.capsule_component.get_scaled_capsule_radius()
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6,
                                   "Day": 15, "Hour": 14.0, "Wet": 0.0, "Rain": 0.0, "Snow": 0.0})
        sky.call_method("UpdateSky")

        def settle(seconds):
            until = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < until:
                yield from frame()

        def press_e(wait):
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield from frame()
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
            yield from settle(wait)

        def capture(name):
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            expected = viewport_capture.request(game, path, pc)
            while not path.exists():
                yield from frame()
            yield from settle(0.2)
            viewport_capture.verify(path, expected)

        hud = pc.get_component_by_class(HUD_UI).get_editor_property("Hud")
        pad = pawn.get_component_by_class(GAMEPAD)
        care = pawn.get_component_by_class(BED_CARE)

        def wear(tags):  # (a notified change reruns the pawn's construction and replaces its components)
            pad.set_editor_property("component_tags", tags, u.PropertyAccessChangeNotifyMode.NEVER)

        def prompt(device="keyboard"):
            tags = [t for t in pad.get_editor_property("component_tags") if str(t) != "Lunden.Pad"]
            wear(tags + ([u.Name("Lunden.Pad")] if device == "pad" else []))
            hud.call_method("UpdateUsePrompt", (0.1,))
            words = str(hud.get_editor_property("UsePromptLabel").get_content().get_text())
            wear(tags)
            return words if hud.get_editor_property("UsePromptVisible") else None

        def rest_words(device="keyboard"):
            """RestPrompt's Words: what E does there, also when the HUD keeps it hidden (#3154)."""
            tags = [t for t in pad.get_editor_property("component_tags") if str(t) != "Lunden.Pad"]
            wear(tags + ([u.Name("Lunden.Pad")] if device == "pad" else []))
            words = hud.call_method("RestPrompt", (None, 220.0))
            wear(tags)
            return str(words[0] if isinstance(words, tuple) else words)

        def expect(where, words):
            # #3154: E's simple action at a seat or a bed leaves the crosshair clear; RestPrompt still names it
            got = [rest_words(), rest_words("pad")]
            want = ["Tryck E för att " + words, "Tryck X för att " + words]
            assert got == want, (where, got, want)
            shown = [prompt(), prompt("pad")]
            assert shown == [None, None], (where, "a simple action shows a prompt", shown)
            prompts[where] = got

        def expect_resting(where):
            # resting, the prompt names only the way up (src/main.js updateFocus, #3154)
            got = [prompt(), prompt("pad")]
            assert got == ["Mellanslag – res dig", "A – res dig"], (where, got)
            prompts[where] = got

        def landing_log():
            return {"heard": len(landing.get_editor_property("Heard")), "kind": landing.get_editor_property("LastKind"),
                    "drop": landing.get_editor_property("LastDrop"), "hurts": landing.get_editor_property("HurtCount"),
                    "lowestOffset": landing.get_editor_property("LowestOffset"),
                    "lives": pawn.get_editor_property("Lives"), "deaths": pawn.get_editor_property("Deaths")}

        spots = MEASURE["rest"]["spots"]
        standing_eye = pawn.get_editor_property("BaseEyeHeight")
        yield from settle(1)
        for name, prefix, kind, (x, y) in CASES:
            index = next(i for i, s in enumerate(spots) if s.get("item", "").startswith(prefix) and s["kind"] == kind)
            spot = spots[index]
            aim = u.Vector(*spot["aim"]["unreal"])
            contact = trace_result(u.SystemLibrary.line_trace_single_by_profile(
                game, u.Vector(x, y, aim.z + 80), u.Vector(x, y, aim.z - 250), "Pawn", False, [pawn],
                u.DrawDebugTrace.NONE, True))
            assert contact and contact.impact_normal.z > 0.7, (name, "no floor under the web's entry")
            pawn.set_actor_location(contact.impact_point + u.Vector(0, 0, half + 3), False, True)
            move.stop_movement_immediately()
            yield from settle(0.6)
            assert move.is_moving_on_ground(), (name, "not walking at the entry")
            entry = pawn.get_actor_location()
            eye, _ = pawn.get_actor_eyes_view_point()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, aim))
            yield from settle(0.3)
            chosen = rest.call_method("PickSpot")
            chosen = chosen[0] if isinstance(chosen, tuple) else chosen
            assert chosen == index, (name, "PickSpot", chosen, index)
            expect(name, f'{spot["verb"]} {spot["name"]}')
            yield from capture(f"unreal-{name}-before")
            before = landing_log()
            yield from press_e(MEASURE["rest"]["move"] + 0.3)
            assert rest.get_editor_property("Spot") == index, (name, rest.get_editor_property("Spot"))
            expect_resting(name + " resting")
            resting_view = pawn.get_actor_eyes_view_point()
            yield from capture(f"unreal-{name}-{'lying' if kind == 'lie' else 'seated'}")
            during = landing_log()
            yield from press_e(1.6)  # (landing's dip would ease back within this; a landing is logged at once)
            after = landing_log()
            actual = pawn.get_actor_location()
            assert rest.get_editor_property("Spot") == -1 and pawn.get_actor_enable_collision(), name
            assert move.is_moving_on_ground(), (name, str(move.movement_mode))
            floor = trace_result(u.SystemLibrary.capsule_trace_single_by_profile(
                game, actual + u.Vector(0, 0, 10), actual - u.Vector(0, 0, 10), radius, half, "Pawn", False,
                [pawn], u.DrawDebugTrace.NONE, True))
            assert floor and not floor.initial_overlap and floor.impact_normal.z > 0.7, name
            gap = (actual - entry).length()
            assert gap < 5, (name, entry, actual)
            for log in (during, after):
                assert log["heard"] == before["heard"] and log["hurts"] == before["hurts"], (name, before, log)
                assert log["lives"] == before["lives"] and log["deaths"] == before["deaths"], (name, before, log)
            assert after["kind"] == before["kind"] and after["drop"] == before["drop"], (name, "a landing was counted", before, after)
            eye_now = pawn.get_editor_property("BaseEyeHeight")
            assert abs(eye_now - standing_eye) < 0.1, (name, standing_eye, eye_now)
            yield from capture(f"unreal-{name}-standing")
            results["cases"].append({
                "case": name, "spot": index, "kind": kind, "item": spot["item"], "webEntryCm": [x, y],
                "entryCm": entry.to_tuple(), "exitCm": actual.to_tuple(), "exitGapCm": gap,
                "clearanceCm": actual.z - floor.location.z, "floorActor": floor.actor.get_name(), "mode": str(move.movement_mode),
                "restingEyeCm": resting_view[0].to_tuple(), "restingPitch": resting_view[1].pitch,
                "standingEyeHeight": standing_eye, "eyeHeightAfter": eye_now,
                "landingBefore": before, "landingResting": during, "landingAfter": after})
            unit = list(care.get_editor_property("SpotUnit"))[index]
            if unit >= 0:  # the bed is rumpled after lying in it: E makes it
                pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pawn.get_actor_eyes_view_point()[0], aim))
                yield from settle(0.3)
                rumpled = list(care.get_editor_property("UnitIds"))[unit] in list(care.get_editor_property("Rumpled"))
                expect(name + " afterwards", "bädda " + list(care.get_editor_property("UnitNames"))[unit] if rumpled
                       else f'{spot["verb"]} {spot["name"]}')
                results["rumpled"] = rumpled
        # #3117: a thing in view goes before the seat behind it, as E does
        aim = u.Vector(*spots[results["cases"][0]["spot"]]["aim"]["unreal"])
        entry = u.Vector(*results["cases"][0]["entryCm"])
        pawn.set_actor_location(entry, False, True)
        yield from settle(0.6)
        eye = pawn.get_actor_eyes_view_point()[0]
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, aim))
        box, = u.GameplayStatics.get_all_actors_with_tag(game, "carry:furn_fruit_6")
        thing = box.get_attach_parent_actor()
        home = thing.get_actor_location()
        thing.set_actor_location(home + eye + (aim - eye) * 0.6 - box.get_actor_location(), False, True)
        yield from settle(0.3)
        prompts["thing on the armchair"] = [prompt(), prompt("pad")]
        assert prompts["thing on the armchair"] == [None, None], prompts  # #3154: taking it is a simple action
        hand = pawn.get_component_by_class(HAND)
        yield from press_e(0.5)
        assert hand.get_editor_property("Held") >= 0 and rest.get_editor_property("Spot") == -1, "E did not take the thing"
        assert prompt() is None, ("holding it", prompt())
        hand.call_method("Release", (home, thing.get_actor_rotation(), True))
        yield from settle(0.3)
        expect("armchair again", f'{spots[results["cases"][0]["spot"]]["verb"]} {spots[results["cases"][0]["spot"]]["name"]}')
        pc.set_control_rotation(u.Rotator(roll=0, pitch=60, yaw=0))
        yield from settle(0.3)
        assert prompt() is None, ("looking at the ceiling", prompt())
        # #3116: someone else has the armchair's only spot (src/rest.js `taken`): PickSpot skips it, E does not sit down,
        # and the HUD shows the piece's blockedText, "Upptaget", as the web shows a refusal (restTarget `blocked`)
        armchair = results["cases"][0]["spot"]
        rest.call_method("SetTaken", (armchair, True))
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pawn.get_actor_eyes_view_point()[0], aim))
        yield from settle(0.3)
        picked = rest.call_method("PickSpot")
        blocked = rest.call_method("PickBlocked")
        taken = {"pickSpot": picked[0] if isinstance(picked, tuple) else picked,
                 "pickBlocked": blocked[0] if isinstance(blocked, tuple) else blocked,
                 "restPrompt": [str(v) for v in hud.call_method("RestPrompt", (None, 220.0))],
                 "hud": [prompt(), prompt("pad")]}
        results["taken"] = taken
        assert taken["pickSpot"] == -1 and taken["pickBlocked"] == armchair, taken
        assert taken["restPrompt"] == ["Upptaget", "False", "True"] and taken["hud"] == ["Upptaget", "Upptaget"], taken
        yield from capture("unreal-armchair-taken")
        yield from press_e(0.5)
        assert rest.get_editor_property("Spot") == -1, ("E sat down on a taken spot", rest.get_editor_property("Spot"))
        rest.call_method("SetTaken", (armchair, False))
        yield from settle(0.2)
        expect("armchair free again", f'{spots[armchair]["verb"]} {spots[armchair]["name"]}')
        prompts["armchair taken"] = taken["hud"]
        u.log("LUNDEN_REST_PIECES_OK " + json.dumps(prompts, ensure_ascii=False))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, EDITOR)
        (OUT / "result.json").write_text(json.dumps(results, indent=2, default=str) + "\n", encoding="utf-8")
