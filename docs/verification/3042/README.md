# #3042: the Spider-Man suit in Unreal

Unreal 5.8.4, OLW-B-W11, `-WithRhi`, fixed 20 fps game time, 14:00 in June. `build_spider_suit.py` built
`BP_LundenSpiderSuit` and placed the folded suit, its pick, the strand, four splats and the controller in
`Level_l1007_interaction`. The web pictures are taken from the same eye, yaw and pitch (`result.json` `poses`).

| Picture | What it shows |
|---|---|
| `unreal-suit-drawer.jpg` / `web-suit-drawer.jpg` | The second drawer of the MALM in Sovrum 2 opened with E: the folded suit (red, blue folds) in it. |
| `unreal-climb-look-down.jpg` / `web-climb-look-down.jpg` | On our house's façade by the spawn, 3.4 m up, looking back over the courtyard. |
| `unreal-swing.jpg` / `web-swing.jpg` | A strand from the palm to its splat on the façade, the moment the pull starts. |

## Checks (`test_spider_suit`, passed)

- E (one press) opens the drawer; E on the suit puts it on: `Worn`, the three folded parts hidden, `JumpZVelocity`
  370 → 700 cm/s (`SPIDER.jump` 7 m/s).
- At our house's façade by the spawn (x 287.5, the wall at y −0.6, normal (0, −1, 0)): W held walks into the wall and
  holds on (`Climbing`, `WallN` (0, −1, 0)); W climbs 209 cm in 1.1 s (190 cm/s; `SPIDER.climb` 220 within the
  test's 45 cm/s); A moves 88 cm along the wall past the windows; S climbs down to the foot and walks again (feet
  2.9 cm over the ground at 1.2).
- 9 m out, a click aimed 6 m up the façade: one shot, one splat stuck, the strand attaches, pulls and holds on at its
  anchor on the façade. Space lets go 4.4 m up: the landing takes no life (10 → 10, no fall damage).
- 14 m out, a strand let go of with Space mid-swing at 635 cm/s: `Flinging` with the speed carried on, then landing
  walking (`Flinging` false, 10 lives); W walks 93 cm in 0.6 s afterwards.
