# #3017: life around the SYMFONISK music in Unreal

Clone `L2675-1209` on `main` (`a93f87aa`), Unreal 5.8.4. `tests/test_sonos_life.py` with
`run-tests.ps1 -WithRhi -WithSound -FixedFps 20` (the silent mixer: `SM_LundenSonos` recorded alone). Result:
[unreal-result.json](unreal-result.json).

## Checks

- `node tools/unreal-engine/sonos-contract.mjs --check`: current. The contract checks each new rule against the web's
  own line (the duck, the counter, the roof, the light, `player.aloft` and the vacuum's missing `pos`).
- `build_sonos.py` builds and compiles, and finds one LED node per speaker in `l1007.glb`.
- `test_sonos_life.py` passed on its third run. The first two found a wrong property name in the test and an inverted
  branch in the build (a restored play counted and E did not); both are fixed.
  - Status light: all three LEDs read the web's dim 0x4a4a4a (0.0685 linear) while off and white
    (1.0) while playing, and white again after the restart.
  - Counter `songs`: 0 → 1 after E, → 2 after D while playing; a restored play counts nothing.
  - Kaffeturbo: the duck goes to 0.3 and every voice's level is exactly 0.3 of its level before. The recording is
    10.19 dB lower (the web's 20 log10(1/0.3) = 10.46 dB). It comes back to 1 when the turbo stops.
  - Roof: over our flat at UNIT_TOP + 1 m the listener's level is -1 and all three room factors are
    floor x wall = 0.09.
  - Load failure: with channel 2's recordings removed, D to it leaves the channel unavailable with no voices, and the
    panel says "Spelas nu: Musiken kunde inte laddas".
  - Restart: the session ended while channel 1 played at volume 5; the next session played channel 1 at volume 5 again
    in all three speakers.
- `tests/test_sonos.py` (#2689), same mixer: every rule passes (gains, all five rooms' factors equal the web's, the voice
  levels, the 18 dB volume step); only its borderline room-difference check failed (28.9 dB recorded against the web's
  22.5, tolerance 6; it passed at 28.0 at #2689's delivery). Nothing of #3017 touches that case (no duck, no roof);
  filed as #3219.

## Pictures

- [load-failed-web-unreal.jpg](load-failed-web-unreal.jpg): the panel with the load-failure line, the lamp speaker's
  white light at its base; web left, Unreal right. The web's panel has buttons; Unreal's has the keyboard line, as
  in #2689.
- [turbo-ducked-unreal.jpg](turbo-ducked-unreal.jpg): Kaffeturbo running while Jazz plays (ducked).

## The vacuum's duck and the visited flats (second delivery)

Clone `L2675-1209` on `main` (`15ece96bd`) with this change. `test_sonos_life.py` (extended), same mixer and
`-FixedFps 20`, passed on its first run and again twice (once together with `test_sonos.py`, which also passed: all
five rooms' factors equal the web's). [unreal-result.json](unreal-result.json) is the last run.

- `sonos-contract.mjs --check`: current (it was stale on `main` only by `audio-params.json`'s hash, #3229).
  New: `units` (L1004 and L1201 where `world.js` puts them, their storeys, footprints, holes and walls) and
  `unitFixtures` (the web's factors for a listener on each of their storeys), with the web's lines and bodies checked.
- `build_sonos.py` builds; `--check` passes.
- Vacuum (#3218), the running vacuum in the hand (`BPC_LundenHand.Take`, `BP_LundenMess.Running`), measured from its
  origin to the nearest speaker actor's: 599.007 cm ducks to 0.45 (every voice's level / room factor is 0.45 of the
  undamped gain); 600.05 and 601.0 cm stay at 1; stopped at 599 cm 1, running again 0.45; with Kaffeturbo as well 0.3
  (the turbo goes first, as `main.js`), when the turbo ends 0.45 again, the vacuum off 1. By the lamp speaker
  (147 cm) 0.45.
- Visited flats: on both storeys of L1004 and L1201 `UnitAt` finds the flat and storey, the listener's level is 0 and
  the three room factors are the web's (0.09, 0.45, 0.45). Before this change the upper storeys counted as level 1.
- The roof, the turbo (10.32 dB lower, web 10.46), the counter, the load-failure line and the restart still pass.

- [vacuum-by-lamp-unreal.jpg](vacuum-by-lamp-unreal.jpg): the vacuum running in the hand (its dust meter at the top
  left) by the lamp speaker, whose status light is white, while Jazz plays ducked to 0.45.

## The other roofs (third delivery)

Clone `L2675-1209` on `main` (`21a65690a`) with this change. `test_sonos_life.py` (extended with 4c), same mixer and
`-FixedFps 20`, passed on its first run; [unreal-result.json](unreal-result.json) is that run (`otherRoofs`).

- `sonos-contract.mjs --check`: current. New: `roof.aloft` (`ROOFS.aloft`, 2 m) and `roofFixtures`, the web's factors
  on an Å-hus's hip roof (-0.24, 40.82) and on the grass beside it (-13, 40.82), with `groundY` there (-3 m).
- `build_sonos.py` builds; `--check` passes. `build_car.py` was rebuilt (its radio hashes `sonos-contract.json`) and
  its `--check` passes.
- On the Å-hus roof (its collision at 1380.9 cm) the listener is aloft, level -1, and all three factors are 0.09, as
  the web. There is no ground collision under the house, so `GroundHit` is false; no ground counts as aloft.
- On the grass beside it the ground is found at -301 cm (web -300), the listener is on level 0 and the factors are the
  web's ground ones (0.09, 0.45, 1). Flying there with the feet 10 cm under ground + 2 m gives level 0, 10 cm over it -1.
- A one-off probe (not kept as a test) compared `GroundUnder` with the web's `groundY` at the centres of the 763
  distinct "exposed" boxes of `spawn.surface` outside our footprint (roofs, loftgång, terraces, canopies, the patio,
  the river park's deck) and at the 17 `ground.points`: the aloft decision agreed at 779 of 780 points. The one
  difference is a box centre exactly 2.00 m over the web's ground, where the Unreal ground lies 1 cm lower. All 186
  points without ground collision under them are aloft on the web too. The ground points lay within 21 cm of `groundY`.
- `test_sonos.py` passes (the five rooms' factors equal the web's). Its first run failed once on the aim line (empty
  0.3 s after turning to the lamp speaker, at real time; every room factor and recording passed); the rerun passed.

- [a-hus-roof-unreal.jpg](a-hus-roof-unreal.jpg): standing on the Å-hus's hip roof by its roof box while Jazz plays
  (the panel is still open from the step before); here all three speakers are at 0.09.
