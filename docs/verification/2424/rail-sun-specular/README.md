# Bridge railing and direct sun specular

The locked river-bridge camera was captured at 640×360 on June 21 at 14:00 in Chromium and stock Windows D3D12 UnrealEditor-Cmd. The [capture metadata](capture.json) records the position, FOV, 56.387° sun elevation and 20 lux. The read-only scratch map was composed from the 14-zone export at 3ad6a999 for production map revision ea071ffc. The stock [web](raw/web-river-bridge.png) and [Unreal](raw/bridge-stock.png) images show the original difference.

The two experiment variants use the saved source-diffuse material on one real railing slot and a 2.333333 lux source fill with zero specular. Legacy sky diffuse and the window daylight blend were removed temporarily for those captures. The only configured difference between the two variants is the direct Sun component’s specular scale. Its intensity and direction match. Unreal’s native setter updates the light without running the sky Blueprint construction script. An attempted editor-property write ran the script and shifted the Sun, which the camera and sun gate rejected before the measured series.

Each Unreal variant has its own neutral 0.04 linear reference on the same railing. The paired score uses the existing [#2391 normalizer](../../2391/normalise.py) and its locked masks. The [web reference](raw/web-river-bridge-neutral.png) is shared.

| Windows capture | Direct sun specular scale | Worst channel on the three shaded faces | Worst channel on the sunlit top |
| --- | ---: | ---: | ---: |
| [Source diffuse and fill](raw/bridge-nogloss.png), [neutral](raw/bridge-neutral.png) | 1 | +24.8% | +35.1% |
| [Source diffuse and fill](raw/bridge-sunspec.png), [neutral](raw/bridge-neutralnospec.png) | 0 | −9.1% | −13.4% |
| [Repeat](raw/bridge-sunspec_repeat.png), [neutral](raw/bridge-neutralnospec_repeat.png) | 0 | −9.1% | −13.4% |

The ±10% shaded-face rows pass twice at scale 0. The sunlit top still exceeds 10%. The whole frame also shows much darker foliage around the bridge, particularly at the near left and upper right. The trial restored the stock scene and kept the global source-ambient policy disabled. The full-frame mean differences were 0.058 RGB8 per channel between repeated variant captures, 0.034 between repeated neutral references and 0.196 between the first and [restored stock](raw/bridge-restore.png). The [readbacks](readbacks.json), [raw measurements](range-means.txt), [paired scores](score.json) and [disk guard](postflight.json) cover the transient settings, restored slot arrays and 5,559 exact files, including 259 authored packages.

A separate [causal series](sun-causal-controls.json) turned off the stock Sun's specular alone on both ordinary lighting and the source-fill trial. With the source fill active and the Sun intensity temporarily set to zero, the largest shaded-face error was −59.5% using the source-fill neutral denominator. The test keeps [#2391](https://github.com/solwation/lunden-3d-apartment/issues/2391) and [#2424](https://github.com/solwation/lunden-3d-apartment/issues/2424) open while the direct specular response and the wider scene are being verified.
