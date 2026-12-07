# #2662 River mallards in Unreal: dabble, preen, shake, night rest and take-off

Source: the web's `src/duckbrain.js` (DuckFlock), `src/duckmotion.js` (DuckActivity, duckPose), `src/ducklife.js`
(duckNight, duckSleepPose) and `src/ducks.js` update, baked by `tools/unreal-engine/river-duck-day.mjs` and
`export-river-ducks.js`; played by `BP_LundenRiverDuck` (`tools/unreal-engine/python/river_ducks.py`).

## Checks

- `node tools/unreal-engine/river-duck-day-test.mjs`: the day on the web's analytic river ground, 11.6 s; every bird asleep
  at 00, 02 and 23, awake at noon, back on its roost at midnight (within 2 × `DUCK_LIFE.arrive`), and the day shows sleep,
  dabble, preen, shake, swim, waddle and idle.
- Full export (`export-world.mjs`, peak 4.5 GB) and `node tools/unreal-engine/check-export.mjs`: current, 37 files,
  10 754 nodes, 410 sources. The real day on the drawn terrain: 60 497 keys for the four birds, 11 clips per sex.
- UE 5.8.4: `import_world.py --zones river-duck-female,river-duck-male` (11 clips each), `build_site.py`
  (`LUNDEN_RIVER_DUCKS_OK 4 mallards, 60497 day keys, 11 clips`), then `test_river_ducks` in PIE on L_Lunden: **Success**
  ([unreal-result.json](unreal-result.json)). Every scene sets the controller back to its BeginPlay state and the sky hour
  to a moment inside a behaviour, as for a player who joins then: the bird stands 0.0 cm from the baked day and its clip
  time is within 0.03 s of the hour's (swim 0.489/0.500 s, dabble 1.499/1.528, preen 1.958/1.968, shake 0.512/0.523, the
  four sleepers 0.232–0.246/0.250). Dabbling puts the head 5.7 cm and the tail 60.1 cm over the feet (swimming: 61.0 and
  33.0), sleeping lowers the head to 42 cm. A walk at 0.88 m/s does not startle the swimming duck; a run at 3.96 m/s
  starts the take-off (body 103 cm over the feet after 0.9 s), a second run within the cooldown does nothing, and the
  bird returns to its swim clip.

## Pictures (web left, Unreal right)

The web pictures come from its own scripts (`tools/duckmotion2126browser.cjs` after phase, `tools/ducklife2202browser.cjs`
after phase, night-pair with the noon light); the Unreal pictures from the PIE test. The cameras are not matched: the
web's flock is random per page load, so its birds are elsewhere.

- `swim-web-unreal.jpg`, `dabble-web-unreal.jpg`, `preen-web-unreal.jpg`, `sleep-web-unreal.jpg`, `takeoff-web-unreal.jpg`

## Not verified

- A second Windows client was not run: the mallards have no network state on the web or in Unreal, and the PIE scenes
  show that a controller started at any hour shows the same baked moment. Two clients agree as far as their
  `BP_LundenSky.Hour` (the shared room time) agrees; a take-off is local to the player who caused it, as on the web.
- Packaged game, gamepad run (the take-off reads the pawn's speed, not the input device), sounds (not ported).
