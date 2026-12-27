# #2345: gull and corvid calls in Unreal, and the flushed gulls' alarm

The rest of `src/birdsong.js` `BirdSong.update` ported: `BP_LundenBirdCalls` in the site level
(`tools/unreal-engine/python/bird_calls.py`) decides who calls; `BPC_LundenAudio` (`bird_song.py` `CallRates`,
`PlayCall`) has the rates, the baked calls, the voice cap shared with the songbirds and the walls' losses.
Docs: [Unreal version, Gull and corvid calls](../../../development/unreal.md#footsteps-wind-and-outdoor-sound-2287).

There is no picture to compare: this is sound. The checks:

- **Calls against the web** (`tests/bird-song-browser.cjs --calls` renders `sfx.birdCall` offline in Chromium,
  `tests/bird-song-compare.py --calls` compares it with `bird_song.bake`): 24/24 calls (gull call, laugh and alarm,
  jackdaw, hooded crow, magpie; four each), level within 0.004 dB, 5 ms envelope r ≥ 0.993, the autocorrelation
  fundamental per 10 ms frame equal in every frame (median error 0) where the zero-crossing track of these
  harmonic-rich waves does not correlate. [bird-calls-compare.json](bird-calls-compare.json).
  The first comparison found two bake errors, fixed here: the browser normalises its built-in square and sawtooth
  waves to a peak of 1 (the calls were 1.43 dB too loud) and its sawtooth has the opposite sign of the old bake.
  `pitch-web-vs-unreal.png`: the fundamental of the first call of each kind, web blue, Unreal orange (on top of each other).
- **`tests/test_bird_calls.py`** (PIE, `-FixedFps 20`, UE 5.8): the 24 waves in SC_LundenEffects with
  ATT_LundenBirdSong; `CallRates` = the web's `gullRate` / `corvidRate` in 135 cases (worst 5e-7); with three gulls
  and three corvids round the eye on a June noon, 240 s gave 10 gull calls (web rate: 12) and 35 corvid calls (30),
  only from the birds within 60 m / 50 m (never the gull at 72 m or the jackdaw at 65 m), the gulls' calls and laughs,
  each corvid with its own species' calls; a gull flushed 8.5 m away gave one alarm at its place, one flushed beyond
  60 m none; none at night, none with `SongOn` off, none with no bird shown.
  [test_bird_calls-result.json](test_bird_calls-result.json).
- **`tests/test_bird_song.py`** (the songbirds, rebaked with the same bake): passed.
