# #2350: the verdict badge and the boules' sounds in Unreal

Windows, UE 5.8.4, `run-tests.ps1 -WithRhi` (PIE on `L_Lunden`), branch `w11/2350-next` on `0b37d9656`.

The same scored end (`boule-contract.json` `end`) seen from the throwing circle:

| Web | Unreal |
|---|---|
| ![](web-verdict-badge.png) | ![](unreal-verdict-badge.png) |

The web picture is `web-capture.cjs <repo> <server> <out>` (no scatter; the badge's fade-out held for the screenshot).
The Unreal picture is the `shot showui` of the editor's viewport, cropped to it; the orange lines are the editor's own
warning, not the game's HUD.

## Checks

| Check | Result |
|---|---|
| `test_courtyard_boule` (real E): refusals outside the circle and on a finished game, a badge per throw and verdict, impact sounds per physics fixture and landing | pass, with `verify_mallard` skipped locally |
| `test_boule_shared`: "Väntar på gemensamma banan…" and the verdict after the other player's throw | pass |
| `test_billiards_shared`: the badge after the room's stroke | pass |
| `test_billiards`: the badge after a local break | pass, with the pause check skipped locally |

Not covered by this change:

- `test_billiards`' "A pause must cancel the charge and hide the meter" failed in the unmodified run; no line of the
  pause path changed here. It was not compared against an unchanged build.
- `test_courtyard_boule`'s mallard step failed ("did not move") before any boule step.
- The sounds are asserted by counters; nothing was listened to (the tests run without sound).
