"""#2712: the authorised manual report dialog in paused L_Lunden PIE, served by the launcher's real ReportBridge and a
local Worker (cloudflare/dev.mjs) from unreal/Launcher.Tests ReportBridgeTests.ServesTheGameDialogInPie.

LUNDEN_TEST_REPORT_HARNESS is the shared directory (the harness writes "ready"; this test writes "expected.json" and
"done"); LUNDEN_TEST_PRIVATE_CODE is the admin code (the local Worker checks it like production; it is never written
anywhere); LUNDEN_TEST_REPORT_EVIDENCE receives the dialog pictures. The flow: a denied login, the real login, a report
without a picture whose first reply is lost (the retry keeps its id), a report with the game-view screenshot, Logga ut.
"""
import json
import os
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MENU = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
REPORT = "/Game/Lunden/UI/Report/WBP_LundenReport.WBP_LundenReport_C"
HARNESS = os.environ.get("LUNDEN_TEST_REPORT_HARNESS", "")
CODE = os.environ.get("LUNDEN_TEST_PRIVATE_CODE", "")
EVIDENCE = os.environ.get("LUNDEN_TEST_REPORT_EVIDENCE", "")
PLAIN = "Syntetisk felanmälan #2712 utan bild: \"citat\", komma, snedstreck \\ och\nen andra rad."
PICTURED = "Syntetisk felanmälan #2712 med skärmbild av spelvyn."
WORDS = {  # build_report.py WORDS
    "out": "Ange din adminkod för att öppna rapporteringen.",
    "denied": "Inloggningen misslyckades.",
    "in": "Inloggad. Skriv rapporten och välj Skicka rapport.",
    "net": "Kunde inte ansluta. Försök igen; texten finns kvar.",
    "shot": "Skärmbilden är vald. Du kan ersätta eller ta bort den före sändning.",
    "noshot": "Skärmbilden är borttagen. Rapporten kan skickas utan spelbild.",
    "sent0": "Rapporten utan bilder är sparad och väntar på granskning.",
    "sent1": "Rapporten med 1 bild är sparad och väntar på granskning.",
}


def wait_for(predicate, seconds, description):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        result = predicate()
        if result:
            return result
        yield
    raise RuntimeError("Timed out waiting for " + description)


def click(panel, field):
    clicked = panel.get_editor_property(field).get_editor_property("on_clicked")
    if not clicked.is_bound():
        raise RuntimeError(field + " has no click handler")
    clicked.broadcast()


def status(panel):
    return str(panel.get_editor_property("Status").get_content().get_text())


def visible(panel, field):
    return panel.get_editor_property(field).get_visibility() == u.SlateVisibility.VISIBLE


u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    if not HARNESS or not CODE or not EVIDENCE:
        raise RuntimeError("Run from ReportBridgeTests.ServesTheGameDialogInPie with a code and an evidence directory.")
    harness = Path(HARNESS)
    yield from wait_for(lambda: (harness / "ready").exists(), 120, "the launcher's report bridge")
    if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
        raise RuntimeError("The composed world is required.")
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    component_class = u.load_class(None, MENU)
    panel_class = u.load_class(None, REPORT)
    isolated = save_isolation.isolate()
    output = Path(EVIDENCE)
    output.mkdir(parents=True, exist_ok=True)
    steps = []
    try:
        levels.editor_request_begin_play()
        world = yield from wait_for(editor.get_game_world, 35, "the native PIE world")
        controller = yield from wait_for(lambda: u.GameplayStatics.get_player_controller(world, 0), 15, "the player")
        for _ in range(30):
            yield  # (a settled first frame for the screenshot)
        component = controller.get_component_by_class(component_class)
        menu = yield from wait_for(lambda: component.get_editor_property("Menu"), 10, "the stock menu")
        menu.call_method("Open", (False,))

        def find():
            return [w for w in u.ObjectIterator(panel_class) if w.get_world() == world and w.is_in_viewport()]

        click(menu, "ExtReport")
        panel, = find()  # (constructed by the click; the state request goes on its first tick)
        panel.set_editor_property("BridgePath", str(harness / "bridge"))

        def expect(key, seconds=25):
            try:
                yield from wait_for(lambda: status(panel) == WORDS[key], seconds, key)
            except RuntimeError as err:
                raise RuntimeError(f"{err}: the status reads {status(panel)!r}") from err
            steps.append(key)

        def picture(name):
            files = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
            before = set(files.rglob("*.png"))
            u.SystemLibrary.execute_console_command(world, "shot showui", controller)
            capture = yield from wait_for(
                lambda: next((p for p in set(files.rglob("*.png")) - before if p.stat().st_size), None), 15, name)
            yield
            shutil.copyfile(capture, output / name)

        yield from expect("out")
        if not visible(panel, "LoginBox") or visible(panel, "ReportBox"):
            raise RuntimeError("Signed out, only the login box belongs open.")
        if not u.GameplayStatics.is_game_paused(world):
            raise RuntimeError("The report dialog released the menu pause.")
        yield from picture("felanmalan-inloggning.png")

        code = panel.get_editor_property("Code")
        code.set_text(u.Text("fel kod"))
        click(panel, "LoginButton")
        if str(code.get_text()):
            raise RuntimeError("The code field must be cleared as soon as it is sent.")
        yield from expect("denied")
        code.set_text(u.Text(CODE))
        click(panel, "LoginButton")
        yield from expect("in")
        if visible(panel, "LoginBox") or not visible(panel, "ReportBox"):
            raise RuntimeError("Signed in, only the report box belongs open.")

        text = panel.get_editor_property("ReportText")
        text.set_text(u.Text(PLAIN))
        yield from picture("felanmalan-rapport.png")
        (harness / "drop-next").write_text("1")  # the receiver stores it, the reply is lost
        click(panel, "SendButton")
        yield from expect("net")
        if str(text.get_text()) != PLAIN:
            raise RuntimeError("The text must stay after a failed send.")
        click(panel, "SendButton")  # the unchanged retry
        yield from expect("sent0")
        if str(text.get_text()):
            raise RuntimeError("A sent report clears the text.")

        text.set_text(u.Text(PICTURED))
        click(panel, "ShotButton")
        yield from expect("shot")
        if not visible(panel, "ShotBox"):
            raise RuntimeError("The chosen screenshot must show.")
        click(panel, "ShotRemove")
        yield from expect("noshot")
        click(panel, "ShotButton")
        yield from expect("shot")
        yield from picture("felanmalan-skarmbild.png")
        click(panel, "SendButton")
        yield from expect("sent1", 40)
        yield from picture("felanmalan-kvitto.png")

        click(panel, "LogoutButton")
        yield from expect("out")
        click(panel, "LoginClose")
        yield from wait_for(lambda: not find(), 5, "the closed dialog")
        if not menu.get_editor_property("IsOpen"):
            raise RuntimeError("× must return the player to the pause menu.")
        try:  # (Logga ut answers at once; the launcher takes the request within its 150 ms poll)
            yield from wait_for(lambda: not list((harness / "bridge").glob("report-*")), 5, "the bridge to take every request")
        except RuntimeError as err:
            leftovers = sorted(p.name for p in (harness / "bridge").glob("report-*"))
            raise RuntimeError("The bridge kept request files: " + ", ".join(leftovers)) from err
        (output / "felanmalan-pie.json").write_text(json.dumps({"steps": steps, "pausedThroughout": True},
                                                               ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (harness / "expected.json").write_text(json.dumps([PLAIN, PICTURED], ensure_ascii=False), encoding="utf-8")
        u.log("LUNDEN_REPORT_PIE_OK " + " ".join(steps))
    finally:
        (harness / "done").write_text("done")
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
