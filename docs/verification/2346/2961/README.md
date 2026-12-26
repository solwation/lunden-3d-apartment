# #2961: a pony stands at an empty hay box (Unreal)

Part of #2346. UE 5.8.4, `build_site.py` rebuilt from `unreal/Lunden/Import` (export of 2026-12-26 00:14), then
`run-tests.ps1 -WithRhi -FixedFps 20` on `L_Lunden` (PIE, 15 June 13:00, `ClockDriven` off as in #2659's test).

- Before the fix (offline bake of the same export): Zoey grazed at an empty box in 71 of 236 feeding samples, Princess in 75 of 240
  (the retraced way back and the shared clock's second lap replay the web's feeding stretch).
- After: 0 for both (`no-eating-from-empty-box`); 165 feeding samples each remain; 249 / 307 samples stand idle at the
  empty box until the refill. `stands-at-empty-box`: Zoey at sample 78, gait idle, hay 0, 117 cm from the box.
- `test_paddock_petting` 13/13 (two new checks), `test_paddock_ponies`, `test_paddock_weather` 7/7, `test_pony_share` green.

| Image | Shows |
| --- | --- |
| `feeding.png` | Zoey at her box, head down, eating (hay 0.685, graze clip). |
| `empty-box-stands.png` | The same box empty (hay flattened to the floor): Zoey stands with her head up (idle clip) instead of grazing. |

`petting-result.json` is the test's full result.
