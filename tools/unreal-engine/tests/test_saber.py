"""Take the lightsaber off the Nerf pegboard in Sovrum 2, swing it and hang it back (#3064, src/saber.js).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_saber.

PIE on L_Lunden, real input:
1. The saber hangs on its two hooks with no blade.
2. E takes it: it is the hand's item, the blade (core and glow) shows and grows to full length within 0.25 s, the glow takes
   one of SABER.colors, the controller counts the ignition (Saber.onTake).
3. A left click swings it (Saber.onUse: SwingT 1, a whoosh at k 0.5) and keeps it in the hand; a second click inside the
   0.3 s cooldown is taken but swings nothing. During the swing the saber leaves its held pose and the hand's arm follows
   the hilt; afterwards both are back at the held pose.
4. Turning the view faster than SABER.swingSpeed swings it (Holdable.update), with a stronger whoosh.
5. E aimed at its home hangs it back on the hooks: out of the hand, at its home pose, the blade gone (Saber.onPut).
Pictures under Saved/Saber3064 when rendering.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Saber3064"
C = json.loads((REPO / "tools/unreal-engine/saber-contract.json").read_text(encoding="utf-8"))
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(300)


def xyz(v):
    return [round(v.x, 3), round(v.y, 3), round(v.z, 3)]


def lin(h):
    c = u.LinearColor()
    c.set_from_srgb(u.Color(r=int(h[1:3], 16), g=int(h[3:5], 16), b=int(h[5:7], 16), a=255))
    return c


@u.AutomationScheduler.add_latent_command
def saber():
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed map is required")
    for sky in u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")):
        for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
            sky.set_editor_property(name, value)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 280
    result = {"engine": u.SystemLibrary.get_engine_version(), "play": [], "shots": {}}
    RESULTS.mkdir(parents=True, exist_ok=True)

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result, default=str)[:3000]}")
        yield

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def key(name, settle=.25):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", player)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", player)
        yield from frames(settle)

    def prop(name):
        return ctrl.get_editor_property(name)

    def photo(name):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = {"size": list(viewport_capture.verify(target, requested))}

    def held():
        return hand.get_editor_property("Held")

    def click(settle):
        asked = prop("Asks")
        yield from key("LeftMouseButton", settle)
        if prop("Asks") == asked:
            result["injectedClickRetries"] = result.get("injectedClickRetries", 0) + 1
            yield from key("LeftMouseButton", settle)

    def arm_offset():
        """How far the right hand's part 0 is from the hand's own pose for the held item (cm)."""
        part = hand.get_editor_property("HandParts")[0]
        base = hand.get_editor_property("HandPartTransforms")[held() * 3]
        return (part.get_editor_property("relative_location") - base.translation).length()

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = u.GameplayStatics.get_all_actors_with_tag(game, "saber:controller") if game else []
            if pawn and ctrls:
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        player = pawn.get_controller()
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        while not hand.get_editor_property("HomeReady"):
            yield from wait("the hand's homes")
        model, core, glow = prop("Saber"), prop("Core"), prop("Glow")
        index = list(hand.get_editor_property("ItemTags")).index(C["carry"]["id"])
        home = model.get_actor_transform()
        if (home.translation - u.Vector(*C["home"]["location"])).length() > 0.5 or not core.get_editor_property("hidden") or not glow.get_editor_property("hidden"):
            raise RuntimeError(f"The saber must hang on its hooks without a blade: at {xyz(home.translation)}, core hidden {core.get_editor_property('hidden')}")

        # 1. stand in front of the pegboard (its face looks east, +x) and look at the saber
        at = u.MathLibrary.transform_location(home, u.Vector(*C["carry"]["grab"]["centre"]))  # (the grab box's middle)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        floor = C["saber"]["floor"]
        pawn.set_actor_location(u.Vector(at.x + 95, at.y, floor + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), at))
        yield from frames(.3)
        feet_look = player.get_control_rotation()
        yield from photo("hooks")

        # 2. E takes it: lit
        yield from key("E", .1)
        if held() != index:
            raise RuntimeError(f"E must take the saber: held {held()} (want {index})")
        yield from frames(.4)
        colour = glow.static_mesh_component.get_material(0).get_vector_parameter_value("Colour")
        allowed = [lin(h) for h in C["saber"]["colors"]]
        lit = {"step": "take", "takes": prop("Takes"), "blade": round(prop("BladeScale"), 3), "coreHidden": core.get_editor_property("hidden"),
               "scale": round(core.get_actor_relative_scale3d().z, 3), "colour": [round(colour.r, 3), round(colour.g, 3), round(colour.b, 3)],
               "attached": model.get_attach_parent_actor() is not None}
        result["play"].append(lit)
        if prop("Takes") != 1 or not prop("Held") or lit["blade"] < 1 or core.get_editor_property("hidden") or glow.get_editor_property("hidden") or abs(lit["scale"] - 1) > 1e-3 \
                or not any(abs(colour.r - c.r) < 1e-3 and abs(colour.g - c.g) < 1e-3 and abs(colour.b - c.b) < 1e-3 for c in allowed):
            raise RuntimeError(f"Taken, the saber must light up in one of the web's colours: {lit}")
        player.set_control_rotation(u.Rotator(yaw=feet_look.yaw + 180, pitch=-5, roll=0))  # (into the room)
        yield from frames(.5)
        rest_rot = u.Rotator(**{a: getattr(model.root_component.get_editor_property("relative_rotation"), a) for a in ("roll", "pitch", "yaw")})  # (a copy)
        rest_arm = round(arm_offset(), 3)
        swings = prop("Swings")
        yield from photo("held")

        # 3. a click swings it; a second inside the cooldown does nothing more
        yield from click(.05)
        mid = u.Rotator(**{a: getattr(model.root_component.get_editor_property("relative_rotation"), a) for a in ("roll", "pitch", "yaw")})
        arm = arm_offset()
        again = ctrl.call_method("SwingHeld", (model,))
        again = again[0] if isinstance(again, tuple) else again
        swing = {"step": "click", "swings": prop("Swings") - swings, "k": round(prop("SwingK"), 3), "level": prop("LastSwingLevel"),
                 "swingT": round(prop("SwingT"), 3), "turnDeg": round(sum(abs((getattr(mid, a) - getattr(rest_rot, a) + 180) % 360 - 180) for a in ("roll", "pitch", "yaw")), 2),
                 "armOffsetCm": round(arm, 2), "restArmCm": rest_arm, "again": bool(again), "mid": [round(mid.roll, 2), round(mid.pitch, 2), round(mid.yaw, 2)],
                 "rest": [round(rest_rot.roll, 2), round(rest_rot.pitch, 2), round(rest_rot.yaw, 2)], "held": held(), "table": [[round(r.roll, 1), round(r.pitch, 1), round(r.yaw, 1)] for r in list(prop("SwingRot"))[::5]],
                 "world": [round(a, 2) for a in (model.get_actor_rotation().roll, model.get_actor_rotation().pitch, model.get_actor_rotation().yaw)],
                 "parent": str(model.get_attach_parent_actor().get_name()) if model.get_attach_parent_actor() else None}
        result["play"].append(swing)
        if swing["swings"] != 1 or abs(swing["k"] - 0.5) > 1e-3 or swing["level"] != 1 or swing["swingT"] <= 0 or not again or held() != index \
                or swing["turnDeg"] < 5 or arm < rest_arm + 0.5:
            raise RuntimeError(f"A click must swing the saber once, the arm with it, and keep it in the hand: {swing}")
        yield from photo("swing")
        yield from frames(.6)
        after = u.Rotator(**{a: getattr(model.root_component.get_editor_property("relative_rotation"), a) for a in ("roll", "pitch", "yaw")})
        settle = {"step": "settled", "swingT": prop("SwingT"), "armOffsetCm": round(arm_offset(), 3),
                  "rotDiff": round(sum(abs((getattr(after, a) - getattr(rest_rot, a) + 180) % 360 - 180) for a in ("roll", "pitch", "yaw")), 3)}
        result["play"].append(settle)
        if settle["swingT"] != 0 or settle["rotDiff"] > 0.1 or abs(settle["armOffsetCm"] - rest_arm) > 0.05:
            raise RuntimeError(f"After the swing the saber and the arm must be back at the held pose: {settle}")

        # 4. a fast look swings it too
        swings = prop("Swings")
        look = player.get_control_rotation()
        player.set_control_rotation(u.Rotator(yaw=look.yaw + 40, pitch=look.pitch, roll=0))
        yield from frames(.1)
        fast = {"step": "fast look", "swings": prop("Swings") - swings, "k": round(prop("SwingK"), 3), "level": prop("LastSwingLevel")}
        result["play"].append(fast)
        if fast["swings"] != 1 or fast["k"] <= 0.34:
            raise RuntimeError(f"Turning faster than SABER.swingSpeed must swing it: {fast}")
        yield from frames(.6)

        # 4b. #3246: close to the pegboard the blade burns it (Saber.burnCheck): a soot mark, the hot edge, the sizzle, `cuts`
        burns = prop("Burns")
        pawn.set_actor_location(u.Vector(at.x + 55, at.y + 40, floor + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), at + u.Vector(0, 40, 0)))
        yield from frames(.3)
        for _ in range(3):
            if prop("Burns") > burns:
                break
            yield from click(.5)
        mark = prop("LastBurn")
        burn = {"step": "burn", "burns": prop("Burns") - burns, "at": xyz(mark.get_world_location()) if mark else None,
                "side": round(mark.get_editor_property("decal_size").y * 2, 2) if mark else None}
        result["play"].append(burn)
        side = 9.0
        if burn["burns"] < 1 or not mark or not (0.75 * side - 0.05 <= burn["side"] <= 1.25 * side + 0.05):
            raise RuntimeError(f"The blade must burn the pegboard close by: {burn}")
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), mark.get_world_location()))
        yield from frames(.2)
        yield from photo("burn")
        pawn.set_actor_location(u.Vector(at.x + 95, at.y, floor + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)

        # 5. E at its home hangs it back
        player.set_control_rotation(feet_look)
        yield from frames(.6)  # (turning back is a fast look too: let that swing end)
        yield from photo("aim-home")
        try:
            aims = hand.call_method("AimsHome")
        except Exception as e:  # noqa: BLE001
            aims = repr(e)
        result["play"].append({"step": "aim home", "aims": str(aims), "hit": round(hand.get_editor_property("HitDistance"), 2),
                               "home": xyz(list(hand.get_editor_property("HomeLocation"))[index]), "eye": xyz(player.player_camera_manager.get_camera_location()),
                               "homeKnown": list(hand.get_editor_property("HomeKnown"))[index], "grab": round(list(hand.get_editor_property("GrabRadius"))[index], 2),
                               "hitActor": (lambda a: a.get_actor_label() + "/" + a.get_name() if a else None)(hand.get_editor_property("HitActor"))})
        yield from key("E", .3)
        back = {"step": "hang back", "held": held(), "puts": prop("Puts"), "at": xyz(model.get_actor_location()),
                "coreHidden": core.get_editor_property("hidden"), "glowHidden": glow.get_editor_property("hidden"), "lit": prop("Held")}
        result["play"].append(back)
        if held() != -1 or prop("Puts") != 1 or prop("Held") or (model.get_actor_location() - home.translation).length() > 0.5 \
                or not core.get_editor_property("hidden") or not glow.get_editor_property("hidden"):
            raise RuntimeError(f"E must hang the saber back, switched off: {back} {result['play'][-2]}")
        yield from photo("back")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_SABER_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
