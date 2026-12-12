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

## Not in this slice (#2698 remains open for it)

- The float and line of another player (`fb` in the player state, `hi: 'rod'`): the presence frame and peer rows do not
  carry them yet, so neither side sees the other's float, bite dip or line.
- Taking a caught fish out of the river for everybody (`rf` catch arbitration, `cloudflare/riverfish.js`) belongs to #2965.
- The drop key lives in the launcher's memory: after a new launcher a catch still held in the room is not resumed (the web
  keeps the key in keep.js).
