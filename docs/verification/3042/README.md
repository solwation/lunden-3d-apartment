# #3042: the Spider-Man suit in Unreal (part delivery)

Unreal 5.8.4, OLW-B-W11, `-WithRhi`, fixed 20 fps game time, 14:00 in June. `build_spider_suit.py` built
`BP_LundenSpiderSuit` and placed the folded suit, its pick, the strand, four splats and the controller in
`Level_l1007_interaction`.

| Picture | What it shows |
|---|---|
| `unreal-suit-drawer.jpg` | The second drawer of the MALM in Sovrum 2 opened with E: the folded suit (red, blue folds) in it, aimed at. |

## Checks (`test_spider_suit`, last run)

- E (one press) opens the drawer; the suit's pick is then what the view hits ("Spindelmannendräkten"); E puts it on:
  `Worn`, the three folded parts hidden, `JumpZVelocity` 370 → 700 cm/s (`SPIDER.jump` 7 m/s).
- At our house's façade by the spawn (x 287.5, the wall at y −0.6, normal (0, −1, 0)): `Outdoor()` true and
  `Tall((0, 1, 0))` true when called directly, but W held into the wall for 2 s did not hold on (`Climbing` false).
  The climb, the strands, the swing, the fling and the soft landing are therefore not verified; see
  `docs/development/unreal.md` "The Spider-Man suit" for where to look.
