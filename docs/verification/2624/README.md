# #2624: several players in Unreal

Unreal Editor 5.8.4, Windows (OLW-B-W11). `test_players` (`players-result.json`): in the editor the list is made from the
frozen version-0 save, a second player gets `LundenSave-<id>`, the same name in other case is the same player, each
player keeps its own name and look code, settings are shared, the active player cannot be removed, and removing the other
one deletes only its slot and its name. In Play In Editor the "Byt spelare" window makes a new player, restarts as it,
lists both with the active one marked, and Pick switches back. `test_save` and `test_ui` pass.

Not checked: a picture of the window (the editor stopped starting after a graphics driver reset, 2026-12-03 08:31Z),
a packaged build and a real restart of the installed game.
