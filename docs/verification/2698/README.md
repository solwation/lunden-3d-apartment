# #2698 / #3038 Unreal: caught fish shared with the web through the drop journal

The Windows game's kept catches now carry the web's drop id and go through the room's drop journal (#1855:
`cloudflare/sharedfish.js`, `src/sharedfishclient.js`), so a web player sees a catch the game laid down and may take it, and
the game shows and takes a web player's.

## Checks

- **Launcher, live** (`unreal/Launcher.Tests/SharedFishTests.cs`, local Worker `cloudflare/dev.mjs`, a web player on the web's
  own `SharedFish` and real `CaughtFish` objects in `tools/unreal-engine/tests/fish-web-client.mjs`): the game's lying catch is
  put (the web sees the row and shows a foreign `CaughtFish` with the same drop id, `d` and `WebPlace` pose); the web player
  takes it (owner switch: the game gets `dfx`); the web lays it down again and the game's take makes it the game's (`dfo …
  held 1`); the game drops out holding it and after the reconnect holds it again (`resume` with the launcher's key); eaten in
  the game it is consumed and gone for the web player. No refusal and no "Vänta ett ögonblick" (one request at a time,
  at least 300 ms apart: within SHARED_FISH.everyMs and the room budget). 10 of 11 runs passed; the one failure ran beside a
  second copy of the test holding the same machine busy, and 6 of 6 passed alone afterwards.
- **Launcher, unit** (`CatchesAreTheDropJournalsOwn`): nothing before the welcome's journal; bad reports refused (not 32 hex,
  unknown species, length out of the species' range, short rows); the put's JSON (`d`, `p` = `WebPlace`, r 0, a 32-hex key); one
  request at a time; `dfo` rows; `dfx` when another player holds it; no consume of a fish that is not ours.
- **PIE** `test_river_drop.py` (-WithRhi, through the real receiver: the bridge's `peers.csv` and the game's `game-*.csv`):
  the landed catch's drop id is 32 lowercase hex digits; reported in the hand, then lying with its pose; `dfx` lets it go; a web
  fish row is shown with its species, length and pose (yaw 30°), taken with E, reported held and foreign, and the room's
  answer makes it the player's own; after a PIE restart on the same profile the catch has the web fish's drop id.
  [result.json](result.json).
- **Regression PIE**: `test_river_catch.py` (#2697) and `test_river_fishing.py` (#2696) pass on the same build. The fishing
  test failed once on the release step (no notice) and passed on the rerun.
- `node tools/unreal-engine/fishing-contract.mjs --check`: current (the web's fishing sources are unchanged).

| Picture | What it shows |
|---|---|
| ![](web-unreal-catch-on-bank.png) | The web (Chrome, `&cloud=` the local Worker) on the bank under the road bridge: the 23 cm perch the Windows game laid down lies by the rod, drawn by the web's own `SharedFish` from the room's row; the two figures are the game's player (Klara, through the launcher) and the test's web player. |
| ![](unreal-web-fish-on-bank.png) | Unreal: a web player's 23 cm perch lying on the bank (the room's row, shown in a free catch). |
| ![](unreal-web-fish-in-hand.png) | Unreal: the same perch taken with E, the player's own now. |

The Unreal pictures follow the game's December date (snow on the bank); the web picture is set to June noon. They show
different moments of the exchange, not the same view; no web/Unreal look difference is claimed from them. The web picture
hides nothing but the start screen: the page was never clicked, so it joins the room and runs `SharedFish.update` by hand.

## Slice 2: other anglers' rod, float and line; the drop key across launchers

The presence frame now carries our rod and float (a fourteenth row: "", "r", or "r,x,y,z,bite" in cm), which the launcher
sends as the web's `hi: 'rod'` and `fb`; every other player comes back to the game as an "fl" row that `BP_LundenPeer` draws
as `src/fishing.js` updateRemote does: the rod in the hand, the float bobbing at their spot (pulled under on a bite) and the
line from the rod's tip, within 60 m. The launcher keeps each catch's drop key in its user data
(`shared-fish-keys.json`), so a catch held in the room is resumed after a new launcher.

- **Launcher, live** `FloatsBiteAndLinesGoBothWaysAndAfterAReconnect` (local Worker, the web player in `fish-web-client.mjs`
  reading other players' states as `ghosts.js` does): the game's rod alone (`hi: 'rod'`, no `fb`), the float
  (`fb` [31.03, -6.99, 121.44, 0]), the bite (…, 1) and the float gone; the web's rod (`fl … 0 0 0 0 0 1`), float
  (`fl … 1 3403 12144 -699 0 1`) and bite; a reconnect with the float out (the web sees it again, the game the web's); 3–4
  states a second from the game (at most 6 allowed), no identical state twice within 2 s; the room keeps the game's id
  across the reconnect. Four runs in a row passed after the web client's own drop updates went back to every 250 ms (sending its
  state every 200 ms with them had made the web's take of the catches test hit the room's 250 ms drop limit once). [launcher-float.log](launcher-float.log)
- **Launcher, live** `CatchesGoThroughTheDropJournalBothWaysAndAfterAReconnect`, extended: after the reconnect the launcher
  is closed (the room shows the fish with no holder), `shared-fish-keys.json` holds the catch, and a new launcher on the same
  user data resumes it (`dfo … held 1`) before the game eats it.
- **Launcher, unit** `TheFishingRowIsTheWebsHeldRodAndFloat`: the row's JSON (`hi`, `fb` rounded to cm, y and z swapped),
  a bite is a change, bad rows refused (not "r", wrong length, bite 2, NaN, out of range); the peer row from the web's state.
- **Launcher suite**: 164 passed, 7 skipped, 1 failed: `RapidGameTicksRespectRateSizeAndStillnessBudget`, the known flake
  #3047, which passed 3 of 3 alone. (A first run also failed three tests whose figure counts did not skip the new "fl"
  rows; they now skip them as they skip "v" rows.)
- **PIE** `test_peer_fishing.py` (-WithRhi, through the real receiver `BPC_LundenNetworkPeers.ApplyPeers`): an older launcher
  without "fl" rows shows nothing; the rod alone in the hand (the river's rod model); the float on the water at the row's
  place within the bob and the line from the rod's tip to it (its length within 3 cm); a bite pulls it 5–6 cm under; more
  than 60 m from the camera no float and no line; a disconnect drops the figure and the reconnect shows rod, float and line
  at once. Our own, through the real station: E takes the rod ("r"), a click casts and the float on the water is
  "r,x,y,z,0" at WaterPoint, the game's packet on the bridge carries it, a bite ",1", E reels in ("r"), the rod put down "".
  [peer-fishing-result.json](peer-fishing-result.json)
- **Regression PIE**: `test_river_drop.py` passes on the same build. `test_peer_rides.py` (only its frame-length checks
  change: 13 or 14 rows) could not run in this checkout, whose export predates #2704 (`interaction.peerRides` missing).

| Picture | What it shows |
|---|---|
| ![](web-sees-unreal-float.png) | The web (Chrome on the local Worker) by the cast spot: Klara is the Windows game through the launcher, holding the rod with its line out to the float the game cast; Webb is the test's web player fishing beside it. |
| ![](unreal-sees-web-angler.png) | Unreal: the web player (the "fl" row from their `fb` and `hi`) on the bank with the river's rod in the hand and the line out to the float (the small red dot on the water). |
| ![](unreal-sees-web-float.png) | Unreal: a web player's rod, line and float (the "fl" row from their `fb` and `hi`), the float at their spot on the water. |
| ![](unreal-sees-web-bite.png) | Unreal: the same float on a bite, pulled under. |

The pair shows the same exchange from both sides (web sees the game's float, the game sees the web's), not the same view.
Visible differences: the Unreal figure holds the river's own rod model (its tip at 188 cm), the web's figure a simpler 1.8 m
proxy; Unreal draws a straight line where the web sags it slightly; the hand's place on the Unreal figure is a guess. These
are documented deviations (docs/development/unreal.md, River fishing, Other anglers).

## Still not here

- Taking a caught fish out of the river for everybody (`rf` catch arbitration, `cloudflare/riverfish.js`) belongs to #2965.
- Another player's splash when the cast lands or a fish bites (the web plays it only for the local angler).
