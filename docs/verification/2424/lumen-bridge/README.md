# Lumen and the river bridge railing

Two independent stock Unreal Editor 5.8 Windows D3D12/SM6 commandlet runs captured the locked river bridge camera offscreen at 640 × 360. Both used the same isolated production map at `ea071ffcc6458f2d77b6500f7547918eb6075144` and the same verified 14-zone export at `3ad6a9999c2cb59b653d6b54fdc367fea07f1cb1`. Both runs returned native and runner exit code 0. The inventory still matched all 5,559 expected files byte for byte, including the 259 protected authored packages.

The daytime bridge uses the [same scoped trial and live Three.js reference](../direct-sun-parity/README.md). Camera, exposure, sun direction and 20 lux, source diffuse on the railing, and 2.333333 lux source fill were held across matched shots. The fill has zero specular and zero indirect intensity. Ambient cubemap blend, SkyLight intensity, and the window daylight post-process blend were zero throughout these bridge trials. The four existing [railing masks](../../2391/crops.json) used their paired neutral gray railing material and the [same linear normalization](../../2391/normalise.py). The gate is ±10% for every normalized channel across the three shaded faces. The fourth mask covers the sunlit top of the lower rail and is recorded separately.

## Capture history

Each column is a snapshot of one persistent SceneCapture view as its frame history accumulates. Each paired neutral shot was rendered with the same options and frame counts. The rows report the largest absolute normalized RGB channel deviation on the three shaded faces.

| Render settings | Sun specular scale | Frame 4 | Frame 24 | Frame 96 | Frame 192 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lumen GI and reflections | 1 | — | 24.8% | 38.4% | 38.3% |
| Lumen GI and reflections, repeat | 1 | — | 24.8% | 38.3% | 38.3% |
| Lumen GI and reflections | 0.53 | — | 8.0% | 29.7% | 29.6% |
| Both disabled | 1 | 24.8% | 24.8% | — | — |
| Both disabled | 0.53 | 8.0% | 8.0% | — | — |

At scale 0.53 with both Lumen features on, the mean whole-frame change per RGB8 channel was 3.8253 from frame 24 to 96 and 0.3381 from frame 96 to 192. With both off it was 0.01422 from frame 4 to 24. The short 24-frame match is sensitive to the amount of Lumen history accumulated.

## Separate GI and reflection settings

The second run set both post-process method overrides explicitly at blend weight 1. In this run the Lumen GI shots already differed at frame 24. The reason that the first 24 frames differed across commandlet runs is unverified. The later samples show the same shaded railing deviation.

| Diffuse GI method | Reflection method | Frame 24, scale 1 | Final frame, scale 1 | Frame 24, scale 0.53 | Final frame, scale 0.53 |
| --- | --- | ---: | ---: | ---: | ---: |
| Lumen | Lumen | 41.2% | 40.2% | 29.6% | 29.6% |
| Lumen | None | 38.2% | 38.4% | 29.6% | 29.8% |
| None | Lumen | 24.8% | 24.8% | 8.0% | 8.0% |
| None | None | 24.8% | 24.8% | 8.0% | 8.0% |

Final frame is 192 when either method is set to Lumen, and 24 when both are None. At scale 0.53 the final images with GI differed from the no-Lumen control by 4.6673 and 4.6671 mean RGB8 units per channel with and without Lumen reflections selected. With only the Lumen reflection method selected the mean was 0.00156 and each of the four railing masks was pixel-identical to the control. This comparison observes the selected reflection method under this software run (`r.RayTracing=0`). It does not show that an independent Lumen reflection pass ran or establish behavior with hardware ray tracing.

Lumen diffuse GI reproduces the remaining bridge discrepancy in this trial. The trial also leaves the living room and exterior darker than the reference because it disables the ordinary ambient and window contributions. The global lighting and environment reflection work in #2424 and the railing appearance in #2391 are still open. No authored assets or production defaults changed.

The paired means, normalized values, camera and light readbacks, renderer method settings and selected original image streams are in this directory. The image stream receipts record the verified removal of bytes following PNG IEND, with identical decoded RGBA.
