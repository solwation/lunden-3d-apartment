# #3346: the toilets' lid, flush and paper in Unreal

`tests/test_toilet.py` in PIE on L_Lunden (`-WithRhi -FixedFps 20`, hidden, 2026-12-27, OLW-B-W11), real E presses through
`BPC_LundenHand.TryUse`. All 17 checks passed (`toilet-report.json`): one `BP_LundenToilet` per exported toilet; the
export's parts in the web's frame (button at 0 / 8.5 / 84.4 cm); the lid opens (+19 cm, `lids` +1) and shuts (uncounted);
the button dips 4 mm and the water drains 4.4 cm, a second press while the tank fills does nothing, all back after 6 s
(`flushes` +1); four sheets pulled, a fifth refused, torn off into the hand, the roll refused with the wad in the hand;
the wad thrown into the shut toilet opens the lid (uncounted), flushes (`flushes` +1) and swirls away (`toiletPaper` +1);
the upstairs toilet's lid counts as a second thing.

| Unreal | Web (same camera) |
|---|---|
| ![](unreal-lid-open.png) | ![](web-lid-open.png) |
| ![](unreal-paper-hanging.png) | ![](web-paper-hanging.png) |

Unreal only: `unreal-wad-in-hand.png`, `unreal-wad-in-bowl.png` (the wad on the water as the lid rises),
`unreal-upstairs-lid-open.png`.
