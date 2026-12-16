# #3136 Skärm: Helskärm or Fönster in the Unreal graphics settings

- `unreal-settings-skarm.png`: the settings page in PIE (`capture_ui.py`, `-RenderOffScreen`) with the new Skärm row
  under Grafik/Bildmål; Fönster is marked (the editor's PIE runs in a window). Retaken by the conductor in the imported checkout
  `C:\LundenBuilds\opus55-2860` (main 3247084f0 + this change), off screen; the two capture checks of #3140 were logged
  instead of stopping the run (a local copy, not committed).
- `build_ui.py` (two runs) and `build_ui.py --check`: `LUNDEN_UI_OK`, spec `98145d988bb59b4e`.
- `test_ui` (PIE, `-nullrhi`): `LUNDEN_UI_TEST_OK`. Skärm Fönster → Helskärm → Fönster through the buttons (2133x1333
  window, 2560x1440 borderless, 2133x1333 window; `graphics.window` and `graphics.resolution` saved, the right button
  marked), `ResolutionAfter` from the full-screen modes in Helskärm and the window sizes in Fönster, Upplösning in Fönster
  stepping to 1280x720 in a window, a window changed outside the menu (as F11) saved by `SyncWindowChoice` and shown, and
  Fönster restored at the restart after the editor was set to borderless.
- Not tested here: a packaged Windows build, real F11/Alt+Enter (the editor handles F11 only in a running game).
- Conductor rerun in the imported checkout (2026-12-16 07:57Z): `build_ui.py --check` `LUNDEN_UI_OK`; `test_ui` Result={Success}
  (`LUNDEN_UI_TEST_OK`, editor exit 0); `test_ui_capture` Success with the #3140 checks logged.
