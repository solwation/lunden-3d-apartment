# #2609 — Unreal: snow cover, thaw and snow steps

Design and limits: [Unreal docs, Snow cover (#2609)](../../development/unreal.md#lighting-sky-and-weather-2283).
Delivered in `98206fb1`.

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/tests/snow-cover-fixture.mjs` (Jan + Feb 2026: rain, snowfall across the month boundary, frost, thaw with rain on the snow, a second light snowfall; the web's `SnowCover` fresh at each sample) | `SNOW_COVER_FIXTURE_OK 179 samples` (17 partial covers, peak 1.0) |
| `dotnet test unreal/Launcher.Tests` (Windows, .NET 10) | 92 passed, 5 skipped (live/OS-specific), 0 failed; `SnowCoverTests`: the table's cover = web within 1e-5 at all 178 samples with data, the hour without data has no row, spin-up without the earlier month, `snowStep` |
| `run-python.ps1 tools/unreal-engine/tests/snow_cover_check.py` (UE 5.8.4, headless) | `LUNDEN_SNOW_COVER_TEST samples=179 partial=17`: actor `SnowCover` and `MPC_LundenVegetation.SnowCover` = web within 1e-5 at every sample; calendar fallback (Jan 1, Jul 0, no data → 1), easing 0.25 after 1 s and the web's exponential approach after 20 s, `SnowLies` hysteresis, `ForceCover`, manual weather → calendar |
| `test_audio.py` (PIE, `run-tests.ps1`) | `LUNDEN_AUDIO_TEST_OK`; snow case on grass: cover 0.5 → `snow`, 0.1 → `grass`, 1.0 → `snow` (2 steps each, 10 °C: not `snowCold`) |
| `real_weather_check.py` (#2608 regression, 16-field rows) | `samples=37 sky=37 failures=0` |
| `build_materials.py --check`, `build_real_weather.py --check` | `LUNDEN_MATERIALS_CHECK_OK 70 materials`, `LUNDEN_REAL_WEATHER_OK actor=1` |

## Web and Unreal at the same cover (21 June 14:00, forced cover 0.15 / 0.5 / 1, web `&snow=`, Unreal the shot's collection value)

Left web, right Unreal (`capture-web-views.cjs` / `capture-streamed.ps1`, Nanite kept).

- [Street north of L1007](web-unreal-street.jpg): the pavement strip whitens in both; **the street asphalt stays bare in this
  Unreal capture** because the START court surface (`MI_LundenAsphalt_StartNight`, a copy `start_night.py` makes at import)
  was copied before the master rebuild in this checkout. The changed `material-map.json` re-imports every zone on the next
  `sync-import.ps1`, which regenerates the copy with the snow step. The web's lee (less hold along the north facade) and the
  plough ridge are #2782.
- [Patio lawn](web-unreal-patio-lawn.jpg): grass and paving snow in step (few spots at 0.15, mostly white at 0.5, white at 1);
  the hedge stays green in Unreal (#2784). Patches lie elsewhere (GPU hash noise differs bit for bit).
- [Hus L roof](web-unreal-roof.jpg): the felt switches to snow when snow lies (≥ 0.3) in both; the campus/backdrop roofs and
  land stay unsnowed in Unreal (#2784).

Follow-ups: #2782 (lee and plough ridge), #2783 (snow caps on sills, copings, rails, benches), #2784 (backdrop roofs,
hedges, cars), #2785 (simulated temperature for cold snow steps without data).
