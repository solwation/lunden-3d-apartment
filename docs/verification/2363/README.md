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

## Armchair and daybed against the web, with landing feedback (2026-12-06)

A second check covered two more pieces, one to sit on and one to lie on, after the landing feedback from #2719 was
merged. On the web, `tools/restpieces2363browser.cjs` found a free entry that focuses each piece. It then pressed real
E keys to sit or lie down and to get up again. The hidden Windows run `tools/unreal-engine/tests/test_rest_pieces.py`
started at the same entries in centimetres, picked the same `spawn.rest` spots (4 and 27) and pressed E in the same
order.

| Piece | Web | Unreal |
| --- | --- | --- |
| L1007 armchair, sitting (spot 4) | Seated eye (0.723, 1.16, 8.323) m, pitch 0. E gets up at the entry, 0 m away | Seated eye (72.34, 832.34, 116.0) cm, pitch 0. E gets up at the entry, 0 cm away, `MOVE_WALKING`, 2.15 cm clearance |
| Upstairs daybed, lying (spot 27) | Lying eye (0.66, 4.03, 11.764) m, pitch 1.45 rad. E gets up at the entry on the upper floor | Lying eye (66.0, 1176.37, 403.0) cm, pitch 83.08°. E gets up at the entry, 0 cm away, upper floor, `MOVE_WALKING`, 2.15 cm clearance |
| Landing reaction while resting and getting up | None: `player.onLand` returned no reaction, `fall.t` −1, eye 1.62 m | None: `BPC_LundenLanding` heard 0 sounds, `LastKind` 0, no hurt, lives 10 → 10, `BaseEyeHeight` unchanged |

Neither seat has a `spawn.restExit` row. The web's `standSpot` keeps a free bed entry and a free entry in front of a
seat, so both engines return to the entry. The sofa and the bed with a `restExit` row are covered above.

![Armchair: before E, seated and standing, web left and Unreal right](armchair-web-vs-unreal.jpg)

![Daybed: before E, lying and standing, web left and Unreal right](daybed-web-vs-unreal.jpg)

Measured values: [rest-pieces-web.json](rest-pieces-web.json) and [rest-pieces-unreal.json](rest-pieces-unreal.json).
The composites use unmodified 1280 × 800 web and 1280 × 720 Unreal viewport captures, scaled to 640 px wide. Unreal's
captures leave out the HUD.

SHA-256 of the source captures:

```text
e496027618f2f8c0cf18610bbdd1d46e719c8da2731f1ebdc3f4c120021eaa7c  unreal-armchair-before.png
d25cc0033dbb8cb63a28ed70e67f910b3937472db4e26c279727146d583ef417  unreal-armchair-seated.png
36bd55aeefc08fb8165f21f4c3bc5b337e889699763cba351a0a574f91e02837  unreal-armchair-standing.png
499b4dcc189393738ab13800d2d04552b9f6cdb82dbbd6427037775b6b625316  unreal-daybed-before.png
ea96f142eefdb13c910d862cb9bd64ea4eeba2496b6c15fae3992c391f4229bc  unreal-daybed-lying.png
0d07f7060be3985b69509d4c827375953c7b4c17d87df2dbef855096695a3599  unreal-daybed-standing.png
d410a8deea2d822d45d5dabd990ff0c1f873c8cbd87bf31a719de0ef57026285  web-armchair-before.png
bd5a9df81ad06faaef5cc0e1559a553e8a9e5eae48a0f52d7251fde9ea9cbad0  web-armchair-seated.png
4d15508152432a45d6aac4183d6a3ec192598e4bb0942e97ddbb334eaf17e582  web-armchair-standing.png
d1d5e42f696485fe7401344a6dad4152a6f56baeada84bbcea925a521127cdcd  web-daybed-before.png
8c73238500b65534bd77fe1cbd7704de1c826ecd398c0600d9d0d955b8713cd3  web-daybed-lying.png
e4d8ea3f62f05f6e39b4d7aad81629b1e89e798720562423688b6605f6b30a63  web-daybed-standing.png
```

### Build

- Source and Windows checkout `74964557` (a worktree of the Windows clone, `C:\LundenBuilds\opus-20261206-2720`, clean).
  It holds all authored packages, including `BPC_LundenRest` from `5dba035a` and `BPC_LundenLanding` from `1e881068`.
  The imported export came from `50f6168f`. Between that export and `74964557`, the web sources differ only in the
  changelog, the startup check, the `PLAYER.fov` constant, the lift panel, stair daylight and visitor lights. `src/rest.js`, `src/fall.js`, `src/falldamage.js` and `src/player.js`
  are unchanged since the first check's base `8f711e65`.
- UE `5.8.4-58902052+++UE5+Release-5.8`, hidden D3D12 PIE on `L_Lunden` (`-RenderOffscreen -NoSound`), 1/1 passed,
  `LUNDEN_REST_PIECES_OK`, editor exit 0. The only automation warnings came from the HTTP connectivity probe.
- The web ran in headless Chromium on a local server of the same revision, with June, 14:00 and clear weather. All 9
  checks passed and the page logged no errors.

### Visible differences and where they are followed up

- No rest prompt ("Klicka för att lägga dig i dagbädden", "Tryck E för att resa dig"). The Unreal HUD prompts only
  for swing doors: #2829.
- No rustle on sitting, lying or getting up (`sfx.rustle`): #2830.
- Living room brighter and yellower in Unreal: #2621 and #2807.
- Daybed room walls and ceiling cream, curtain pattern almost black, gable flat: #2831.
- The grey cat on the lawn appears only on the web. Outdoor cats are not ported: #2344.
- Points for sitting down (`bump('sat')`, the web's score rises in the HUD) belong to the score in G13, which is Later.
  Unreal's captures do not show the HUD.
