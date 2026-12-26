# #2355: the roof picnic's F, toast and held category in Unreal

This slice ports the last three picnic behaviours that the web has and Unreal lacked:

- **F puts the thing in the hand back at its home.** The web's `toggleFurniture` calls `heldItem().putBack()`.
  `PicnicClient.attach` turns that into a room `put` at `picnicHome(i)`, turned as laid. `BP_LundenPicnic` now sends
  `put i x y z 0` at the contract's home on F (`build_picnic.py`). With empty hands, F asks nothing. Unreal has no
  furniture toggle, and the web's pad has no F.
- **Toasting with a picnic glass.** `PicnicGlass` is a `things.js` `Glass`, so the right button calls `useAlt`, which
  calls `main.js` `toastHandler`. In Unreal the right button (pad LT) calls `BP_LundenNewYear.ToastAt`, the toast that
  the flutes and the living-room glass already use. That gives the line, the clink, the badge, the room's `toast` and
  Olof's answer. The held glass then rises out and up for 0.9 s with the web's clink-jerk and lean (`Glass.tick`).
  When another player toasts, a held picnic glass answers once (`Back`). When they answer, the glass is only raised
  (`ghosts.onToast`). The bottle does not toast, as on the web.
- **Other players see the glass or the bottle in your hand.** `src/heldcategory.js` maps `PicnicGlass` to `cup` and
  `PicnicBottle` to `bottle`. The picnic writes that into the new `BPC_LundenNetwork.HeldWire`, and `HeldState` sends
  it as `hi` while the hand shows nothing (`build_network.py`). The launcher already lets `cup` and `bottle` through,
  so the wire is unchanged.

Pictures (5.8.4, PIE with RHI, `-FixedFps 20`, the run that produced `result.json`):

- `web-picnic-toast.png`: the web at noon, glass 1 in the hand at the top of a toast. The view is from the blanket,
  level and away from the board, as in the Unreal test. It was captured by a one-off Playwright script: the glass is
  taken through `picnicSync.run` (no room), and `toastT = 1` is stepped to 0.47.
- `unreal-picnic-toast.png`: the toast in Unreal, from `tests/test_picnic.py`, taken on the way up (more than 8 cm).
  At the top the glass rose 12.0 cm and leaned 14.3°. The web's top is 12 cm: 10 cm plus the 2 cm jerk.

Checks:

- `tests/test_picnic.py` (`-WithRhi -FixedFps 20`): 32/32. Ten checks are new:
  - the held row is `cup` with a glass in the hand, empty once it is put down, and `bottle` with the bottle;
  - `BP_LundenNewYear` is present;
  - the toast uses a `TOAST.lines` line, raises and leans the glass, brings it back, and sends no picnic request;
  - another player's toast gets an answer line (`Back`);
  - their answer only raises the glass;
  - F sends `put 1` at `picnicHome(1)` with yaw 0;
  - the room's answer stands the glass at home;
  - F with empty hands sends nothing.
- `build_network.py`, then `build_picnic.py`: both OK. `build_network.py --check` was green before the change.
- `picnic-contract.mjs --check`: current. `picnic-contract.test.mjs`: 3/3. `graph-literals.test.mjs`: 2/2.

Not checked: a live room with two real clients, the badge line and the clink as heard or seen (the test reads
`BP_LundenNewYear`'s counters), the pad's LT, and a packaged build.

Visible differences in the pictures:

- The web draws the arm and hand around the glass. Unreal draws no hand, because the picnic holds its things itself,
  not through `BPC_LundenHand`. This is the same gap as #3237 for the flutes.
- The Unreal glass is paler and its wine less visible. #3096 already covers this.
- Unreal shows no HUD, and the clouds differ. These are the test's capture settings and the sky.
