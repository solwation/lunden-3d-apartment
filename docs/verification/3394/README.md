# Map beside statistics ([#3394](https://github.com/solwation/lunden-3d-apartment/issues/3394))

The [published web check](https://github.com/solwation/lunden-3d-apartment/issues/3393) for
[#2327](https://github.com/solwation/lunden-3d-apartment/issues/2327) found a painted
canvas behind the full-screen statistics backdrop in Chromium at 852 × 393.
See [the reproduction](https://github.com/solwation/lunden-3d-apartment/issues/3394)
and the mobile screenshot and measurements in #3393.

Run locally in two shells with Playwright available.

```sh
python3 -m http.server 8394 --bind 127.0.0.1
tools/browsertest.sh node tools/statspaneltest.cjs http://127.0.0.1:8394 /tmp/map-stats
```

This isolated Chromium test loads the game HTML, CSS, statistics, input handlers
and 2D minimap. It uses a fresh profile with long test statistics, a fixed player
marker and simplified ground-floor barriers from the plan. The flat backdrop
stands in for WebGL. Touch events use Chromium emulation. The images document
the panel layout and input behaviour only.

For a published retest in #3393, use its empty-profile route. Open 📊 at 852 × 393,
scroll to Steg and close. On desktop repeat with held Tab and toggled T, first with
K off and then with K on. The map should stay in view while scrolling and return
to its original HUD position only when pinned. At the centre of the painted map
`document.elementFromPoint` should return the canvas itself. The canvas is now a
child of the statistics panel, so checking `stats.contains(top)` alone is ambiguous.

## Other versions

The [Unreal help contract](../../../tools/unreal-engine/help-contract.json)
explicitly splits the web's Tab action (entry 13) into **Statistik** in the menu
and **K** during play. In `tools/unreal-engine/python/`, `build_menu_views.py`
opens `WBP_LundenStats` from the menu. In `build_stats.py` this window displays
rows and medals. In `build_ui.py`, K controls the HUD map and is disabled during
pause. No map is requested by that window, so the web stacking bug does not
apply to the Windows controls. This is a source review only. The changed web
files are outside the scene export inputs in `sources.mjs`.
The public walk has no gameplay statistics.
