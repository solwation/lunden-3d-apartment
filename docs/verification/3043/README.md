# #3043: sliding down steep ground in Höje ådal (Unreal)

Web: `src/farwalk.js` `slopeAt` / `slideAt`, `src/player.js` `Player.slideStep` (#1281), `WALK.maxSlope` 0.7, `slideOut` 0.85,
`slideSpeed` 3.5 m/s, `slideAccel` 9 m/s². Windows build: UE 5.8.4 editor PIE (`-WithRhi -FixedFps 20`), stock
`/Game/Lunden/Maps/L_Lunden`, 14:00 on 15 June, clear.

## Pictures

| Put down on the steep bank (Unreal gradient 1.01, web 1.07) | 0.35 s later, sliding down at up to 3.5 m/s |
|---|---|
| ![](unreal-steep-before.jpg) | ![](unreal-steep-sliding.jpg) |

The movement is the result, so the pictures show only where it happens. The numbers below are the evidence.

## Checks

- `node tools/unreal-engine/slope-contract.mjs --check`, `node --test tools/unreal-engine/tests/slope-contract.test.mjs`
  (4/4) and `tests/graph-literals.test.mjs` (2/2).
- `tests/test_slope_slide.py` (PIE), [`unreal-result.json`](unreal-result.json), 15/15:
  - probes: Unreal's traced ground decides slide / no slide as the web's `groundY` at 414 of 446 spots (93 %);
  - steep (web 1.07, Unreal 1.01, steeper than Unreal's default 44.8° walkable floor): slides at up to 350 cm/s, 8.3 cm
    off the web rule's path on Unreal's ground, at rest 8.3 cm from the rule's end (184 cm travelled, rule 176 cm, web
    on its own ground 194 cm); walkable floor 84°;
  - between (web 0.81, Unreal 0.78, which Unreal's walk climbed before): slides at up to 350 cm/s, on the rule's path,
    at rest where the rule ends (106 cm; the web on its own ground slides 263 cm, because the drawn bank is lower there);
  - gentle (Unreal 0.57): no slide, 0 cm moved;
  - W straight up the steep bank for 1.5 s: 0 cm gained;
  - on the courtyard: the player's own walkable angle (44.77°) again.

## Deviations

Unreal traces the drawn ground (the site collision), the web its analytic `groundY`. The two differ by up to some
decimetres in places, so the same spot can end a slide earlier in Unreal (the first steep candidate's bank: rule travel
176 cm against the web's 263 cm). The test therefore compares Unreal with the web's rule run on Unreal's own ground and
reports the web's own path alongside. Not ported: the web's per-sub-step "no height gained" check (taking back the uphill
part does its work) and its `lastDry` bank memory.
