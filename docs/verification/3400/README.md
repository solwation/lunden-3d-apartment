# Removing the mini-map (#3400)

## Browser

Run a local server from the repository root. Run each of `tools/statspaneltest.cjs`,
`tools/hudlayouttest.cjs` and `tools/diveairtest.cjs` with
`tools/browsertest.sh node <script> http://127.0.0.1:8340 <output-directory>`.
The statistics fixture uses the real page, input handlers and pointer lock.
It skips the apartment renderer. The HUD fixture covers 15 combinations of viewport
and safe area. The dive test also passed with touch input. The image sizes are
1280 × 720 (desktop-tab), 852 × 393 (mobile) and 568 × 280 (low). Chromium ran
on Linux with Segoe UI Emoji and Symbol available to the screenshot process.
No physical phone was used.

## Windows editor

UE 5.8.4. The full browser export ran with `BROWSERTEST_MEM=8G`. The export
check passed for 104 files and 13,995 nodes. The plan has no mini-map field.
The local exporter warned about missing Korean glyphs on posters. No exported
posters are part of this change.

The two build_ui.py passes used the preceding export while the new export ran.
All inputs read by export_values matched the new measurements exactly (north,
mouse sensitivity and each rest prompt). The builder's --check passed. Recompiling
the five dependent Blueprints in a fresh process passed after regenerating the
outdated fruit level in the test copy. The three unused assets were then removed.

The ordinary test_ui run and an extra compatibility run both passed without warnings.
To repeat the latter, use a temporary copy of test_ui.py with its usual isolated
save slot. Immediately before stopping the first session, write the old value with
`save_lib.call_method("SetSetting", ("hud.map", "true", state["game"]))`.
Check that `setting("hud.map") == "true"` both before stopping and after loading
the second session. Keep all existing settings and restart assertions.

The gamepad and help tests used `run-tests.ps1 -WithRhi` on L_Lunden. The initial
runs completed their assertions but failed automation on outdated generated
kitchen levels. After regenerating the sandwich, frozen meals and oven levels,
both tests passed with editor warnings (including drink and frozen meal lookups).
The latest gamepad screenshots show the two RT points 132.1 cm apart and the
mouse slider after a D-pad step. The gold focus outline over the heading in the
scrolled panel is a separate visual issue. These were synthetic inputs through
Unreal and Slate on Windows, not a physical controller or a packaged Linux run.
