# #2713: the flashlight's click and other players' lamps (Unreal)

Source: branch `issue-2713` on `5a57fea40` (see the commits that add this file); built in the Windows clone `L2671-1209`
with UE 5.8.4 (`flashlight-shared-result.json` `engine`), the ordinary `L_Lunden` map in PIE with `-WithRhi -WithSound`.
Launcher tests on .NET 10 (WSL) against a local `cloudflare/dev.mjs`, never the production Worker.

## What travels

The web shares only what is held: `hi: 'flashlight'` while the lamp is in the hand, nothing when it is pocketed, put back
or while riding (`main.js` state, `src/heldcategory.js`). There is no on/off state on the wire, so every client draws a
holder's lamp with its lit lens (`src/ghostprops.js`). The Unreal port does the same: the game sends a fifteenth frame
row (`flashlight` or empty, after #2698's fishing row), the launcher sends `hi`, and the game gets one `i` row per figure.

## Pictures (23:00, 15 June, the L1007 hall; the same player and place in both versions)

| Unreal sees the other player | The web sees the Unreal player |
|---|---|
| ![](unreal-sees-web-lamp.png) | ![](web-sees-unreal-lamp.png) |
| ![](unreal-sees-web-pocket.png) | ![](web-sees-unreal-pocket.png) |

- `unreal-sees-web-lamp.png`: the other player (`i` row `flashlight`, looking 15 degrees down) holds the web ghost's lamp
  (dark body, grey head, the lit pale lens) in the right hand, and its real spot light lights the door in front of them.
- `unreal-sees-web-pocket.png`: the same player with the lamp pocketed (`i` row empty): no lamp, no light.
- `web-sees-unreal-lamp.png` / `web-sees-unreal-pocket.png`: the real game page with the same rows fed into
  `Ghosts.message` (`tests/flashlight-web.cjs`): the web ghost reaches its arm forward with the small lamp
  (`web-flashlight.json`: `hi` `flashlight`, prop shown), and without it once pocketed.

## Checks

- PIE `tests/test_flashlight_shared.py` (`-WithRhi -WithSound`): 13/13 checks passed (`flashlight-shared-result.json`):
  - our own lamp through the real hand and mouse: the empty-hand frame has 15 rows; E takes the lamp and switches it on
    with one click (Clicks 1, row `flashlight`); two left clicks give two clicks (Clicks 3) and two click onsets in the
    main-submix recording (peak 0.18; the recording's first 75 ms hold its start, not counted), and the row stays
    `flashlight` (no switch state on the wire);
  - the menu's real Ljudeffekter slider at 0: two more presses toggle and count (Clicks 5) and the recording is silent
    (peak 0.0); the slider back at 1;
  - pocketing with the second inventory key: no click, the row empty, the beam off; out again: no click, the switch kept;
  - the other player through the real receiver: an older launcher without `i` rows shows no lamp; `flashlight` shows
    body, head, lens and beam in the hand, at the look pitch (-15 degrees) and the body's yaw, the beam with the local
    lamp's 9 cd, 14 m and cone, casting shadows; an empty row (pocketed) and another category (`cup`) hide it; a look up
    (+10 degrees) turns the beam; a disconnect drops the figure and the reconnect shows the lamp at once.
- Launcher `FlashlightPresenceTests.cs`: the rows both ways (`hi` only for the web's categories, an empty hand when a state
  has none) and the live test against `cloudflare/dev.mjs` with `tests/flashlight-web-client.mjs`, which runs the web's
  own `heldCategory` / `cleanHeldCategory` (`launcher-live.log`): the web player's lamp in hand, pocketed, in hand, put
  back as the game reads it; the game's lamp, pocket and lamp as the web reads it; a reconnect while holding the lamp; the
  web player leaving. The full launcher suite: 175 passed, 7 skipped.
- Builds: `build_network.py`, `build_network_peers.py`, `build_flashlight.py`, then `--check` of all three in fresh
  editors.
- The existing PIE tests whose frame row counts changed, with their counts updated to 15 rows: `test_network`
  (`LUNDEN_NETWORK_TEST_OK`; its `FormatFrame` call also gained #2698's Fishing argument and its number check now reads
  only the eight number rows), `test_peer_fishing` (`LUNDEN_PEER_FISHING_OK`, after rebuilding the generated river
  station from #2698's `build_river_fishing.py`), `test_peer_rides` (`LUNDEN_PEER_RIDES_OK`), `test_cat_carry`
  (`LUNDEN_CAT_CARRY_PIE_OK`) and `test_network_shared`.

## Visible differences

- The web ghost lifts its forearm forward to hold the lamp (`carryPose`); the Unreal figure's arm hangs and the lamp sits
  ahead of the hand (the remote fishing rod's same hand point). Not ported here.
- The web draws no light from another player's lamp; Unreal lights the scene with the cone its lit lens implies
  (intended: Unreal may be better, #2952), with shadows so it does not shine through walls.
- Neither version shows whether another player's lamp is switched on or off: the web shares no such state.
- Name tags differ only because the web page here gets no join row (it shows "Anonym 0 p").
