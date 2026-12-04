# Standing up from the L1007 sofa and bed

A hidden Windows D3D12 Play in Editor run on the standard `L_Lunden` map used ordinary E input and an isolated save profile. The run pressed E to reach each real rest spot and pressed E again to stand. An independent native capsule sweep checked walkable contact after each exit. For the blocked case, the fixture placed a `BlockAll` cube at the previously used entry and confirmed that the normal pawn capsule hit it before pressing E.

| E exit | Distance from original entry | Result |
| --- | ---: | --- |
| Sofa, looking toward a clear side | 200.50 cm | Used an exported position toward the current view |
| Bed, clear entry | 0 cm | Returned to the exact original entry |
| Bed, occupied entry | 90.82 cm | Used a clear position on the same upper floor |
| Courtyard bench | 0 cm | Returned to the exact original entry |

Every resulting pawn matched the selected coordinates, reported `MOVE_WALKING` and had 2.15 cm capsule clearance above a walkable surface. The measured values are in [result.json](result.json). The sofa screenshots show the view before and after the move. The bed pair shows pitch returning from the normal lying pose to level. The cube is outside the lying camera view, so the two capsule sweeps establish the blocker and replacement floor contact.

![Looking to the side from the seated sofa](sofa-seated.png)

![Standing on the clear side of the sofa](sofa-standing.png)

![Lying upstairs with the former entry occupied](bed-occupied-entry.png)

![Standing on the alternate upstairs position](blocked-bed-standing.png)

All screenshots are unmodified 1280 × 720 viewport captures. Their SHA-256 values are in [images.json](images.json).

## Exact build and checks

- Official authored and generated input base `8f711e65a2451e13217dbbf706b255661ef3d318`. All 295 authored LFS package hashes were checked against this base. The frozen donor contains the generated freezer note from #2361. Main `8bb3bf8f240450a0b10aa74cce1bb5a47239e0a5` keeps every authored package at the same bytes.
- Production source `417da13cbdcf4b4ee60f84e16b78156aa5a27c08`, exact L1007 export source SHA-256 `d57d26651e41f7da275a51213ae9be442ee5429f72424f5141bdad017718e047` and a passing export check covering 7 files and 2,772 unique nodes. All six scoped GLBs matched the preceding same-host, same-scope run byte for byte. The full official base contains 23 GLBs.
- The private native fixture added only `spawn.restExit` to the official full measurements, matched the eight affected spot rows exactly and retained all 159 stock rest spots. The four sofa places had 7, 8, 16 and 9 candidates. The bed places had 31, 22, 34 and 26. The private overlay SHA-256 is `a27785914d58963ca8f78e78bdf95a107538f300a214279feea2965d6ff55ca2`.
- Stock `build_rest_exit.py` built and independently reopened 8 supported spots and 153 candidates in UE 5.8.4. `compose_world.py --check` opened the standard map with no saved map changes. The single written authored package, `BPC_LundenRest.uasset`, has SHA-256 `94f4745e9f74d33aa095237d200528772bd68a71ebb60716dcec8d8123b3c3ee`. The remaining 294 matched the published bytes after testing.
- `Editor.Python.Lunden.test_rest_exit` source `62688a6d9d55e6450e0ec5c3084233f253e2fa6a` passed 1/1 with process exit 0. Automation recorded two HTTP connectivity-probe timeouts and zero errors. The test covered one sofa E exit and one bed spot in two collision states. The other six supported positions are covered by the measured export and the reopened graph defaults.

Landing response and the other move, pose and rest variants remain follow-up work under #2363.
