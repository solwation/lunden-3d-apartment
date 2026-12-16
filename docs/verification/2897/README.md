# #2897 Letterbox hatch and binoculars in Unreal

PIE `test_mailbox` (`run-tests.ps1 -WithRhi`, off screen) on `C:\LundenBuilds\opus-20261206-2635` at `321917c4` after
`sync-import.ps1 -ExportFrom` (every builder OK; `Level_l1007_interaction` now has 88 storage rows; stopped during the
read-only `--check` tail after `compose_world.py --check` passed) and `build_hand.py` (`LUNDEN_HAND_OK`; `--check` exit 0):
`LUNDEN_MAILBOX_OK`, passed, 2026-12-16. `check-export.mjs --dir` on the export: current. No committed asset other
than the hand changed in the sync (`BP_LundenSwingDoor` and `BP_LundenInteractionListener` stayed as on main, #3143).

- `unreal-hatch-shut.png`, `unreal-hatch-open.png`: the yellow box on the Klockhuset's west flank, shut and with the hatch
  folded down (E), the binoculars lying inside.
- `unreal-binoculars-held.png`: the binoculars taken (E) and held.
- `unreal-binoculars-4x.png`: raised with the right mouse button, looking west over the school at 4× (the binoculars hidden).
- `result.json`: every step with real E, right-mouse and wheel presses: the shut hatch covers the binoculars, E opens it,
  E takes them, right mouse raises them at 4× (vertical FOV 72/4, look speed / 4), wheel up 8×, wheel down twice 2×, right
  mouse lowers them (ordinary FOV and look speed); after a PIE restart the hatch is still open and the binoculars still
  carried; E puts them back exactly at their place, E shuts the hatch, and after a second restart it is still shut.
- Web half (`tools/unreal-engine/tests/mailbox-web.cjs`, headless Chromium): `web-mailbox-open.png` (the same view, hatch
  down) and `web-mailbox-zoom.png` (the same direction at fov 72/4, without the DOM mask), `web-summary.json`.

Differences: the web pictures are at noon on 21 June (`&time=14&month=6`), the Unreal ones at the editor's current
December evening (snow, dark sky), so light and season differ by design of the test, not by a fault. Not ported (see
docs/development/unreal.md): the black double-circle mask, the "4×" read-out, the right-click prompt and the one-time hint.
