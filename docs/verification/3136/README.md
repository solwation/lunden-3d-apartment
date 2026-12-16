# #3136 Skärm: Helskärm or Fönster in the Unreal graphics settings

- `unreal-settings-skarm.png`: the settings page in PIE (`capture_ui.py`, `-RenderOffScreen`) with the new Skärm row
  under Grafik/Bildmål; Fönster is marked (the editor's PIE runs in a window) and holds the keys' focus ring, so the row
  is in the menu's focus list for keys and the pad. The red "BLUEPRINT COMPILE ERROR" comes from `BPC_LundenHand`
  in the fresh test checkout without the generated `BP_LundenRiverFishing`, not from the UI.
- `build_ui.py` (two runs) and `build_ui.py --check`: `LUNDEN_UI_OK`, spec `98145d988bb59b4e`.
- `test_ui` (PIE, `-nullrhi`): `LUNDEN_UI_TEST_OK`. Skärm Fönster → Helskärm → Fönster through the buttons (2133x1333
  window, 2560x1440 borderless, 2133x1333 window; `graphics.window` and `graphics.resolution` saved, the right button
  marked), `ResolutionAfter` from the full-screen modes in Helskärm and the window sizes in Fönster, Upplösning in Fönster
  stepping to 1280x720 in a window, a window changed outside the menu (as F11) saved by `SyncWindowChoice` and shown, and
  Fönster restored at the restart after the editor was set to borderless.
- Not tested here: a packaged Windows build, real F11/Alt+Enter (the editor handles F11 only in a running game).
