"""#2837: the session's start look on the ordinary L_Lunden (BFL_LundenSave.GetLookCode / SetLookCode, the web's
src/olofname.js sessionStartLook as src/main.js and src/ghosts.js use it at start).

Play sessions on the stock map, the save slots set aside by save_isolation:
1. A saved name that holds the rule's part in another case starts in the start look (olof-drive.json's code for this
   month) on every own figure (GetLookCode, the mirror's figure, the presence frame), the saved look stays untouched, a
   rename changes eligibility, and a code applied in the look menu (Utseende, its own Apply) holds and is saved.
2. A name without the part (an accented letter does not count, as on the web) starts in the saved look.
   #3401: enter the name during play, edit, shuffle, and restore the seasonal portrait in the mirror menu.
3. #3421: choose and roll a new face, switch portrait mode and restart with an explicit ordinary face.
Logs LUNDEN_SESSION_START_LOOK_OK <checks>.
"""
import datetime
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation
import viewport_capture
from png_export import export_png

RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()

UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
MAP = "/Game/Lunden/Maps/L_Lunden"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
MENU = "/Game/Lunden/Avatar/Looks/WBP_LundenLookMenu.WBP_LundenLookMenu_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
START = json.loads((TOOLS / "olof-drive.json").read_text(encoding="utf-8"))["look"]
LOOKS = json.loads((TOOLS / "avatar-looks.json").read_text(encoding="utf-8"))
SAMPLES = LOOKS["choiceSamples"]
SAVED, EDITED = next(s["encoded"] for s in LOOKS["samples"] if s["what"] == "everything at once"), SAMPLES[-1]["result"]
FIRST_NAME, OTHER_NAME, RENAMED = "wOLOFsson", "Ólof", "Klara"
OUT = PROJECT / "Saved/SessionStartLook2837"

u.AutomationScheduler.set_latent_command_timeout(600)


def start_code():
    month = datetime.datetime.now().month
    return aged(START["summerCode"] if START["summer"][0] <= month <= START["summer"][1] else START["code"])


def aged(code):
    """#3479: Olof's code with his years today, right after the digits."""
    now, (year, month, day) = datetime.datetime.now(), START["born"]
    digits = len(code) - len(code.lstrip("0123456789"))
    if digits == 12 and int(code[9:12]) < LOOKS["height"]["adult"]:
        return code  # a child's figure
    return f"{code[:digits]}s{100 + now.year - year - ((now.month, now.day) < (month, day))}{code[digits:]}"


@u.AutomationScheduler.add_latent_command
def session_start_look_test():
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The composed map is required")
    if RHI:
        # Repeatable daylight for the web comparison. Change only the unsaved test world.
        sky, = u.GameplayStatics.get_all_actors_with_tag(UWS.get_editor_world(), "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                                   "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.set_editor_property("tags", ["test:3401-camera"])
    OUT.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    store = u.get_default_object(u.load_class(None, SAVE))
    deadline = time.monotonic() + 270
    checks, seen = [], {}
    want = start_code()

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}")
        yield

    def check(label, ok, detail=""):
        if not ok:
            raise RuntimeError(f"{label}: {detail}")
        checks.append(label)

    def saved_look(world):
        return str(store.call_method("LoadSave", (world,)).get_editor_property("LookCode"))

    def play():
        """Starts PIE; returns (game, controller, the mirror's figure's look, the network component)."""
        LEVELS.editor_request_begin_play()
        while True:
            game = UWS.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            mirrors = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR)) if pawn else []
            avatar = mirrors[0].get_editor_property("Avatar") if mirrors else None
            if avatar:
                break
            yield from wait("starting the ordinary map and its mirror")
        # #3279: streaming can hold the world still for the first hundred frames.
        while u.GameplayStatics.get_time_seconds(game) < 1.5:
            yield from wait("waiting for the mirror to tick")
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        return game, pawn.get_controller(), avatar.get_editor_property("Look"), network

    def frame_look(network, name):
        bridge = OUT / name
        bridge.mkdir(exist_ok=True)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(bridge).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        return frame[2] if len(frame) > 2 else f"<{frame}>"

    def main_menu(controller):
        ui = [c for c in controller.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C"]
        if len(ui) != 1:
            raise RuntimeError("No BPC_LundenUI on the player controller")
        return ui[0].get_editor_property("Menu")

    def open_menu(controller):
        main_menu(controller).call_method("OpenExtension", (u.load_class(None, MENU),))
        menu = None
        while menu is None:
            menu = next((w for w in u.ObjectIterator(u.load_class(None, MENU))
                         if not w.get_name().startswith("Default__") and w.get_world() == game), None)
            if menu is None:
                yield from wait("opening Utseende")
        return menu

    def has_reset(menu):
        return menu.get_editor_property("BtnReset").get_visibility() != u.SlateVisibility.COLLAPSED

    def click(menu, action):
        menu.get_editor_property("Btn" + action).get_editor_property("on_clicked").broadcast()

    def menu_picture(filename):
        if RHI:
            for _ in range(12):
                yield from wait("updating the preview")
            target = OUT / filename
            target.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{target.as_posix()}" -nosuffix', controller)
            while not target.is_file() or target.stat().st_size < 32:
                yield from wait("capturing the look menu")
            viewport_capture.verify(target, None)

    def stop():
        LEVELS.editor_request_end_play()
        while UWS.get_game_world():
            yield from wait("ending play")

    def ordinary_portrait(figure):
        component = figure.get_editor_property("PortraitMesh")
        mesh = component.get_skeletal_mesh_asset() if component else None
        return mesh and mesh.get_name() == "SKM_LundenAvatarPortrait" and component.is_visible()

    def picture(name):
        # Wait for the new height to reach the head socket before framing the figure.
        for _ in range(5):
            yield from wait("settling the figure")
        figure = look.get_editor_property("Figure")
        seen.setdefault("glasses", {})[name] = figure.get_morph_target("olof_specs")
        fixed = name in ("edited", "reset")
        check(name + " glasses follow the face", abs(seen["glasses"][name] - int(fixed)) < 1e-5, seen["glasses"])
        morphs = json.loads((TOOLS / "avatar-parts.json").read_text(encoding="utf-8"))["shape"]["face"]["morphs"]
        weights = {m["name"]: figure.get_morph_target(m["name"]) for m in morphs}
        seen.setdefault("shape", {})[name] = weights
        if fixed:
            check(name + " clears ordinary head weights", all(abs(v) < 1e-5 for k, v in weights.items() if k != "neck"), weights)
        if name in ("selected", "again"):
            check(name + " same shape as direct", weights == seen["shape"]["direct"], seen["shape"])
        if name == "jaw":
            check("jaw changes shape", weights != seen["shape"]["direct"], weights)
        if not RHI:
            return
        pawn = u.GameplayStatics.get_player_character(game, 0)
        view, = u.GameplayStatics.get_all_actors_with_tag(game, "test:3401-camera")
        capture = view.capture_component2d
        target = u.RenderingLibrary.create_render_target2d(game, 680, 740, u.TextureRenderTargetFormat.RTF_RGBA8)
        target.set_editor_property("target_gamma", 2.2)
        capture.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                       "capture_every_frame": False, "capture_on_movement": False, "hidden_actors": [pawn],
                                       "always_persist_rendering_state": True, "fov_angle": 60})
        head = figure.get_socket_location("head")
        eye = head + look.get_owner().get_actor_forward_vector() * 73 + u.Vector(0, 0, 2)
        view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, head - u.Vector(0, 0, 12)), False, True)
        (OUT / (name + ".png")).unlink(missing_ok=True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            capture.capture_scene()
            yield
        export_png(u.RenderingLibrary.export_render_target, game, target, OUT, name, 680, 740)

    # Direct application on a never-portrait figure distinguishes accessory fit from stale portrait offsets.
    comparison = "044000003150c1k8w64a7g42q40f132x3i6z98m40"

    def portraits():
        # #3399. Exercise the menu -> mirror -> peer frame path before taking
        # the two views from tools/verify-avatar-head.html on the same codes.
        menu = yield from open_menu(controller)
        cases = json.loads((TOOLS / "avatar-parts.json").read_text(encoding="utf-8"))["portrait"]["codes"]
        if RHI:
            view, = u.GameplayStatics.get_all_actors_with_tag(game, "test:3401-camera")
            capture = view.capture_component2d
            target = u.RenderingLibrary.create_render_target2d(game, 360, 360, u.TextureRenderTargetFormat.RTF_RGBA8)
            target.set_editor_property("target_gamma", 2.2)
            capture.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                           "capture_every_frame": False, "capture_on_movement": False,
                                           "hidden_actors": [u.GameplayStatics.get_player_pawn(game, 0)],
                                           "projection_type": u.CameraProjectionMode.ORTHOGRAPHIC, "ortho_width": 36.0,
                                           "always_persist_rendering_state": True})
        for i, code in enumerate(cases):
            menu.get_editor_property("CodeBox").set_text(code)
            check("apply web face " + code, menu.call_method("Apply"))
            for _ in range(5):
                yield from wait("applying web portrait")
            sent = frame_look(network, f"portrait-{i}")
            # All six wire fixtures include an explicit build k. The web's encodeAvatarLook
            # drops the redundant d (nearest build for old clients) when saving the menu code.
            check("explicit build and legacy fallback " + code, "k" in code and code[-2:] in ("d0", "d1", "d2"))
            saved = code[:-2]
            check("mirror and peer code " + code, ordinary_portrait(look) and
                  look.get_editor_property("LookCode") == sent == saved_look(game) == saved, sent)
            if RHI:
                figure = look.get_editor_property("Figure")
                u.AutomationLibrary.finish_loading_before_screenshot()
                for angle in ("front", "profile"):
                    name = f"portrait-{angle}-{i}"
                    (OUT / (name + ".png")).unlink(missing_ok=True)
                    for _ in range(10):
                        bone = figure.get_socket_transform("head", u.RelativeTransformSpace.RTS_WORLD)
                        center = bone.translation + u.Vector(0, 0, 9.6)
                        direction = u.Vector(0, 1, 0) if angle == "front" else u.Vector(1, -.02, 0)
                        eye = center + bone.rotation.rotate_vector(direction) * 55
                        view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, center), False, True)
                        capture.capture_scene()
                        yield from wait(name)
                    export_png(u.RenderingLibrary.export_render_target, game, target, OUT, name, 360, 360)
        menu.call_method("Done")

    try:
        # #3399: same fresh appearance as the web. A name entered after spawn changes the seed,
        # while reads and renames alone never write an appearance to the save.
        editor = UWS.get_editor_world()
        check("blank appearance", store.call_method("SetPlayerName", ("", editor)) and store.call_method("SetLookCode", ("", editor)))
        game, controller, look, network = yield from play()
        seen["fresh"] = {}
        for name, code in LOOKS["freshLooks"].items():
            if name:
                check("enter name " + name, store.call_method("SetPlayerName", (name, game)))
            got = store.call_method("GetLookCode", (game,))
            seen["fresh"][name] = got
            check("same start as web " + name, got == code and saved_look(game) == "", (got, code))
            until = u.GameplayStatics.get_time_seconds(game) + 1.0
            while look.get_editor_property("LookCode") != code and u.GameplayStatics.get_time_seconds(game) < until:
                yield from wait("refreshing the new player's mirror")
            cache = controller.get_component_by_class(u.load_class(None, "/Game/Lunden/Save/BPC_LundenSave.BPC_LundenSave_C"))
            check("new player wears the generated portrait " + name,
                  ordinary_portrait(look) and look.get_editor_property("LookCode") == code,
                  [look.get_editor_property(k) for k in ("LookCode", "IsSelfMirror", "LastLookSeed")] +
                  [cache.get_editor_property(k) for k in ("SessionSeed", "SessionLook")])
        yield from portraits()
        yield from stop()

        editor = UWS.get_editor_world()
        if not (store.call_method("SetPlayerName", (FIRST_NAME, editor)) and store.call_method("SetLookCode", (SAVED, editor))):
            raise RuntimeError("Could not prepare the save")
        if store.call_method("GetLookCode", (editor,)) != SAVED:
            raise RuntimeError("Without a player the getter is not the saved look")

        # 1. A name with the part
        game, controller, look, network = yield from play()
        seen["first"] = {"get": store.call_method("GetLookCode", (game,)), "saved": saved_look(game),
                         "mirror": look.get_editor_property("LookCode"), "frame": frame_look(network, "first"), "want": want}
        check("the session starts in the start look", seen["first"]["get"] == want, seen["first"])
        check("the saved look is untouched", seen["first"]["saved"] == SAVED, seen["first"])
        check("the mirror's figure wears it", seen["first"]["mirror"] == want, seen["first"])
        check("the presence frame carries it", seen["first"]["frame"] == want, seen["first"])
        portrait = look.get_editor_property("PortraitMesh")
        mesh = portrait.get_skeletal_mesh_asset() if portrait else None
        check("the mirror wears Olof's portrait", mesh and mesh.get_name() == "SKM_LundenOlofPortrait" and portrait.is_visible())
        check("the mirror uses the portrait materials", [portrait.get_material(i).get_name() for i in range(2)]
              == ["M_OlofPortraitSkin", "M_OlofPortraitPlain"])
        weights = {"speech": .6, "smile": .2, "blink": 1., "gaze_right": -.5, "gaze_up": .5}
        if hasattr(mesh, "get_all_morph_target_names"):
            check("all five portrait morphs imported", set(weights) <= set(map(str, mesh.get_all_morph_target_names())))
        pose = {"MouthValue": .6, "ExprSmile": .2, "BlinkValue": 1., "GazeX": -.0021, "GazeY": .0013}
        previous = {k: look.get_editor_property(k) for k in pose}
        for values in (pose, previous):
            for key, value in values.items():
                look.set_editor_property(key, value, u.PropertyAccessChangeNotifyMode.NEVER)
            look.call_method("PushLifeMaterial", ())
            if values is pose:
                got = {name: portrait.get_morph_target(name) for name in weights}
                check("the head follows speech, smile, blink and gaze", all(abs(got[k] - v) < 1e-5 for k, v in weights.items()), got)
        check("a session edit keeps the portrait out of the save",
              store.call_method("SetLookCode", (want, game)) and saved_look(game) == want.removesuffix("s9")
              and store.call_method("GetLookCode", (game,)) == want)
        store.call_method("SetPlayerName", (RENAMED, game))
        plain = want.removesuffix("s9")
        code = store.call_method("GetLookCode", (game,))
        check("a rename immediately removes portrait eligibility", code == plain, [code, plain])
        until = u.GameplayStatics.get_time_seconds(game) + 1.0
        while look.get_editor_property("LookCode") != plain and u.GameplayStatics.get_time_seconds(game) < until:
            yield from wait("showing a non-portrait after rename")
        check("renamed mirror wears an ordinary head", look.get_editor_property("LookCode") == plain
              and ordinary_portrait(look), [look.get_editor_property("LookCode"), plain, ordinary_portrait(look)])
        menu = yield from open_menu(controller)
        editable = [c["key"] for c in LOOKS["choices"] if c["key"] != "face"]
        check("ordinary choices", list(menu.get_editor_property("ChoiceKeys")) == editable and has_reset(menu))
        click(menu, "Tab2")
        check("portrait hidden", menu.get_editor_property("BtnFace9").get_visibility() == u.SlateVisibility.COLLAPSED)
        click(menu, "Face9")
        check("hidden portrait rejected", look.get_editor_property("LookCode") == plain)

        def others():
            return {k: look.call_method("ChoiceValue", (k,)) for k in editable}

        before = others()
        for number in range(9):
            click(menu, "Face" + str(number))
            check(f"list face {number} only", look.get_editor_property("Face") == number and others() == before
                  and menu.get_editor_property("CurrentFace") == number, [before, others()])
        click(menu, "Face3")
        yield from menu_picture("ordinary-menu.png")
        for i in range(10):
            previous = look.get_editor_property("Face")
            click(menu, "RandomFace")
            current = look.get_editor_property("Face")
            check(f"roll {i} changes only the face", previous != current and 0 <= current <= 8 and others() == before
                  and ordinary_portrait(look) and saved_look(game) == look.get_editor_property("LookCode"), [previous, current])
        menu.get_editor_property("BtnRandom").get_editor_property("on_clicked").broadcast()
        shuffled = store.call_method("GetLookCode", (game,))
        check("ordinary shuffle is editable", shuffled and shuffled == look.get_editor_property("LookCode") == saved_look(game)
              and not shuffled.endswith("s9") and ordinary_portrait(look), shuffled)
        menu.get_editor_property("CodeBox").set_text(EDITED)
        applied = menu.call_method("Apply")
        seen["edit"] = {"applied": applied, "get": store.call_method("GetLookCode", (game,)), "saved": saved_look(game),
                        "mirror": look.get_editor_property("LookCode"), "want": EDITED}
        check("a look edit holds and is saved", applied and seen["edit"]["get"] == seen["edit"]["saved"] == seen["edit"]["mirror"] == EDITED,
              seen["edit"])
        check("an ordinary look wears the selected face", ordinary_portrait(look) and look.get_editor_property("Face") == 8)
        menu.call_method("Done")
        yield from stop()

        # 2. A name without the part
        editor = UWS.get_editor_world()
        store.call_method("SetPlayerName", (OTHER_NAME, editor))
        game, controller, look, network = yield from play()
        seen["other"] = {"get": store.call_method("GetLookCode", (game,)), "mirror": look.get_editor_property("LookCode"),
                         "frame": frame_look(network, "other"), "want": EDITED}
        check("another name starts in the saved look", seen["other"]["get"] == seen["other"]["mirror"] == EDITED, seen["other"])
        check("its presence frame carries the saved look", seen["other"]["frame"] == EDITED, seen["other"])
        if RHI:
            sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                       "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky.call_method("UpdateSky")
            pawn = u.GameplayStatics.get_player_character(game, 0)
            v = LOOKS["mirror"]["view"]
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(*v["unreal"]) + u.Vector(0, 0, half + 3), False, True)
            controller.set_control_rotation(u.Rotator(yaw=v["unrealYaw"], pitch=-5))
            for _ in range(24):
                yield from wait("settling at the mirror")

        check("comparison on a never-portrait figure", look.call_method("ApplyLook", (comparison,)) and ordinary_portrait(look)
              and look.get_editor_property("LookCode") == comparison, look.get_editor_property("LookCode"))
        yield from picture("direct")
        store.call_method("SetPlayerName", ("", game))
        main = main_menu(controller)
        main.get_editor_property("NameBox").set_text(u.Text(FIRST_NAME))
        main.get_editor_property("BtnPlay").get_editor_property("on_clicked").broadcast()
        for _ in range(8):
            yield from wait("updating the mirror on name entry")

        def verify(label, expected=None):
            code = store.call_method("GetLookCode", (game,))
            portrait = look.get_editor_property("PortraitMesh")
            mirror = look.get_editor_property("LookCode")
            frame = frame_look(network, "second")
            seen[label] = {"get": code, "mirror": mirror, "frame": frame, "saved": saved_look(game)}
            check(label, (expected is None or code == expected) and code.endswith("s9")
                  and code == mirror == frame and portrait and portrait.is_visible()
                  and portrait.get_skeletal_mesh_asset().get_name() == "SKM_LundenOlofPortrait", seen[label])
            return code

        verify("entering the name dresses the mirror immediately", want)
        main.call_method("Open", (False,))
        menu = yield from open_menu(controller)
        free = ("height bodyBuild neck top cut pattern sleeves outer outerMode legs pants shoeModel shoes socks "
                "hat glasses earrings phones necklace ring bracelet watch metal kind")  # (#3489: Barn or Vuxen is free for him too)
        keys = list(menu.get_editor_property("ChoiceKeys"))
        check("only the free choices and reset", keys == free.split() and has_reset(menu), keys)

        def face_fields():
            return {c["key"]: look.call_method("ChoiceValue", (c["key"],)) for c in LOOKS["choices"] if c["key"] not in keys}

        face = face_fields()
        check("portrait locks the face preset", face["face"] == 0, face)
        # Expected values from encodeAvatarLook(keepOlofFace(name, decodeAvatarLook(code, name))) + "s9".
        for code, expected in ((SAVED, "012300103177c1u10k6a2g12q31f51x1i2z33v49p1m22s9"),
                               ("1233541", "023300103c1q30v49s9"),
                               ("422334111160c33u18k0a0g2q13f21x23i2z33v1p21m22", "022300103160c1k0a0g2q33f21x3i2z33v49p1m22s9"),
                               # #3469: grey hair packed in with the build and the neck, a packed ring
                               ("412340100177c767u90k990e828w88j828n38t828g474q104f112i187z195p594m89", "012300103177c1u10k8a8g44q34f112x4i10z195v49p4m89s9"),
                               (EDITED, "031100103150c1k8a1g3q31f22x4i5z99v49p1m67s9")):
            menu.get_editor_property("CodeBox").set_text(code)
            check("apply " + code, menu.call_method("Apply"))
            verify("keep face " + code, aged(expected))
            check("save without portrait marker", saved_look(game) == expected[:-2], saved_look(game))
        menu.get_editor_property("CodeBox").set_text("invalid")
        check("bad code rejected", not menu.call_method("Apply"))
        verify("bad code keeps the portrait", expected)
        click(menu, "Tab2")
        yield from menu_picture("menu.png")

        yield from picture("edited")
        for action in ("Next", "Tab1", "Tab3", "colour", "Random", "Reset"):
            previous = store.call_method("GetLookCode", (game,))
            if action == "colour":
                click(menu, "_top_" + str(int(look.call_method("ChoiceValue", ("top",)) == 0)))
            else:
                click(menu, action)
            code = verify(action, want if action == "Reset" else None)
            check(action + " keeps every portrait field", face_fields() == face, face_fields())
            if action in ("colour", "Random"):
                check(action + " changes the code", code != previous, code)
        yield from picture("reset")
        click(menu, "Tab2")
        check("Olof is selectable", menu.get_editor_property("BtnFace9").get_visibility() == u.SlateVisibility.VISIBLE)
        click(menu, "RandomFace")
        check("roll away from portrait", ordinary_portrait(look) and list(menu.get_editor_property("ChoiceKeys")) == editable)
        click(menu, "Face0")
        check("explicit neutral", ordinary_portrait(look) and look.get_editor_property("Face") == 0)
        click(menu, "Face9")
        verify("portrait selected again")
        menu.get_editor_property("CodeBox").set_text(EDITED)
        menu.call_method("Apply")
        clothes = {k: look.call_method("ChoiceValue", (k,)) for k in keys}
        click(menu, "Face6")
        selected = saved_look(game)
        check("named ordinary face", ordinary_portrait(look) and look.get_editor_property("Face") == 6 and "s9" not in selected
              and selected == frame_look(network, "opt-out") == look.get_editor_property("LookCode"), selected)
        check("clothes preserved", all(look.call_method("ChoiceValue", (k,)) == v for k, v in clothes.items()))
        check("same ordinary code as direct selection", selected == comparison, selected)
        yield from menu_picture("selected-menu.png")
        check("mirror preview is paused", u.GameplayStatics.is_game_paused(game))
        yield from picture("selected")
        click(menu, "Face3")
        check("another ordinary face during pause", look.get_editor_property("Face") == 3 and ordinary_portrait(look)
              and look.get_editor_property("LookCode") == comparison.replace("w64", "w34"))
        yield from picture("jaw")
        click(menu, "Face6")
        check("back to the same face without unpausing", u.GameplayStatics.is_game_paused(game)
              and look.get_editor_property("LookCode") == comparison == saved_look(game))
        yield from picture("again")
        click(menu, "_eyes_" + str(int(look.call_method("ChoiceValue", ("eyes",)) == 0)))
        chosen = saved_look(game)
        check("ordinary edit remains unlocked", chosen != selected and ordinary_portrait(look) and "s9" not in chosen)
        menu.call_method("Done")
        yield from stop()

        game, controller, look, network = yield from play()
        seen["restart"] = {"saved": saved_look(game), "get": store.call_method("GetLookCode", (game,)),
                           "mirror": look.get_editor_property("LookCode"), "frame": frame_look(network, "restart")}
        check("same name keeps chosen face after restart", ordinary_portrait(look) and look.get_editor_property("Face") == 6
              and set(seen["restart"].values()) == {chosen}, seen["restart"])
        store.call_method("SetPlayerName", ("Olof 2", game))
        for _ in range(8):
            yield from wait("refreshing after name change")
        verify("different eligible name gets the default", want)
        (OUT / "result.json").write_text(json.dumps({"checks": checks, "seen": seen}, ensure_ascii=False, indent=1), encoding="utf-8")
        u.log(f"LUNDEN_SESSION_START_LOOK_OK {len(checks)}")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
