# Caught fish on the oven tray and in the air fryer (#2341, #2355)

Windows PIE, `L_Lunden`, `test_fish_appliances.py` (26/26, [result.json](result.json)), with `test_oven.py` 65/65 as the
regression. The catches are landed with the fishing station's own `LandCatch`; everything on the tray and in the basket
is done with ordinary `E` presses. Not run: a packaged build, a full `sync-import.ps1` to its end (stopped after
`build_sausages`), and no web pictures from the same spot.

![Raw roach on the oven tray](fish-raw-on-tray.png)

A raw catch on the tray in the open oven.

![Cooked roach on the oven tray](fish-cooked-on-tray.png)

The same catch cooked, after a restart in the middle of the cooking.

![Cooked perch in the air fryer basket](fish-cooked-in-basket.png)

A cooked catch in the pulled-out air fryer basket.
