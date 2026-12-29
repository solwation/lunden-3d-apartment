"""#2837: the session's start look on the ordinary L_Lunden (BFL_LundenSave.GetLookCode / SetLookCode, the web's
src/olofname.js sessionStartLook as src/main.js and src/ghosts.js use it at start).

Two Play sessions on the stock map, the save slots set aside by save_isolation:
1. A saved name that holds the rule's part in another case starts in the start look (olof-drive.json's code for this
   month) on every own figure (GetLookCode, the mirror's figure, the presence frame), the saved look stays untouched, a
   rename keeps the look for the session, and a code applied in the look menu (Utseende, its own Apply) holds and is saved.
2. A name without the part (an accented letter does not count, as on the web) starts in the saved look.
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
import save_isolation

UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
MAP = "/Game/Lunden/Maps/L_Lunden"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
MENU = "/Game/Lunden/Avatar/Looks/WBP_LundenLookMenu.WBP_LundenLookMenu_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
START = json.loads((TOOLS / "olof-drive.json").read_text(encoding="utf-8"))["look"]
SAMPLES = json.loads((TOOLS / "avatar-looks.json").read_text(encoding="utf-8"))["choiceSamples"]
SAVED, EDITED = SAMPLES[0]["code"], SAMPLES[-1]["result"]
FIRST_NAME, OTHER_NAME, RENAMED = "wOLOFsson", "Ólof", "Klara"
OUT = PROJECT / "Saved/SessionStartLook2837"

u.AutomationScheduler.set_latent_command_timeout(300)


def start_code():
    month = datetime.datetime.now().month
    return START["summerCode"] if START["summer"][0] <= month <= START["summer"][1] else START["code"]


@u.AutomationScheduler.add_latent_command
def session_start_look_test():
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The composed map is required")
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
        for _ in range(30):
            yield from wait("settling")
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        return game, pawn.get_controller(), avatar.get_editor_property("Look"), network

    def frame_look(network, name):
        bridge = OUT / name
        bridge.mkdir(exist_ok=True)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(bridge).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        return frame[2] if len(frame) > 2 else f"<{frame}>"

    def stop():
        LEVELS.editor_request_end_play()
        while UWS.get_game_world():
            yield from wait("ending play")

    try:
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
        check("a rename keeps it for the session", store.call_method("GetLookCode", (game,)) == want)
        ui = [c for c in controller.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C"]
        if len(ui) != 1:
            raise RuntimeError("No BPC_LundenUI on the player controller")
        ui[0].get_editor_property("Menu").call_method("OpenExtension", (u.load_class(None, MENU),))
        menu = None
        while menu is None:
            menu = next((w for w in u.ObjectIterator(u.load_class(None, MENU))
                         if not w.get_name().startswith("Default__") and w.get_world() == game), None)
            if menu is None:
                yield from wait("opening Utseende")
        menu.get_editor_property("CodeBox").set_text(EDITED)
        applied = menu.call_method("Apply")
        seen["edit"] = {"applied": applied, "get": store.call_method("GetLookCode", (game,)), "saved": saved_look(game),
                        "mirror": look.get_editor_property("LookCode"), "want": EDITED}
        check("a look edit holds and is saved", applied and seen["edit"]["get"] == seen["edit"]["saved"] == seen["edit"]["mirror"] == EDITED,
              seen["edit"])
        check("an ordinary look hides the portrait", not portrait.is_visible())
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
        (OUT / "result.json").write_text(json.dumps({"checks": checks, "seen": seen}, ensure_ascii=False, indent=1), encoding="utf-8")
        u.log(f"LUNDEN_SESSION_START_LOOK_OK {len(checks)}")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
