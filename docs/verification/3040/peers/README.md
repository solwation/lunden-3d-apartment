# #3040: other players see the screwdriver and a scooter rider's hands

Unreal PIE (`L_Lunden`, `-WithRhi -FixedFps 20`, June 15 14:00) through the production receiver
(`BPC_LundenNetworkPeers.ApplyPeers`, the launcher's rows as `unreal/Launcher/PlayerRoom.cs` writes them).

| Picture | What it shows |
|---|---|
| [unreal-sees-screwdriver.jpg](unreal-sees-screwdriver.jpg) | another player holding the screwdriver: the `i` row `tool` (src/heldcategory.js `Screwdriver: 'tool'`, `held_kinds.py` `furn_screwdriver_`) shows the web's tool proxy in the right hand |
| [unreal-sees-web-scooter.jpg](unreal-sees-web-scooter.jpg) | another player standing on an e-scooter (`v` row kind 2): the hands reach for the grips (ghosts.js `poseScooter`, `scooter-contract.json` `peerHands`) |

Checks:

- `test_peer_rides` (PIE, [result.json](result.json)): 15 of 15 checks, LUNDEN_PEER_RIDES_OK. New: `screwdriver_in_hand`
  (`SM_LundenHeld_tool` shown, no grip pose), `scooter_hands_toward_grips` (look GymAlpha 1, the hands 5.6 / 10.6 cm
  beside the grips seen from above and 22 / 24 cm over them), the cyclist and the dismounted figure without grip hands.
  The test's scooter choice now ignores the scooters' E pick boxes (they block the visibility trace) and accepts the
  game's longer presence frame (16 rows).
- `test_own_held` (PIE): LUNDEN_OWN_HELD_OK, every one of 168 carry ids sends `held_kinds.py`'s category, the
  screwdriver `tool`.
- `node tools/unreal-engine/scooter-contract.mjs --check`, `hand-contract.mjs --check`, `node --test
  tools/unreal-engine/tests/graph-literals.test.mjs` (2 of 2).

Deviation, left for #3045: the web's scooter rider also lowers the hips to 0.86 m, leans 0.1 rad forward and plants
the feet one behind the other (`SCOOTER_GHOST`); Unreal's upright figure cannot reach the grips, so its arms stop
about 20 cm over them.
