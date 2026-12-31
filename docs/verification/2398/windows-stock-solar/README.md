# Windows verification of low winter sunlight

Unreal Engine 5.8.4 rendered both locked patio views from source `3fc9908e`
using the validated ten-zone export from `000568fc`. The standard
`capture_lighting.py` ran offscreen on Windows with D3D12 SM6 and returned exit 0. All
authored and generated package hashes matched before and after the run.
[Capture metadata](capture.json) records the camera, 640 × 360 resolution,
clear weather, lamps off and 14:00 on both dates.

| Date | Brick R/B relative to the web | Frame R/B relative to the web |
| --- | ---: | ---: |
| 24 December | 0.862, outside the 0.90–1.10 band | 1.029, in band |
| 21 June | 0.911, in band | 0.975, in band |

The [locked rectangles and reference originals](../linux-split/locked-solar-contract.json)
were reused. [Crop statistics](crop-stats.json) and [result and hashes](result.json)
record all four comparisons. The lower winter R/B remains reproducible in
Unreal. Both images show the same brick pier and window jambs, and the
winter scene shows the expected seasonal change.

This is a stock Windows capture. The earlier Linux material isolation used a
different render profile. The new Windows baseline leaves the normal, colour,
roughness and compositing contributions to be isolated. The current change
records evidence and #2398 stays open.

![Windows Unreal patio on 24 December](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2398/windows-stock-solar/unreal-patio-christmas.png)

![Windows Unreal patio on 21 June](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2398/windows-stock-solar/unreal-patio-summer.png)
