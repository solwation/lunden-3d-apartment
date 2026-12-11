# #2700: the roof picnic with laying the table and shared state in Unreal

The web's roof picnic on Karpvägen 6–8 (`src/roofpicnic.js`, ROOF_PICNIC) stands in the Windows game with its blanket,
cushions, board, six cheese and six charcuterie portions, two wine glasses, the bottle and the three lanterns, and its
state is the room's (`cloudflare/picnic.js`, `src/picnicclient.js`) through the launcher (`SharedPicnic.cs`). Unreal
5.8.4, OLW-B-W11, `-WithRhi`, ordinary game camera (default field of view) standing on the blanket by the cushions,
13:00 in June (night: 22:30).

## Pictures

| Picture | What it shows |
|---|---|
| `unreal-picnic-day.png` / `web-picnic-day.png` | The site as laid, the same eye and view in Unreal and on the web (web: `?at=` on the roof, camera aimed at the picnic's centre). |
| `unreal-picnic-holding.png` | Glass 0 taken through the room; the line under the board says the web's "Picknicken väntar på rummet" from the step before. |
| `unreal-picnic-poured.png` | The bottle held (in front of the camera, upright with the view), aiming at glass 1: "E · hälla vin i glaset". |
| `unreal-picnic-laid.png` | After laying: glass 0 and glass 1 put on the blanket / cushion where the view met it, the bottle put down, one cheese eaten, the room's refusal shown under the board. |
| `unreal-picnic-night.png` / `web-picnic-night.png` | 22:30: the lanterns lit. Unreal lights the blanket with a real candle light per lantern (#2952) where the web draws an additive glow decal. |

## Checks

- Live launcher test against the local Worker (`cloudflare/dev.mjs`) with web players on the web's own `PicnicClient`
  (`Launcher.Tests/SharedPicnicTests.cs`, `tests/picnic-web-client.mjs`): 2 passed. The game lays the table (take, put,
  take, two sips, put, take the bottle, pour, a refused second pour "Flaskan är tom eller glaset fullt", put, three bites);
  a second web player that joins afterwards reads the exact contents (places = `WebPlace`, turns = `WebTurn`, ml 112.5 /
  112.5 / 675, used false / true / false, food 5 / 4); the web's take, put home and bite reach the game's rows; the game
  takes the bottle, its connection drops for 3.6 s, and after the reconnect (a new welcome) the bottle is still held and
  the game's; it puts it down and the web sees it. The launcher's rows and answers: [live-launcher-rows.txt](live-launcher-rows.txt).
- `test_picnic` (PIE, `-WithRhi`): [result.json](result.json), 11 checks plus the waits between them, through the real
  receiver (the bridge's `peers.csv`, `BPC_LundenNetwork.ReadPeers`) with the game's packets read back: standing on the
  roof; the site as laid; E without the room says "Picknicken väntar på rummet" and asks nothing; E on a glass asks
  `take 0` and nothing changes before the answer; held in front of the camera in the lower right of the view; E on the
  blanket asks `put 0` at the point the view meets (on the blanket's top, z 1313.9 cm) and the room's answer stands it
  there; E on the bottle `take 2`; E on a glass with the bottle `pour 1` and the wine follows the room's ml (37.5 → 112.5
  of 250: the level × 3); the left button `sip 1`; E on the cheese `bite 0` and the room's count hides the sixth portion;
  a refusal shows; another player's glass is hidden with its foot, stem and wine; no lanterns by day, lit at night.
  Only `take`, `put`, `pour`, `sip` and `bite` were sent.
- `node --test tools/unreal-engine/tests/picnic-contract.test.mjs`: 3 passed (`picnic-contract.json` current; homes =
  `picnicHome`, the stock = `newPicnic`, the launcher's ml caps and portions; six portions each, the blanket on the roof).
- `Launcher.Tests` suite: 152 passed, 7 skipped, 1 failed under load (`PlayerRoomBudgetTests.RapidGameTicks…`, run while
  a PIE editor was running) and passed when run alone.

## Differences from the web

- The lanterns' light (deliberate, #2952): a real candle light per lantern instead of the web's camera-independent glow
  decal; the pools are smaller and warmer.
- The wine glasses read fainter than on the web (a translucent bowl lit as a surface, foot and stem, instead of the web's
  lathe with its transmission), and the wine reads darker.
- The blanket's stripes are crisp bands; the web's canvas texture is softer with a fine weave (here only its 12 % lightening).
- Not ported: sitting on the cushions, the eating and drinking sounds and animations.
