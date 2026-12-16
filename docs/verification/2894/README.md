# #2894: the watering can's visible pour and its stand in Unreal

Windows 11, Unreal Engine 5.8, hidden `-RenderOffScreen` with the silent mixer (`run-tests.ps1 -WithRhi -WithSound`),
`L_Lunden` in PIE with an isolated profile. No new export: the change reads the existing `interaction.watering` rows and
the web's `src/config.js`, `src/watering.js` and `src/wateringmodels.js`. `BPC_LundenWatering` was rebuilt with
`build_watering.py` (spec `9c2b8be629c8a39c`) and `M_LundenWateringStream` is new.
No packaged build was made.

## What changed

- E on a plant with a can that holds a dose starts the web's `waterPlant` animation: for `pourSeconds` (1.2 s) the held
  can rolls by `WATERING.tilt x sin(pi k)` about the view's axis, a thin stream (`streamRadius`, the web's colour and
  opacity, unlit) runs from the spout to the plant's soil, and the pour sound plays at the can. When the pour ends the
  stream is hidden and the can returns to its pose in the hand.
- The pour sound is the coffee's baked `sfx.pour` wave (`SW_LundenCoffeePour`, the same function and length).
- The stand: the web's `wateringCanRack` is an invisible place at `WATERING.home`, which is where the export puts the can
  (on the kitchen counter by the sink). The hand's normal E at the can's home already puts it back there; the test now
  covers it.

## Equivalent places

Only L1007 has a watering can and watering (`src/watering.js` builds one rack). Houses A, B and C are not applicable.

## Checks

- `build_watering.py --check`: passed.
- `test_watering.py` in PIE: 42/42 (`unreal-result.json`). The new checks:
  - mid-pour, the stream runs from the can's spout to the plant's soil (its middle and length within 1 cm);
  - the can tilts its spout down while pouring (more than 3 cm lower than before the pour);
  - the pour sound plays at the can (a playing audio component with the pour wave);
  - after the pour the stream is hidden and the can upright again (spout within 0.5 cm);
  - normal E at the stand puts the can back at its home, with its water kept.
- The test's E presses now wait on state and press again when a loaded editor drops a press (the known flaky palm
  pour and can take); each retry is logged as `LUNDEN_2894_RETRY`. In the final runs the first take and the put-back
  each needed one retry.

## Pictures

- `unreal-pour-mid.png` / `web-pour-mid.png`: the palm mid-pour from the same pose over the player's shoulder
  (`web-shots.cjs` takes the web's from test_watering.py's logged `LUNDEN_2894_VIEW` pose). The Unreal picture hides
  the player's own arm and body (a capture from behind the head would see them from inside); the web shows the hand.
  The tilted can, the spout's direction and the stream into the palm's soil match. The Unreal stream reads paler and
  thinner against the floor than the web's (the same colour and opacity, Unreal's tonemapping): visual polish for #3096.
- `unreal-stand.png`: the can back on its home on the kitchen counter after E.

## Not tested

Listening to the sound (the silent mixer only shows it playing); a packaged build.
