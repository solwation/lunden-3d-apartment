# #2329: the lifts in Unreal

Play In Editor on `L_Lunden`, Unreal Editor 5.8.4 on Windows (OLW-B-W11), export of the source commit, full
`sync-import.ps1` (`LUNDEN_SYNC_IMPORT_OK`). `test_lifts` rides the lifts of Hus L, A, B and C with the player's capsule
and injected W and E: shut landing doors hold the player 26 cm outside, E on the call button brings the car, the doors
wait for a visitor in the doorway, E on a car button rides between the top stop and våning 1, the player steps out with
feet 2–3 cm over the stop (the capsule's normal float), a second press keeps the button lit, it clears on arrival, and a power cut lowers
the car to the stop below with open doors. Feet drift against the car while riding: 0.0 cm (`lifts-result.json`).
`test_interaction` (49 buttons, 588 change events) and `test_exterior_route` (22 checkpoints) pass on the same import.

Pictures: `unreal-*` are the player's view through a scene capture (no Lumen, so wall shading is not compared) and `web-*` the web lift posed at
the same stop and eye. The web's field of view is narrower. Not run: a packaged build (the next release carries it).
Remaining: lit rings, indicators and dark lamp (#2597), sounds (#2598), saved position (#2599). The thin light line along
the floor's sides in Hus C's car is drawn by the web too (#2600).
