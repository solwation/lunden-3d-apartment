# #2928: the outdoor cats' visitor layer, varied days and snow days in Unreal

`tests/test_outdoor_cats.py` (PIE with RHI, OLW-B-W11, clone L2671-1209, export from 9b785a84 + this change):

- **Baked scenes** (#2654/#2926): all five scenes on variant 0, 0.0 cm from the baked pose, butterfly as before.
- **Varied days:** Greta at 46886 s on variants 0, 1 and 2 of the summer day: 8040 / 8343 / 8420 keys, at
  (-2500, 6100), (-2100, 4800), (-2000, 3400) cm with Wash / Sleep / Look.
- **Snow day:** with snow lying Greta is in except in her 22 snow windows of variant 0; in the window 180–660 s she is out
  on the spring day's pose (0.0 cm off), at an hour between windows she is in again.
- **Seek:** Sotis (social 0.95) at rest at 21658 s, the visitor standing 5.2 m away on a clear way: `route → seek → notice`,
  stopped 130 cm from the visitor, facing them (`visitor-seek-unreal.jpg`). The visitor walks 9 m off:
  `notice → home → route`, back on the baked pose (0.0 cm).
- **Flee:** Snöboll (shy 0.95) at rest at 21848 s, the visitor arriving 3 m away: `route → flee → notice`, 225 cm further
  away before the visitor had stood still for 4 s (`visitor-flee-unreal.jpg`, the cat running off).

The run's automation result was *failed* only because of `BP_LundenMicrowave`'s runtime errors in the composed world
(#3184), not one of this test's checks (`LUNDEN_OUTDOOR_CATS_PIE_OK`).
