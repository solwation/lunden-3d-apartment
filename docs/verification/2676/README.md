# #2676: the clubhouse's disco light and chairs in Unreal

Unreal 5.8.4 on OLW-B-W11, Windows checkout of branch `issue-2676` (`d832af81`, builder fix `74a445c2`) on `main`
`b60e144f`, export of `d832af81` (`check-export.mjs`: current, 441 sources). Web pictures from the same checkout.

## What was ported (web rules from `src/playroom.js`)

- **Disco light** (#1365, #1642): starts on; E on the wall switch by the door or on the ball toggles it. While on,
  BILJARD's ceiling lamp runs at `PLAYROOM.disco.lampDim / zones.lamp[1]` (700 → 77.8 lm) and its diffuser at
  `panelDim / zones.panel[1]`, and the ball shines; switched off the lamp and diffuser are normal and the ball is dull
  (`× 0.28`). Not saved or shared, as on the web.
- **Chairs**: the eight BIO chairs and the four clubhouse computer chairs, from the new `src/clubhouseseats.js` (the
  web's Playroom now builds its pick boxes from the same rows, unchanged behaviour) through `src/rest.js restTarget`.
  `BP_LundenClubhouseUse` appends them to the player's `BPC_LundenRest` spots at play, so E sits down and E, Space or
  Ctrl get up as on every other seat (#2300, #2363).

## Checks

- `node --test tools/unreal-engine/tests/clubhouse-use.test.mjs tools/unreal-engine/tests/clubhouse-export.test.mjs`:
  3/3 (schema, 12 seats, picks on the exported switch and ball, the BILJARD lamp is an exported light; the walking
  routes and exit clearance of #2675). The web rows equal the old inline seat code (12 rows compared).
- `build_clubhouse_use.py` and `--check`: `LUNDEN_CLUBHOUSE_USE_OK seats=12 picks=2 lamp=700lm scale=0.1111`.
- `test_clubhouse_use` (PIE on `L_Lunden` with rendering): passed ([unreal-result.json](unreal-result.json)).
  Real E through the playhouse; the disco starts on (77.77 lm, ball on, panel dim); E on the wall switch: off
  (700 lm, dull ball, normal panel, 1 toggle); E on the ball: on again (2 toggles); `biostol 7` and
  `datorstolen · Dator · Turkos` each picked by `PickSpot`, seated eye exactly on the spot, E gets up 0.0 cm from
  where the player stood and walking; then ordinary W to the exit and E lands outside (0 cm error).

| | Web | Unreal |
|---|---|---|
| BILJARD, disco on | ![](web-biljard-disco-on.png) | ![](unreal-biljard-disco-on.png) |
| BILJARD, disco off | ![](web-biljard-disco-off.png) | ![](unreal-biljard-disco-off.png) |
| Seated, BIO chair 7 | ![](web-seated-bio.png) | ![](unreal-seated-bio.png) |
| Seated, computer chair Turkos | ![](web-seated-spel.png) | ![](unreal-seated-spel.png) |

## Deviations and visible differences

- The web dims the whole room's ambient term with the disco (`litDisco`, `ambientDim`); Unreal has no ambient term and
  keeps its real light, so BILJARD stays much brighter with the disco on: brightness and colours #2989.
- The disco ball's light spots, the posters and neon glow: #2988. The BIO screen picture and film: #2677. The computer
  monitors' pictures: #2353.
- The badge "Discolampan är tänd/släckt" and the verb in the prompt are not shown: Unreal has no badge line and its
  prompt says "E · Använd" for every switch; rest prompts are #2829.
- Every clubhouse seat is aimed at its seated eye: the computer chairs' web aim (the seat top) lies behind the 105 cm
  chair back, which Unreal's point-and-trace `PickSpot` refuses (*assumption*, as spawn.rest's indoor seats).
- The web pictures show the QR panel of the start overlay.
