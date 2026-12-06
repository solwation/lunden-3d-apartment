# #2599 Saved lifts in Unreal: verification

Web reference: `src/core.js` Lift `saveState`/`loadState` (stop, height, goal, open doors), stored by `src/keep.js`
part `lift` in the player's `lunden.playerWorld`. The web shares no lift state between clients (no lift wire in
`cloud.js`/`*sync.js`; each client runs its own lifts), and `lunden.playerWorld` is not in `RESET_KEEP`, so a reset
starts every lift again. Unreal follows both rules (docs/development/unreal.md, "Saved lifts").

Run (Windows, UE 5.8.4, OLW-B-W11, hidden `-RenderOffScreen`, muted live mixer), after `build_interaction.py`:
`Automation RunTests Editor.Python.Lunden.test_lift_save+Editor.Python.Lunden.test_lifts` — both `Result={Success}`,
0 Blueprint runtime errors.

`test_lift_save` ([unreal-result.json](unreal-result.json)), three PIE sessions on `L_Lunden` from an empty save:

| Step | Measured |
|---|---|
| Session 1: Hus A called to its top stop (4) | arrived, 900.0 cm; saved `at 4, height 900, target -1` |
| Session 1: Hus B called to stop 3, game stopped on the way | left at 393.5 cm; saved `at -1, height 386.1, target 3` (≤ 0.5 s checkpoint) |
| Session 2 (restart): Hus A | first frame at stop 4, height and car 900.0 cm; a call there opens the doors with no ride |
| Session 2: Hus B | first frame 387.9 cm, still bound for 3; arrived at 600.0 cm with open doors 6.8 s into the session |
| Session 2: Hus L and C | at their start stop (1), 0.0 cm |
| `ResetHome`, session 3 | no `lift.*` keys left on disk; all four lifts at stop 1, 0.0 cm |

Regression: `test_lifts` rides all four lifts with the player's keys after the change
([test-lifts-regression.txt](test-lifts-regression.txt)): all `ok`, feet drift while riding 0.0 cm in every car
(so #2789's fall out of the Hus L car did not show in this scripted ride).

Pictures (session 2, from the top landing after the restart):
- `hus-a-top-after-restart.png`: Hus A's car still at the top stop; a call opens its doors at once.
- `hus-b-top-after-restart.png`: Hus B's car after continuing its saved ride to stop 3.

Export: no export source changed (`lift_control.py` and the test are not in `tools/unreal-engine/sources.mjs`), so
`check-export.mjs` does not apply. No web change, no changelog entry.
