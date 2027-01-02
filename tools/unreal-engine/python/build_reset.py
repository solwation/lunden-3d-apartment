"""#2625: "Återställ hemmet" in the menu, /Game/Lunden/Save/WBP_LundenReset (ui-extensions.json menuButtons row ResetHome).

    run-python.ps1 tools/unreal-engine/python/build_reset.py [--check | --force | --fresh]

After the web's #reset-confirm dialog (index.html, src/main.js resetHome, src/reset.js): it asks first; Återställ empties
only the active player's home (BFL_LundenSave.ResetHome keeps the name, the id and the look, as RESET_KEEP; the settings,
the bestiary and the other players' saves are not touched) and restarts the map, as the web reloads; Avbryt closes.
Before the reset, what the shared room has as ours (held, or put down by us) is sent home, as the web's reload makes the
room send home what a leaving player held (cloudflare/things.js leave): the restarted map starts with everything at home.
The place is not saved on the way out (BPC_LundenSave's EndPlay and timer), so the new map starts at START.
Build after build_save.py and build_shared_things.py and before build_ui.py. Logs LUNDEN_RESET_OK. The card is the web's
(#3122, menu_dialog.py); --fresh removes the package when the layout has changed, then run again without it.
"""
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import menu_dialog  # noqa: E402
import player_parts as pp  # noqa: E402

PATH = "/Game/Lunden/Save/WBP_LundenReset"
LIB = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
SAVER = "/Game/Lunden/Save/BPC_LundenSave"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedThings"
SPEC_TAG = "Lunden.SpecHash"
FUNCTIONS = ("ReleaseShared", "StopPlaceSave", "Confirm", "Cancel", "FitStage")
LAYOUT = "3122"  # a new value makes the widget tree anew
SPEC = menu_dialog.spec(__file__)
# index.html #reset-confirm
TITLE = "Återställa hemmet?"
BODY = ("Dörrar, lampor, saker och gardiner går tillbaka till hur det var från början. Teckningar som är uppsatta (delade), "
        "poängen och figurens utseende påverkas inte.")


def tree(wbp):
    dialog = menu_dialog.Dialog(wbp)
    body = dialog.card(None, TITLE, veil=0.85, title_px=22)
    dialog.paragraph(body, BODY, 12)
    row = dialog.row(body)
    dialog.go("BtnYes", row, "Återställ", pad=(0, 0, 5, 0))
    dialog.go("BtnNo", row, "Avbryt", alt=True, pad=(5, 0, 0, 0))


def build():
    wbp = menu_dialog.opened(PATH, tree, FUNCTIONS, LAYOUT, "build_reset.py")
    pp.variables(wbp, {"Going": pp.BOOL})
    pp.BP.compile_blueprint(wbp)
    functions(wbp)
    g = menu_dialog.construct(wbp, [("BtnYes", "Confirm", {}), ("BtnNo", "Cancel", {}), ("BtnCross", "Cancel", {})])
    g.run(wbp.generated_class().get_path_name() + ":FitStage")
    pp.compiled(wbp)
    return wbp


def functions(wbp):
    me = wbp.generated_class().get_path_name() + ":"
    sc, sv = pp.class_path(SHARED), pp.class_path(SAVER)

    # ReleaseShared(): every shared thing the room has as ours and not at home goes home (the web's leave)
    g, _ = pp.function(wbp, "ReleaseShared")
    char = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=char))
    found = g.pure("Actor:GetComponentByClass", target=char, ComponentClass=sc)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    things = pp.cast_component(g, found, SHARED)
    wire, k, _ = g.loop(g.get("WireIds", sc, things))
    mine = g.item(g.get("RoomMine", sc, things), k)
    away = g.pure("KismetStringLibrary:NotEqual_StrStr", A=g.item(g.get("RoomMode", sc, things), k), B="home")
    g.branch(g.op("BooleanAND", A=mine, B=away))
    command = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A="shared\tth\t", B=wire), B="\thome")
    g.run(sc + ":Send", things, Command=command)
    pp.BP.compile_blueprint(wbp)

    # StopPlaceSave(): BPC_LundenSave neither saves the place on its timer nor at EndPlay any more
    g, _ = pp.function(wbp, "StopPlaceSave")
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)  # the widget's owner (the menu's player)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    found = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=sv)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    saver = pp.cast_component(g, found, SAVER)
    for timer in ("AutoSave", "TryRestore"):
        g.run("KismetSystemLibrary:K2_ClearTimer", Object=saver, FunctionName=timer)
    g.set("Restored", False, sv, saver)
    pp.BP.compile_blueprint(wbp)

    # Confirm(): once; the shared things home, the place save off, the home reset, the map again (the web's reload)
    g, _ = pp.function(wbp, "Confirm")
    g.branch(g.op("Not_PreBool", A=g.get("Going")))
    g.set("Going", True)
    g.run(me + "ReleaseShared")
    g.run(me + "StopPlaceSave")
    g.run(LIB + ":ResetHome")
    g.run("GameplayStatics:SetGamePaused", bPaused=False)
    g.run("GameplayStatics:OpenLevel", LevelName=g.pure("KismetStringLibrary:Conv_StringToName",
                                                         InString=g.pure("GameplayStatics:GetCurrentLevelName", bRemovePrefixString=True)),
          bAbsolute=True, Options="")

    g, _ = pp.function(wbp, "Cancel")
    g.run("/Script/UMG.Widget:RemoveFromParent")
    pp.BP.compile_blueprint(wbp)

    menu_dialog.fit_stage(wbp)


def main(argv):
    if "--fresh" in argv:
        menu_dialog.remove(PATH)
        u.log("LUNDEN_RESET_OK fresh: run build_reset.py again")
        return
    exists = pp.ASSETS.does_asset_exist(PATH)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), SPEC_TAG) if exists else ""
    if "--check" in argv:
        if stored != SPEC:
            raise RuntimeError(f"{PATH} is not built from these inputs (stored {stored[:16]}, want {SPEC[:16]})")
    elif stored == SPEC and "--force" not in argv:
        u.log(f"LUNDEN_RESET {PATH}: unchanged, nothing saved")
    else:
        for needed in (LIB, pp.class_path(SAVER), pp.class_path(SHARED)):
            if not u.load_class(None, needed):
                raise RuntimeError(f"{needed} is missing: build build_save.py and build_shared_things.py first")
        wbp = build()
        pp.ASSETS.set_metadata_tag(wbp, SPEC_TAG, SPEC)
        if not pp.ASSETS.save_loaded_asset(wbp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + PATH)
    u.log("LUNDEN_RESET_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
