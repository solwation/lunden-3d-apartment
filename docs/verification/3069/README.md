# #3069 verification: the AK-47 in Unreal

Unreal: `tools/unreal-engine/tests/test_rifle.py` (PIE `-WithRhi`, fixed 20 fps, 13:00 with the sky's clock stopped) green
(`result.json`). Web: the real page (a Playwright capture: the drawer toggled open, the rifle taken, `Rifle.shoot` once, an
empty magazine stepped 0.6 s into the reload) from the Unreal pictures' eyes (vertical FOV 58.7°, the Unreal capture's 90°
across at 16:9). Left web, right Unreal.

- `pair3069-drawer-open.jpg`: the NORDLI chest in Sovrum 1's Klk with its wide bottom drawer pulled out, eye (4.68, 4.87,
  4.55) m looking down: the rifle lies on its side in the drawer, the curved magazine to the back, on both.
- `pair3069-held.jpg`: the rifle taken, 6 m from the Nerf target (risen while it is held), the hand round the pistol grip.
- `pair3069-flash.jpg`: the same view with the muzzle flash (the web's single shot; in Unreal the flash held on for the
  picture, as it lasts 0.045 s). The Unreal flash is smaller and more orange in daylight than the web's star: #3253.
- `pair3069-reload.jpg`: 0.6 s into the reload, the rifle tipped and the empty magazine dropped.
- `unreal3069-target.jpg`: one click at the face from 6 m: 40 points on the board and the bullet hole on the target.
- `unreal3069-holes.jpg`: the 29 holes of the automatic burst on the path 3.5 m ahead.
- `unreal3069-dropped-magazine.jpg`: the empty magazine lying flat on its side on the path after the reload (the white shape
  round it is the hand's put-down ghost of the rifle, not part of the rifle).
- Differences: the dark board with a figure in the web pictures is an overlay of the capture, not in the scene; the Unreal
  player sees their own body (#2669); the web capture renders every layer (`camera.layers.enableAll()`): in the real web page
  the held rifle is hidden far from the chest, a web bug (#3251).
- `result.json` `play`: `shut` (the rifle on the drawer's pivot at the contract's home, the zone's still copy hidden, its grab
  box off), `open` (E on the drawer: it slides 30 cm out with the rifle, grab box on; E takes it), `one shot at the target`
  (one click: 29 rounds left, one hit, one hole on the target, 40 points, no automatic fire after the release), `automatic`
  (held: 10.0 shots/s = 600 rpm until empty, a hole for each of the 30 shots, one reload, the magazine dropped and landed on
  the path, a full magazine shown again), `put back` (E into the open drawer: back on the drawer's pivot), `shut again` (E
  on the drawer: the rifle back at its home, 0.0 cm off, grab box off).
- Also green: `node --test tools/unreal-engine/tests/rifle-contract.test.mjs` (the contract current), `build_nerf.py`,
  `build_rifle.py` and `build_hand.py` and each `--check`.
