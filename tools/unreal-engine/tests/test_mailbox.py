"""#2897: the yellow letterbox's hatch and the binoculars in it (src/mailbox.js, src/binoculars.js), in PIE on L_Lunden.

1. E on the shut hatch folds it down (an Openable 'flap': a storage row of the l1007 interaction level).
2. E on the binoculars in the box takes them (a carry item, `furn_binoculars`); right mouse raises them (4x), the wheel
   steps 8x and 2x, right mouse lowers them (binoculars_hand.py). Raised, the arm and hand are hidden; with the
   Kaffeturbo running the zoom still holds (the turbo's wider view only while lowered, src/main.js binoculars.fov).
   The menu (the game paused) and death lower them again (src/main.js); resting keeps them raised, as on the web.
3. The play stops and starts again: the hatch is still open (BP_LundenHomeKeep, home.open.<id>) and the binoculars are
   still carried (the hand's save).
4. E at their place puts them back in the box, E on the hatch shuts it; after a second restart it is still shut.
Copy to Content/Python and run with filter Editor.Python.Lunden.test_mailbox (-RenderOffScreen for the pictures).
The test owns a temporary save profile and puts the previous local save files back even on failure.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
HATCH = next(r for r in measurements["interaction"]["storage"] if r["name"] == "brevlådans lucka")
BINOCULAR_ROW = measurements["interaction"]["binoculars"]
BINOCULARS = BINOCULAR_ROW["id"]
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(400)
STAND = 110.0  # cm in front of the hatch (the box faces web −x: Unreal −X)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "hatch": HATCH["id"], "checks": []}
    out = project / "Saved" / "Mailbox2897"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 360
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The mailbox test timed out")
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

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                keeps = u.GameplayStatics.get_all_actors_with_tag(game, "home-keep")
                if hands and hands[0].get_editor_property("HomeReady") and keeps and keeps[0].get_editor_property("HomeLoaded"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller())
        if capture_enabled:
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
        yield from seconds(0.5)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target):
        pawn, pc = state["pawn"], state["pc"]
        use_box = actor("storage-use:" + HATCH["id"]).get_actor_location()
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        # the box's bottom is MAILBOX.height (120 cm) above the ground
        pawn.set_actor_location(u.Vector(use_box.x - STAND, use_box.y, use_box.z - 120 - 23 + height + 5), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.6)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def press(key="E"):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(0.35)

    def use(target):
        yield from stand(target)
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

    def picture_ui(file):
        """#2897: the editor's shot with the UI (the scope's overlay is a widget; the native capture has none)."""
        if not capture_enabled:
            return
        shots = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Screenshots/WindowsEditor"
        before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
        u.SystemLibrary.execute_console_command(state["game"], "shot showui", state["pc"])
        for _ in range(120):
            new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
            if new:
                break
            yield from wait()
        yield from wait()
        if new:
            (out / (file + ".png")).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())

    def hatch():
        return actor("interact:" + HATCH["id"])

    try:
        yield from play()
        grab = actor("carry:" + BINOCULARS)
        thing = grab.get_attach_parent_actor()
        home = thing.get_actor_location()
        check("a fresh profile: the hatch is shut", not hatch().get_editor_property("TargetOpen"))
        yield from stand(actor("storage-use:" + HATCH["id"]).get_actor_location())
        yield from picture("hatch-shut")
        check("the shut hatch is aimed at, not the binoculars behind it",
              state["hand"].get_editor_property("HitActor") != grab, aimed=str(state["hand"].get_editor_property("HitActor")))
        yield from press()
        yield from seconds(1.0)
        check("E folds the hatch down", hatch().get_editor_property("TargetOpen"))
        yield from stand(home)
        yield from picture("hatch-open")
        yield from press()
        check("E takes the binoculars", held() == thing, aimed=str(state["hand"].get_editor_property("HitActor")))
        yield from seconds(0.2)

        def overlay():
            w = state["hand"].get_editor_property("BinocularsHud")
            if not w:
                return None
            text = lambda key: str(w.get_editor_property(key).get_content().get_text())
            shown = lambda key: str(w.get_editor_property(key).get_visibility())
            return {"hud": str(w.get_visibility()), "mask": shown("Mask"), "read": text("Read"), "readShown": shown("Read"),
                    "prompt": text("Prompt"), "clicks": state["hand"].get_editor_property("BinocularsClicks")}
        o = overlay()
        result["overlayHeld"] = o
        check("#2897: taking them clicks and shows the prompt, no mask yet", o is not None and o["clicks"] == 1
              and o["prompt"] == BINOCULAR_ROW["prompt"]["raise"] and "COLLAPSED" in o["mask"] and "COLLAPSED" not in o["hud"], overlay=o)
        yield from picture("binoculars-held")

        def arm_shown():
            hand = state["hand"]
            return [c.is_visible() for c in list(hand.get_editor_property("HandParts")) + list(hand.get_editor_property("HandLeftParts"))]
        check("#2897: held and lowered, the arm and hand show", any(arm_shown()), arm=arm_shown())
        # the scope (binoculars_hand.py): right mouse raises at 4x, the wheel steps, right mouse lowers
        hand, cam = state["hand"], state["pc"].player_camera_manager
        zooms, start = BINOCULAR_ROW["zooms"], BINOCULAR_ROW["zoomStart"]
        normal = cam.get_fov_angle()
        looks = state["pawn"].get_editor_property("LookDegrees")
        yield from stand(u.Vector(home.x - 3000, home.y, home.z + 200))  # (out over the campus, away from the wall)
        yield from press("RightMouseButton")
        yield from seconds(0.2)

        def vertical(fov):
            return math.degrees(2 * math.atan(math.tan(math.radians(fov) / 2) / (16 / 9)))
        check("right mouse raises the binoculars at the middle step", hand.get_editor_property("BinocularsZoomed")
              and abs(vertical(cam.get_fov_angle()) - BINOCULAR_ROW["baseFov"] / zooms[start]) < 0.5
              and abs(state["pawn"].get_editor_property("LookDegrees") - looks / zooms[start]) < 1e-3,
              fov=cam.get_fov_angle(), normal=normal)
        check("#2897: raised, no arm or hand", not any(arm_shown()), arm=arm_shown())
        o = overlay()
        result["overlay4x"] = o
        check("#2897: raised: the mask, the 4× read-out, the lowering prompt and a click", o["read"] == f"{zooms[start]}×"
              and "COLLAPSED" not in o["mask"] and "COLLAPSED" not in o["readShown"] and o["prompt"] == BINOCULAR_ROW["prompt"]["lower"]
              and o["clicks"] == 2, overlay=o)
        yield from picture("binoculars-4x")
        yield from picture_ui("binoculars-4x-overlay")
        yield from press("MouseScrollUp")
        yield from seconds(0.2)
        check("the wheel up steps to the next magnification", abs(vertical(cam.get_fov_angle()) - BINOCULAR_ROW["baseFov"] / zooms[start + 1]) < 0.5
              and hand.get_editor_property("Held") >= 0 and held() == thing and overlay()["read"] == f"{zooms[start + 1]}×"
              and overlay()["clicks"] == 3, fov=cam.get_fov_angle(), overlay=overlay())
        yield from picture("binoculars-8x")
        yield from press("MouseScrollDown")
        yield from press("MouseScrollDown")
        yield from seconds(0.2)
        check("the wheel down steps down to the smallest", abs(vertical(cam.get_fov_angle()) - BINOCULAR_ROW["baseFov"] / zooms[0]) < 0.5,
              fov=cam.get_fov_angle())
        yield from press("RightMouseButton")
        yield from seconds(0.2)
        check("right mouse lowers them: the ordinary view and look speed", not hand.get_editor_property("BinocularsZoomed")
              and abs(cam.get_fov_angle() - normal) < 0.5 and abs(state["pawn"].get_editor_property("LookDegrees") - looks) < 1e-3
              and "COLLAPSED" in overlay()["mask"] and overlay()["prompt"] == BINOCULAR_ROW["prompt"]["raise"],
              fov=cam.get_fov_angle(), normal=normal, overlay=overlay())
        check("#2897: lowered, the arm and hand show again", any(arm_shown()), arm=arm_shown())
        # #2897: the menu and death lower them too (src/main.js: !overlay.hidden, fall.active / onDie), with a click; resting does not
        game, pawn = state["game"], state["pawn"]
        rest = next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenRest_C")

        def frames(n):
            for _ in range(n):
                yield from wait()

        def raise_scope(why):
            low = cam.get_fov_angle()
            yield from press("RightMouseButton")
            yield from seconds(0.3)
            check(f"#2897: raised again before {why}", hand.get_editor_property("BinocularsZoomed"), fov=cam.get_fov_angle())
            return low

        def lowered(why, low, clicks, fov=None):
            o = overlay()
            fov = cam.get_fov_angle() if fov is None else fov
            check(f"#2897: {why} lowers them", not hand.get_editor_property("BinocularsZoomed") and abs(fov - low) < 0.5
                  and "COLLAPSED" in o["mask"] and o["clicks"] == clicks + 1, fov=fov, low=low, clicks=clicks, overlay=o,
                  zoomed=hand.get_editor_property("BinocularsZoomed"))

        low = yield from raise_scope("the menu")
        clicks = hand.get_editor_property("BinocularsClicks")
        u.GameplayStatics.set_game_paused(game, True)
        yield from frames(8)  # (game time stands still while paused)
        # (paused, the camera keeps its last view: the lowered DefaultFOV shows from the next unpaused frame)
        lowered("the menu (the game paused)", low, clicks, cam.get_editor_property("default_fov"))
        u.GameplayStatics.set_game_paused(game, False)
        yield from seconds(0.3)
        check("#2897: back from the menu, the ordinary view", not hand.get_editor_property("BinocularsZoomed")
              and abs(cam.get_fov_angle() - low) < 0.5, fov=cam.get_fov_angle(), low=low)
        low = yield from raise_scope("resting")  # (low: unused, resting keeps the zoom)
        clicks = hand.get_editor_property("BinocularsClicks")
        rest.call_method("BeginRest", (0,))  # (sit or lie on the first rest spot; StandUp below puts the player back)
        yield from seconds(0.3)
        check("#2897: resting (Rest.Spot)", rest.get_editor_property("Spot") == 0, spot=rest.get_editor_property("Spot"))
        check("#2897: resting keeps them raised (the web's main.js lowers them in the menu and on death, not on a seat)",
              hand.get_editor_property("BinocularsZoomed") and hand.get_editor_property("BinocularsClicks") == clicks,
              clicks=hand.get_editor_property("BinocularsClicks"))
        yield from press("RightMouseButton")
        yield from seconds(0.3)
        check("#2897: while resting right mouse lowers them", not hand.get_editor_property("BinocularsZoomed"))
        result["rested"] = {"spot": rest.get_editor_property("Spot"), "alpha": rest.get_editor_property("Alpha")}
        rest.call_method("StandUp")
        yield from seconds(0.5)
        check("#2897: standing up again", rest.get_editor_property("Spot") == -1, spot=rest.get_editor_property("Spot"))
        low = yield from raise_scope("death")
        clicks = hand.get_editor_property("BinocularsClicks")
        pawn.call_method("Die")  # (the blackout starts; the wake revives the player at the start)
        yield from frames(3)
        lowered("death (the blackout)", low, clicks)
        while pawn.get_editor_property("BlackoutT") >= 0:  # (until the blackout has faded out again)
            yield from wait()
        yield from seconds(0.3)
        check("#2897: after the wake they are still in the hand and down", held() == thing
              and not hand.get_editor_property("BinocularsZoomed"), held=str(held()))
        # #2897: the Kaffeturbo's wider view does not take over the zoom (src/main.js binoculars.fov(PLAYER.fov + TURBO.fov * k))
        turbo = actor("lunden:turbo")
        turbo.call_method("Drink", (10.0,))
        yield from seconds(1.5)
        wide = cam.get_fov_angle()
        check("#2897: the Kaffeturbo widens the lowered view", turbo.get_editor_property("Active") and wide > normal + 0.5,
              fov=wide, normal=normal, k=turbo.get_editor_property("K"))
        yield from press("RightMouseButton")
        yield from seconds(0.5)
        result["turboZoom"] = {"fov": cam.get_fov_angle(), "k": turbo.get_editor_property("K"), "wide": wide}
        check("#2897: with the Kaffeturbo on, raising still gives baseFov / zoom", hand.get_editor_property("BinocularsZoomed")
              and turbo.get_editor_property("FovHeld") and turbo.get_editor_property("K") > 0
              and abs(vertical(cam.get_fov_angle()) - BINOCULAR_ROW["baseFov"] / zooms[start]) < 0.5, **result["turboZoom"])
        check("#2897: raised with the Kaffeturbo on, no arm or hand", not any(arm_shown()), arm=arm_shown())
        yield from picture_ui("binoculars-4x-turbo")
        yield from press("RightMouseButton")
        yield from seconds(0.5)
        check("#2897: lowered again, the Kaffeturbo's wider view is back", not turbo.get_editor_property("FovHeld")
              and abs(cam.get_fov_angle() - turbo.get_editor_property("CurrentHorizontalFov")) < 0.5 and cam.get_fov_angle() > normal + 0.5,
              fov=cam.get_fov_angle(), turbo=turbo.get_editor_property("CurrentHorizontalFov"))
        turbo.call_method("StopTurbo")
        yield from seconds(0.6)  # (the hand's and HomeKeep's saves)
        yield from stop()
        yield from play()
        check("after a restart the hatch is still open", hatch().get_editor_property("TargetOpen"))
        grab = actor("carry:" + BINOCULARS)
        thing = grab.get_attach_parent_actor()
        check("after a restart the binoculars are still carried", held() == thing or (thing.get_actor_location() - home).length() > 5,
              held=str(held()))
        if held() != thing:  # (restored to a pocket: take them out again)
            for key in ("F1", "F2", "F3", "F4", "F6"):
                if held() == thing:
                    break
                yield from press(key)
            check("the binoculars are in the hand again", held() == thing, held=str(held()))
        yield from use(home)
        back = thing.get_actor_location()
        check("E at their place puts the binoculars back in the box", held() is None and (back - home).length() < 3,
              at=[back.x, back.y, back.z], home=[home.x, home.y, home.z])
        yield from use(actor("storage-use:" + HATCH["id"]).get_actor_location())
        yield from seconds(1.0)
        check("E shuts the hatch again", not hatch().get_editor_property("TargetOpen"))
        yield from seconds(0.6)
        yield from stop()
        yield from play()
        check("after a second restart the hatch is still shut", not hatch().get_editor_property("TargetOpen"))
        u.log("LUNDEN_MAILBOX_OK " + json.dumps(result["checks"], ensure_ascii=False))
    finally:
        try:
            if editor.get_game_world():
                levels.editor_request_end_play()
                while editor.get_game_world():
                    yield from wait()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str, ensure_ascii=False) + "\n", encoding="utf-8")
