# Unreal profile home and hand persistence (#2626)

Unreal 5.8.4 with rendering enabled, 2026-12-04. The [Play In Editor results](home-result.json) record 22 passing checks during four separate starts of `L_Lunden`. The test uses synthetic save files and sends the normal E input.

- The first profile placed the remote at (370, 1060, 48.5) cm and took the basketball. After restart the remote matched its saved position and rotation within 0.3 cm and 0.3°, and the ball was attached to the new camera.
- The second profile started with the authored placements and an empty hand. It put its remote at (460, 930, 0.1) cm. The first profile's file stayed byte-identical while the second profile played. Switching back restored the first profile's layout and hand.
- Both objects could return to their authored anchor. Returning the remote cleared its saved pose, and returning the ball cleared the held-item record.

The frozen [version 1 fixture](../../../tools/unreal-engine/tests/save-v1.sav) was created with the published Unreal packages at `5874b045`. Its identifier, name and look code survived migration to version 2. It had an empty hand and no changed placements after migration. The tests cover the save format and editor restarts. A signed launcher update was outside this run.

The [view after restart](remote-after-restart.png) shows the remote still beside the blue book and the restored basketball in the foreground. The [matching view before restart](remote-before-restart.png) was captured just after placing the remote and before taking the basketball.

```powershell
Copy-Item tools/unreal-engine/tests/test_home_save.py unreal/Lunden/Content/Python/
tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_home_save -WithRhi
```
