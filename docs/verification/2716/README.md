# #2716: welcome and help in the Windows game

Web revision: `8ffc3001` (branch `issue-2716` from it). Unreal: UE 5.8, Windows editor PIE with `-WithRhi` on
`L_Lunden` (OLW-B-W11), `WBP_LundenMenu` / `BPC_LundenUI` rebuilt by `build_ui.py` from `tools/unreal-engine/help-contract.json`.

| Picture | What it shows |
| --- | --- |
| `web-intro-start.png` | The web's start screen at a first visit (`#overlay`): kicker, title, description, highlights |
| `web-help-instructions.png` | The web's keyboard help (`Inställningar & kontroller` → `Visa instruktioner`), the whole list |
| `unreal-help-new-profile.png` | A new profile: the start menu opens with the Kontroller page on top (keyboard and mouse) |
| `unreal-help-new-profile-scrolled.png` | The same page scrolled (Page Down) towards Handkontroll |
| `unreal-intro-start.png` | Tillbaka: the start menu with the web's introduction texts and highlights |
| `unreal-pause-menu.png` | Esc while playing: the pause menu with the web's pause texts ("Pausmeny") |
| `unreal-help-from-pause.png` | Kontroller reached again from the pause menu |

`web-summary.json` holds the texts and rows the web shows; `result.json` the Unreal checks.

Checks:

- `node tools/unreal-engine/help-contract.mjs --check`: the web's start/pause texts, highlights and 17 keyboard rows
  (10 adapted, 7 listed as not in the Windows game with the reason), 23 Windows rows each tied to the build lines
  that bind its keys.
- `tests/test_help.py` (PIE, `-WithRhi`): new profile → Kontroller first, rows = contract, scroll, intro texts;
  Spela gives back the game (unpaused, no cursor, W walks); the same profile → intro, Kontroller one press away and
  Esc back; Esc → pause texts, Kontroller, Fortsätt gives control back; W A S D, look, Shift, Ctrl, Space, E and
  left click (one use each), Q, K and Enter (chat in the shared room) played in the game.
  Passed (`LUNDEN_HELP_OK`, 28 checks).
- Hand and pad rows are played by the existing tests, run after the rebuild: `test_ui` passed (new pause title, the
  contract's rows on Kontroller), `test_place` passed, `test_inventory` passed (a first run alongside another editor
  failed once at the put-down step and passed on the rerun). `test_gamepad_play` passed its menu, focus, rest and
  pad-use steps and failed twice only at the power cabinet's hold length (progress 3.77 s against 1.8–2.2 s: the test
  counts eight traced frames outside its 2 s hold, about 0.2 s each in an editor loaded by other PIE sessions); the
  cabinet and its input are not touched by this change.

Differences web ↔ Unreal (intended): the Windows card is the existing compact menu, not the web's two-column start
screen; the help is a menu page rather than a settings toggle; the Windows rows name the Windows keys (Ctrl crouches,
Space jumps, Enter opens the chat) and add the pad; jetpack, spider suit, arrow-key turning, weapons/throwing, M, F
and Tab are not in the Windows game (listed in the contract).
