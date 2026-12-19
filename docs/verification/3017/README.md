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
