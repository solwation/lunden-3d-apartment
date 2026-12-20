# #3078 verification: the spray cans in Unreal

Unreal: `tools/unreal-engine/tests/test_spray.py` (PIE `-WithRhi`, fixed 20 fps, 15 June 14:00 with the sky's clock stopped,
`-LundenPlayersBridge` with the `spray-3078-fixture` marker) green (`result.json`). Two players over a local Worker
(`cloudflare/dev.mjs` on loopback): `unreal/Launcher.Tests/SprayCansTests.cs` played the 39 `shared gf` packets the PIE run
wrote (`tools/unreal-engine/tests/spray-3078-packets.json`) through the launcher's SharedGraffiti to the room, where a web
player on the web's own GraffitiSync got 38 spots (the launcher skipped one within SPRAY.gap of the last, as `Graffiti.add`)
by the cabinet in red and blue. The real web page was then given those 38 wire records as the room's `gf` message
(`ghosts.onGraffiti`; `tests/spray-web.cjs`, `web-spray.json`: 38 merged) and pictured from the Unreal pictures' eyes.
Left web, right Unreal.

- `pair3078-01-cabinet-shut.jpg`: the grey electrical cabinet by Sankt Lars väg with its door shut (the body from the world
  export, the door from `build_spray.py`): the cans are hidden.
- `pair3078-02-cabinet-open.jpg`: the door opened with E (110°): the six cans on the shelf, red, blue, green, yellow, black,
  white.
- `pair3078-04-two-strokes.jpg`: the red stroke (21 spots, the view swept 70° while the button was held) and the blue one
  (18 spots) on the pavement, 1.6 m from the cabinet. In Unreal the blue can is still in the hand; the small white shape is
  the hand's put-down ghost of the can, not paint.
- `unreal3078-red-held.jpg`: the red stroke being sprayed with the red can in the hand.
- Differences: the Unreal capture is a 1014 x 790 crop of the 104.5° view, so it looks a little closer than the web's
  matching vertical FOV; the dark board with a figure in the web pictures is the capture's overlay, not in the scene; the
  Unreal player sees their own feet (#2669). The paint, the cabinet and the cans match.
- `result.json` `play`: `shut` (all six hidden, grab boxes off), `open` (E: shown, grab boxes on; E takes the red can),
  `red stroke` (34 sprays in 1.8 s at SPRAY.every, 21 spots, 13 skipped within SPRAY.gap, 0 misses, each spot's size inside
  the web's band, the last one sent to the launcher, spraying stopped on release), `blue stroke` (26 sprays, 18 spots),
  `shut again` (both cans put back with E, the door shut, all hidden; 2 takes, 2 puts), 39 `shared gf` packets.
- Also green: `node --test tools/unreal-engine/tests/spray-contract.test.mjs` (3/3), `dotnet test unreal/Launcher.Tests
  --filter "FullyQualifiedName~SprayCans|FullyQualifiedName~Graffiti"` (4/4), `build_spray.py`, `build_graffiti.py` and
  `build_hand.py` and each `--check`.
