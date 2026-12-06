# #2330: the visitable places' routes in the packaged Windows build, against the web

Run 2026-12-06 on solwation-w11 (Windows 11, WSL2). Windows client: **Lunden 0.2.16** (content 18, source `9f7c7c4a`,
#2825). The archive was rebuilt from the published `lunden-manifest.json` (stable, published 2026-12-06T16:14:19Z): the
0.2.14 archive (`a5980d93`) already on this PC, with the 0.2.16 manifest's five content blobs (`Lunden-Windows.pak`
`62cb7c5d…`, `.ucas` `5a95d90f…`, `.utoc` `84fd3ba3…`, `global.ucas`/`.utoc` from 0.2.15). All 18 files were checked
against the manifest's SHA-256, including `UnrealGame-Win64-Shipping.exe` `e083ad2f…62195953`. The 0.2.16 client
includes #2601 (L1004/L1201 doors and collision), #2602, #2603 (campus) and #2604 (outdoor seats). Web: `main` at
`d3260766`, served locally, headless Chromium (SwiftShader), desktop Ultra.

## How the packaged client was walked

#2815's scripted pad cannot run on this PC: Windows application control refuses the unsigned stand-in
`xinput1_4.dll` (LoadLibraryEx error 4551). `PadShot.cs` therefore got a keyboard mode (`NOPAD=1`). The game runs on a
private desktop, as in #2815. `activate` posts WM_ACTIVATEAPP and WM_ACTIVATE, and `key W 2000` repeats WM_KEYDOWN every
30 ms for 2 s, then sends WM_KEYUP. These messages go through the real engine path: Slate, the player's Enhanced Input,
movement, collision and E (use). `CLOCK=2026-06-21T14:00` pauses the world clock at 21 June 14:00 through a players-bridge
`world-time.csv`. Each leg starts from #2591's synthetic save, whose `PlaceLocation`/`PlaceRotation` set the start
(capsule centre = feet + 95.85 cm; Unreal yaw = 270° − web yaw). The settings were graphics level 2, 1280 × 720, `-dx12`,
windowed, `-LundenNoStartMenu -NoSound`. The Shipping client has no console, so positions are read from the pictures.

The web side, `tools/unreal-engine/tests/visitable-routes-web.cjs`, drives the production page's own `Player` the same
way: one fixed view, KeyW/KeyS held for the same times at 60 Hz, and E as the nearest door's toggle. It records the feet
at every shot. It also walks the three routes waypoint by waypoint, as `tools/walktest.html` and the Unreal PIE tests
(`test_visits.py`, `test_campus.py`) do. Its pictures come from `capture-web-views.cjs` at the recorded poses (pitch −14°
for the living room leg, −3° otherwise). `web-routes-result.json` holds the numbers.

## Places, routes and evidence

| Place | Route walked | Packaged 0.2.16 | Web (`d3260766`) | Earlier evidence |
|---|---|---|---|---|
| L1007 → patio → courtyard | living room → patio door → patio → hedge gap at x 0.6 → lawn, then west along the lawn to the pergola | E opens the patio door; through the patio and the gap onto the lawn; west to the pergola (`packaged-l1007.jpg`, `packaged-lawn-west.jpg`). **The shut patio door does not hold the player** (#2880) | the shut door holds at z 12.48; route and gap pass; west to x −13.5 | #2278, #2280, #2314, #2604 |
| Neighbour's patio | lawn → north at x −2 | held by the neighbour's hedge (`packaged-screen-wall.jpg`) | held at z 17.82 | – |
| Patio hedge corner | patio → due south at x 1.4 | passes onto the lawn (`packaged-patio-straight.jpg`, #2883) | held at z 16.58 (hedge from x 1.26) | – |
| Visit flat L1004 | street → entrance path → front door → in | shut door holds; S, E opens; walks into the hall (`packaged-l1004-door.jpg`) | same; in to z 2.83 | #2601, #2602 |
| Entrance hedge along Hus L | street → south at x −23.5 and x −15 | **walks through the hedge** to the door / into the portik (`packaged-l1004-street.jpg`, `packaged-strip-hedge.jpg`, #2882) | held at z −3.64; **no gap at L1004's door or the portik** (#2881); route goes in at x −9.6 | – |
| Sankt Thomas schoolyard | Freinet (x 72, z −108) → west 9 s into the schoolyard | walks in on the terrain (`packaged-schoolyard.jpg`) | to x 57.6, feet 6.67–6.82 m; waypoint route to (53, −104) passes | #2603 (PIE, 4 checkpoints) |
| L1201, stairwell, garage, lifts | not walked here | – | – | #2601 (PIE: loftgång → L1201), #2302, #2329 |
| Courtyard bench, swing, bus stop | not walked here | – | – | #2604 (PIE + pictures) |

Web route checks (all PASS): the shut patio door holds; patio → hedge gap → lawn; the screen wall and the pergola table
stop the player; START → street → portik gap → entrance path → L1004, its shut door holds and the open door lets the
player 1 m in; Freinet → schoolyard (4 points). No page errors.

## Pictures

Each `packaged-<leg>.jpg` shows the web on the left and the packaged client on the right, one row per shot. The web
pictures are rendered afresh at the recorded pose, so they show doors in their default state. The web's open patio
door (`l1007` 04) and L1004's open front door (`l1004-door` 04) therefore appear shut. From the hedge gap on (`l1007`
06–07), the Unreal player is about 0.5 m further along than the web player, who slid along the fence corner in the gap.
`web-routes-result.json` holds the web feet positions.

## Visible differences and their issues

- Collision: #2880 (patio door), #2882 (entrance hedge), #2883 (patio hedge corner); web route: #2881.
- Glass: the campus windows and L1004's door pane are dark teal or grey in Unreal and light blue on the web (#2362).
- Shadows: the June shadows on the patio and lawn are weaker in Unreal (#2579).
- The courtyard's kettle grill by the play area is missing in Unreal (#2873). A bike shows by the fence in Unreal's
  courtyard (`lawn-west` 03), street life in #2357.
- Distant haze at the campus (#2631).
- Not compared: the start menu, a physical pad, sound, and the L1201/stairwell route in the packaged client.

## Rerun

```text
RUN=<copy dir> NOPAD=1 CLOCK=2026-06-21T14:00 tools/unreal-engine/tests/packaged-gamepad/run.sh <archive>/Windows <leg> route-<leg>.steps x y z pitch yaw
  l1007 140 1120 95.85 -14 102.7 | patio-straight 140 1480 95.85 -3 90 | lawn-west 250 2000 95.85 -3 180
  screen-wall -200 2000 95.85 -3 270 | l1004-street -2350 -500 95.85 -3 90 | strip-hedge -1500 -500 95.85 -3 90
  l1004-door -2330 -140 95.85 -3 90 | schoolyard 7200 -10800 768 -3 180
tools/browsertest.sh node tools/unreal-engine/tests/visitable-routes-web.cjs http://localhost:PORT OUT
```

Each packaged leg takes about 1 min and a free editor slot (≥ 8 GB free Windows memory).
