# #3348: Pingping carried and hugged in Unreal

`tests/test_pingping.py` in PIE on L_Lunden (`-WithRhi -FixedFps 20`, hidden, 2026-12-27), Pingping taken into the production
hand and hugged with the real right mouse button. All 9 checks passed (`pingping-report.json`): `furn_pingping` is a
carry item and stands between the pillows; with an empty hand nothing is shown and the right mouse button hugs nothing;
taken, he plushes, "Högerklick: krama" shows and both arms go round him (hand mode 8); a hug counts `pingpingHugs`,
squeaks, sends the hearts up and half way he is pulled in and squashed (scale 1.08 / 0.78 / 0.96), and after it he is
back in place; a press within the cooldown hugs nothing, the next after it does (3 in all); put down he plushes, has his
own size and no prompt.

| Unreal (PIE viewport, 1014 × 550) | Web (same camera) |
|---|---|
| ![](unreal-home.png) | ![](web-home.png) |
| ![](unreal-held.png) | ![](web-held.png) |
| ![](unreal-hug.png) | ![](web-hug.png) |

Differences: his navy reads almost black in Unreal (the web's pile normal map is not part of the export, and the room is
dimmer) and the web shows the hands' edges at the bottom corners, where Unreal's hug grips fall just below the frame;
both are lines in #3096. The web's hug shot is frozen half way by hand (hugT 0.45), Unreal's is taken at 0.45 of the hug.
