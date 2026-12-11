# #2691: computers shared with the room in Unreal (Lime)

The clubhouse's Lime computer in the Windows game joins the web's shared computers (`cloudflare/cinema.js` RoomCinema per
`COMPUTER_MEDIA` station, `src/computerhub.js`, #2241 `src/screenshare.js`): power, app choice, control per screen and the
controller's Klossar picture, both ways. Unreal 5.8.4, OLW-B-W11, `-WithRhi`.

## Pictures (`tests/test_computers_shared.py`, the real receiver fed the fixture's rows)

| Picture | What it shows |
|---|---|
| `unreal-lime-off.png` | Lime switched off in the room: the dark monitor glass. |
| `unreal-lime-startsida.png` | After the game's E asked the room to switch it on: the room's start page, nobody controls. |
| `unreal-lime-watching-web.png` | A web player plays Klossar on Lime: their relayed picture (a real `BlocksGame` encoded by the web) drawn with Lime's own drawing, "Webb spelar". |
| `unreal-lime-refused.png` | The game's E while the web player controls: the web's words, nothing sent. |
| `unreal-lime-playing.png` | The game in control playing Klossar; its picture goes out for the launcher. |
| `unreal-lime-own-startsida.png` | The game chose the start page (key 1): the round ended, the in-control keys. |
| `unreal-lime-web-off.png` | After a reconnect the web player switched Lime off: dark again. |

## Checks

- `Launcher.Tests` (Linux dotnet, local Worker `cloudflare/dev.mjs`): full suite 148 passed, 7 skipped.
  `SharedComputersTests`: commands, the picture's `encodeBlocks` text and strict decoding, the rows against
  `tools/unreal-engine/wire/computers-shared.json`, and the live run with a web player on the web's own `CinemaPlayer` and
  `screenshare.js` (`tests/pc-web-client.mjs`). Its rows and refusals: [live-launcher-rows.txt](live-launcher-rows.txt)
  (the game's power once; the web's control and its very Klossar frame on the game's rows; the game's claim, power and app
  refused as new events; the game's picture on the web, once before keyMs; the web refused; Turkos held by the web while the
  game keeps Lime; the game's app choice; a reconnect while the web switches off).
- `test_computers_shared` (`-WithRhi`): [result.json](result.json) with the packets the game wrote.
- Regression: `test_clubhouse_blocks` (Lime without the room) passes; in `test_gamepad_features` the Lime, boule, fishing
  and football sections pass (its TV section read a stale generated `BP_LundenLoungeTV` in this checkout, not rebuilt for
  #2687/#2688).
