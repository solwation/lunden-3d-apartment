# #2892 Dishwasher in Unreal

PIE `test_dishwasher` (`run-tests.ps1 -WithRhi`, off screen) on `C:\LundenBuilds\opus55-2885` after `sync-import.ps1
-ExportFrom` (incremental; every builder OK up to its expected `compose_world.py --check` stop on the new level), then
`compose_world.py`, `build_hand.py`, `build_dishwasher.py --check` (`LUNDEN_DISHWASHER_CHECK_OK`) and `build_hand.py --check`
(exit 0): `LUNDEN_DISHWASHER_PIE_OK`, Result={Success}, 2026-12-16. `check-export.mjs --dir` on the export: current.

- `dishwasher-rack-out.png`: the door folded down and the lower rack rolled out with the two dirty plates (darker tint) in it.
- `dishwasher-running.png`: the shut machine running: the red spot on the floor in front of it.
- `dishwasher-clean.png`: after the programme, the rack out again with the washed plate (untinted).
- `result.json`: every checked step with real E presses: the plates taken from the cabinet and put into the rack (riding
  with it), the door staying down over a rack that is out, the start refused with the door down and in a power cut, the
  start with both plates, the countdown, the status text on E, the pause with the door down, a plate taken out and its
  return refused while paused, the clock standing still in a power cut and going on, a PIE restart mid-programme (phase,
  time left, plate in the rack), only the plate inside from the start washed, and the finished state after a restart.
- Web half (`tools/unreal-engine/tests/dishwasher-web.cjs`, headless Chromium): `web-dishwasher-rack.png` (the door down,
  the lower rack out with two dirty plates) and `web-dishwasher-running.png` (running: the spot on the floor),
  `web-summary.json`.

Differences: the web's LED sits 3 mm in front of the cabinet plane, inside the door's front panel, so the web shows none;
Unreal puts it on the door's face (very small at these distances). The web's spot is additive (it reads pale on the
software renderer), Unreal's is an unlit red disc. The test shortens the last of the 60 s (`Left` = 1) after the countdown
has been checked. No sounds (see the deviations in docs/development/unreal.md).
