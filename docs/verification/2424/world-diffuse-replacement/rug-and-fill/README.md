# Rug luminance and shared diffuse lighting

This follow-up to the [world diffuse comparison](../README.md) measured the rug and the existing exterior gates in one Windows UE5.8 D3D12/SM6 capture run. The same 14-zone map at `ea071ffcc6458f2d77b6500f7547918eb6075144` and export `3ad6a9999c2cb59b653d6b54fdc367fea07f1cb1` were used. There were 53 persistent-view shots, with snapshots at frames 24 and 192. All 106 images rendered, the editor and runner exited 0, and all 5,559 expected files including the 259 authored read-only packages stayed byte-identical.

The candidate modes all use a zero native ambient cube, zero SkyLight, diffuse-only cubemap replacement, and None for both Lumen methods. The ordinary window pass remains enabled. One comparison adds the actual source directional fill with no shadows and no specular, indirect or volumetric contribution. With the directly measured 20/3 lux conversion, the source fill was 2.333333 lux for the clear 14:00 shots, 0.690275 lux for the 22:00 shot, and zero on the astronomical night shot. The other comparison multiplies the diffuse-only cubemap contribution by 1.12. This is a declared **guess**, tested as a global brightness adjustment after the rug reached .734 of the web luminance. The original cube still contributes zero specular in that variant. A third comparison combines both changes.

Base views use the original Sun specular scale. In the separate bridge pairs all four candidate configurations use the [measured .53 direct Sun scale](../../direct-sun-parity/README.md) with the same [locked ordinary/neutral comparison](../railing/README.md). The neutral instance and temporary light are restored after each shot.

| Result at frame 192 | Diffuse, GI off | Source fill | Diffuse gain 1.12, guess | Both |
| --- | ---: | ---: | ---: | ---: |
| Rug linear luminance ÷ web | .734 | **.818** | **.834** | **.900** |
| Living room, day | .909 | .970 | .984 | 1.039 |
| Living room, evening | .936 | .976 | .979 | 1.020 |
| START, clear sky | .977 | .981 | .981 | .985 |
| START, clear night sky | .988 | .988 | .988 | .988 |
| Patio, summer | .952 | .963 | 1.016 | 1.027 |
| Patio, Christmas | .940 | .953 | 1.003 | 1.016 |
| Palm RGB ÷ web | .990/.998/.967 | 1.002/1.009/.983 | 1.046/1.046/1.039 | 1.056/1.055/1.054 |
| Hedge R/B and saturation ÷ web | .934/.975 | .913/.967 | .912/.967 | .893/.960 |
| Bridge shaded, worst normalized channel | 9.1% | **5.7%** | **5.5%** | **5.9%** |
| Bridge sunlit mask, largest normalized channel | 12.5% | 10.7% | 10.9% | 10.3% |

The three modified candidates meet the rug, palm, hedge and shaded rail measures in these trials. The sunlit mask is reported separately from the shaded gate. The earlier controlled window crops and weather flash still need comparison under the candidate regime and the combined .53 Sun setting needs to be drawn on the other daytime views. #2424 remains open and no project settings or authored assets changed.

[Whole-scene measurements and references](score.json), [paired rail results](rail-score.json), [actual directional light state](fill-readbacks.json), [railing pair readbacks](normalization-readbacks.json), and [PNG stream receipts](image-streams.json) are included. Images are selected original complete decoded frames.
