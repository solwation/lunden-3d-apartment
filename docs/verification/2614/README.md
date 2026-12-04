# Unreal inventory with five places (#2614)

The production Windows level L_Lunden ran in Unreal Engine 5.8.4 with rendering. The test used the real local character and its E input binding, with a synthetic profile saved by the published version 2 Blueprints.

- [Unreal with F6 selected](five-places-f6.png) shows the basketball and four pieces of fruit. The blue outline marks the pear in the fifth place.
- [The same five places on the web](web-hud.png) uses the desktop `InventoryHUD`, the project's CSS and the same item types and selection as the Unreal run. The web uses the platform's emoji font. Unreal uses the equivalent Twemoji graphics as packaged UI textures.
- [Unreal after restarting PIE](five-places-restart.png) shows the saved slot order and the banana selected in the second place.
- [Runtime results](result.json) record 19 checks. They cover the full-row limit, key and wheel selection, placing and re-taking a visible item, hiding all mesh parts when stowed, and restoring an authentic version 2 profile.

The exact browser export added separately addressable nodes for all nine already-authored fruits. Only L1007's GLB changed and its triangle count stayed at 893,450. The ball and remote retained their original IDs and their placement and carry geometry. The importer, component builder and read-only package check passed against that export.

The development play viewport uses the same inventory keys without invoking Unreal’s F1–F4 debug view modes. Both native images are original lit viewport captures.

To repeat the native test from a hydrated Windows checkout, copy the exact test into Unreal’s discovery directory and run the local automation filter. Use an isolated project with synthetic saves.

```powershell
Copy-Item tools/unreal-engine/tests/test_inventory.py unreal/Lunden/Content/Python/
tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_inventory -WithRhi
```
