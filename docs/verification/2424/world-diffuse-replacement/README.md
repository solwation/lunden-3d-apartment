# A diffuse replacement for the world ambient cube

The [one-at-a-time lighting controls](../world-light-controls/README.md) show that the native ambient cubemap carries much of the scene's illumination. This offscreen stock Unreal Editor 5.8 Windows D3D12/SM6 experiment replaced it in memory with a post-process blendable sampling the same linear hemisphere texture at the same diffuse mip. It reads diffuse colour, normal, material AO, screen AO and the live `WindowAmbientFill` from the saved weather collection. The blendable contributes diffuse colour before the existing window pass, without sampling a reflection direction or applying a specular BRDF. The existing window pass, lighting exposure, permitted materials and sunlight remained otherwise stock. The replacement uses the native deferred buffers and is a diagnostic approximation for additional shading models.

The same isolated production `ea071ffcc6458f2d77b6500f7547918eb6075144` map and verified 14-zone `3ad6a9999c2cb59b653d6b54fdc367fea07f1cb1` export were used for all 60 shots. Twelve locked scenes ran under five modes at 640 × 360, with frames 24 and 192 per persistent SceneCapture. Both native and runner exits were 0. All 5,559 expected files and all 259 protected authored packages retained their original bytes. Both new material graphs compiled in memory and were discarded without saving.

| Mode | Native ambient cube share | Diffuse replacement share | SkyLight | GI selection | Reflection selection |
| --- | ---: | ---: | --- | --- | --- |
| Stock | 100% | 0% | Stock | Lumen | Lumen |
| No IBL | 0% | 0% | Zero | Lumen | None |
| Diffuse | 0% | 100% | Zero | Lumen | None |
| Diffuse with GI off | 0% | 100% | Zero | None | None |
| Diffuse with low native mix, guess | 5% | 95% | Zero | Lumen | None |

| Native ÷ web at frame 192 | Stock | No IBL | Diffuse | Diffuse with GI off | Low native mix |
| --- | ---: | ---: | ---: | ---: | ---: |
| Living room, day | .982 | .185 | .931 | .909 | .933 |
| Living room, rug | .846 | .031 | .743 | **.734 outside** | .747 |
| Living room, evening | 1.272 | .861 | 1.251 | .936 | 1.251 |
| Upper floor, evening | 1.313 | .856 | 1.293 | .873 | 1.291 |
| Stairs, evening | 1.562 | 1.032 | 1.543 | .907 | 1.538 |
| START, clear sky | .987 | .955 | .982 | .977 | .982 |
| START, rainy sky | .989 | .965 | .986 | .986 | .986 |
| START, night sky | .988 | .981 | .988 | .988 | .987 |
| Patio, summer | 1.127 | .400 | 1.063 | .952 | 1.066 |
| Patio, Christmas | 1.054 | .365 | .994 | .940 | .997 |
| Palm RGB | 1.360/1.239/1.452 | .647/.611/.380 | 1.202/1.160/1.192 | **.990/.998/.967** | 1.211/1.164/1.207 |
| Hedge R/B and saturation | .545/.681 | 1.189/.988 | .909/.949 | **.934/.975** | .875/.935 |
| Upper bridge rail luminance, raw | 2.448 | .484 | 1.224 | 1.048 | 1.268 |

The existing luminance interval is .80–1.25, the palm uses ±10% per channel, and the hedge colour uses ±15% for each of the two ratios. The stock evening and stairs frame failures predate the in-memory change. With the diffuse replacement and GI off, the palm, hedge and earlier room/sky whole-frame criteria tested here pass, while the independent rug gate fails. The raw bridge number has no neutral pair and cannot substitute for #2391. The patio ratios cover whole frames. They do not measure #2386's local sun/shade contrast. #2424 remains open and no project settings or authored assets have changed.

[Per-crop results and references](score.json), [camera and renderer readbacks](capture.json), [light and pass readbacks](readbacks.json), and [PNG stream receipts](image-streams.json) accompany the selected whole images. Room and sky references are from #2366, stairs is from #2283, patio references from #2386, and the palm, hedge and bridge use the same locked 640 × 360 references as the earlier trials.
