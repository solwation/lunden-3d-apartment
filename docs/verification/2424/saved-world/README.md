# Shared diffuse environment in the saved Lunden world (#2424)

`BP_LundenSky` switches off the legacy ambient cube blend and captured SkyLight. Its world Weather component
selects None for GI and reflections. `M_LundenWindowDaylight` supplies the existing hemisphere colours as
diffuse light using the convolved mip of `T_LundenHemisphere`, the ambient occlusion terms and the real
`WindowAmbientFill` value. The shared diffuse gain of 1.12 is a *guess*. Direct sun specular uses 0.53,
rounded from the median of the [independent light-isolation measurements](../direct-sun-parity/). Material
overrides were used only for the separate paired neutral railing measurement and were restored after capture.

The stock Windows UE 5.8 editor commandlet built the authored packages and reopened them in independent
processes. The saved Blueprint signature matched the exported measurements. The ordinary Windows sync passed
all 15 steps with 14 zone fingerprints and reused the saved Lighting group. Six authored LFS objects changed,
each verified against its exact package bytes. Native [build, sync and capture details](native-verification.json).

## Saved-world comparisons

The D3D12/SM6 capture inherited the saved Weather settings, with manual exposure from the existing game rule.
The capture helper uses cascaded shadows and its established in-memory Nanite fallback. This evidence covers
the composed Windows editor world and the locked camera comparisons at 640 × 360. Each scene capture settled
for 24 and 192 frames. Live weather, the blendable, SkyLight, ambient cube and direct Sun readings were checked
per view. All 5,545 frozen Content and Import files retained their exact bytes through the D3D12 run.
The Git LFS commit hook changed writable flags for our locked packages. The native before/after hashes still
matched, and all 259 authored files were verified read-only again before the PIE run.

- Living-room day and evening luminance was 0.984 and 0.979 of the web reference. Upper floor and stairs
  were 0.924 and 0.970. Clear, rain and night START sky crops were 0.981, 0.989 and 0.988.
- The #2386 START and patio frame comparisons were 1.019 in daylight, 1.006 on the summer patio and 0.995
  on the Christmas patio. The day rug crop was 0.834.
- The nine #2394 window comparisons passed, with a largest channel error of 8.22 percent.
- Palm leaf sRGB ratios were 1.028 / 1.037 / 1.018. The hedge's red-to-blue and saturation ratios were
  1.084 and 1.031.
- The shaded bridge rails and post passed the #2391 paired 4-percent linear gray normalization. The worst
  deviation at frames 24 and 192 was 5.5 percent. The sunlit top diagnostic was +10.9 / +8.1 / +6.3 percent.
- A 0.675 flash increased whole-frame linear luminance by 0.07464 in rain and 0.19769 at night. The night sky
  crop increased by 0.46450. The overcast sky crop stayed within 0.00058 of its initial value.

[Exposure, camera and weather traces](capture.json), [saved runtime settings](saved-state.json),
[all crop and rail scores](score-saved.json), and [PNG stream receipts](image-streams.json).

| View | Unchanged web reference | Saved Unreal frame |
| --- | --- | --- |
| Living room, day | [Web](https://github.com/solwation/lunden-3d-apartment/blob/af3294596ac7d91b518b07835119f99d1a48cf75/docs/verification/2366/web-living-room-day.jpg) | ![Living room in daylight](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/saved-world/raw/living-room-day-f192.png) |
| Fruktskålen | [Web](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2394/web/fruit-bowl.jpg) | ![Fruit bowl window comparison](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/saved-world/raw/fruit-bowl-f192.png) |
| Basketbollen | [Web](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2394/web/basketball.jpg) | ![Basketball window comparison](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/saved-world/raw/basketball-f192.png) |
| Palm | [Web](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/direct-sun-parity/raw/web-patio-summer.jpg) | ![Palm and patio](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/saved-world/raw/palm-day-f192.png) |
| Hedge | [Web](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/direct-sun-parity/raw/web-patio-lawn.jpg) | ![Hedge and lawn](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/saved-world/raw/hedge-day-f192.png) |
| Rail | [Web](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/direct-sun-parity/raw/web-river-bridge.png) | ![Bridge railing](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/saved-world/raw/bridge-ordinary-f192.png) |
| Christmas patio | [Web](https://github.com/solwation/lunden-3d-apartment/blob/cb7863f0a2d836c8a7045b3a09c793b260e5a46d/docs/verification/2386/web-patio-christmas.jpg) | ![Christmas patio](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/saved-world/raw/patio-christmas-f192.png) |
| START, rain | [Web](https://github.com/solwation/lunden-3d-apartment/blob/af3294596ac7d91b518b07835119f99d1a48cf75/docs/verification/2366/web-start-overcast.jpg) | ![Rain at START](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/saved-world/raw/start-overcast-f192.png) |
| START, night | [Web](https://github.com/solwation/lunden-3d-apartment/blob/af3294596ac7d91b518b07835119f99d1a48cf75/docs/verification/2366/web-start-night.jpg) | ![Night at START](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/saved-world/raw/start-night-f192.png) |

## Play In Editor

`Editor.Python.Lunden.test_lighting` passed in the isolated Windows project with zero warnings. The first
invocation missed the documented untracked copy of the automation script. After staging that script,
the test passed and all 5,545 frozen files and the 259 read-only package checks matched. The browser-source
comparison passed 150 sky, cloud and dusk-lamp values and 24 sun and moon directions. The engine tested
the live diffuse flash envelope at ten clock-age and date combinations. [PIE results](lighting-result.json)
and [source comparison output](check-sun.stdout).

The independent dusk-lamp capture used the ordinary lighting capture script with the original 22:00 shot.
Living-room frame luminance was 1.137 of the web reference. The repository's
`crop-stats.cjs --check-lighting` passed on the saved sky and room views.
[Original crop measurements](locked-crop-stats.json) · [Dusk capture](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/saved-world/raw/living-room-dusk-f024.png).

[Revision-pinned verification](lfs-published-verification.json) confirms all six published LFS assets
match the Windows-native package bytes.

[Unreal export CI for the production revision](https://github.com/solwation/lunden-3d-apartment/actions/runs/46538876170)
passed the versioned Lighting asset gate against the matching measurements.
