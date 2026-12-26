# #2345: songbirds in Unreal (blackbird, chaffinch, great tit, robin)

`src/birdsong.js` `BirdSong`'s song part ported to `BPC_LundenAudio` (`tools/unreal-engine/python/bird_song.py`):
songPlan's rate by month, day, hour and rain, a crown top within 40 m, the month's species mix, one of four phrases
per species baked from the web's own `songPhrase` and played through `PlayRoomSound`, at most two at once.
Docs: [Unreal version, Songbirds](../../../development/unreal.md#footsteps-wind-and-outdoor-sound-2287).

There is no picture to compare: this is sound. The checks:

- **Phrases against the web** (`tests/bird-song-browser.cjs` renders `sfx.birdCall` offline in Chromium,
  `tests/bird-song-compare.py` compares it with `bird_song.bake`): 16/16 phrases, level within 0.002 dB,
  5 ms envelope r ≥ 0.9999, 10 ms pitch track r ≥ 0.978. [bird-song-compare.json](bird-song-compare.json).
  `pitch-web-vs-unreal.png`: the pitch track (zero-crossing rate, 0–8 kHz, 1 kHz grid) of the first phrase of each
  species, rows blackbird, chaffinch, great tit, robin; web dark blue, Unreal orange (they lie on top of each other).
- **`tests/test_bird_song.py`** (PIE, `-WithRhi -FixedFps 20`, UE 5.8): the 16 waves in SC_LundenEffects with
  ATT_LundenBirdSong (the web panner's inverse distance); `SongRate` / `SongTimeFactor` = the web's `songPlan` /
  `timeFactor` in 156 cases (worst 5e-7); on 20 May at sunrise + 0.4 h a minute gave 20 draws at the web's rate of
  14 per minute, 19 played and 1 refused by the two-voice cap, only from the two perches within range (never the one
  at 52 m), all four species of May's mix, every one through `PlayRoomSound`; none at night, none with `SongOn` off,
  none without a perch in range. [test_bird_song-result.json](test_bird_song-result.json).
- **`tests/test_audio.py`** (the rebuilt `BPC_LundenAudio`'s footsteps, wind, bed, hail and thunder): passed.
