# Lumen screen-probe traces on the river bridge

This third offscreen stock Unreal Editor 5.8 Windows D3D12 run repeated the [bridge GI comparison](../README.md) with Lumen reflection method set to None throughout. The GI test enabled or disabled `r.Lumen.ScreenProbeGather.ScreenTraces` at each shot, checked the actual value at capture, then restored it. Camera, light, exposure, scoped bridge materials and neutral gray pairs matched. The reference and four crop masks are the same as in the other two runs. Both native and runner exits were 0. All 5,559 expected files and the 259 protected authored packages still matched.

| GI mode | Scale 1, frame 24 | Scale 1, final | Scale 0.53, frame 24 | Scale 0.53, final |
| --- | ---: | ---: | ---: | ---: |
| Lumen, screen probes trace the screen | 43.4% | 37.4% | 29.5% | 29.6% |
| Lumen, screen trace option disabled | 38.5% | 38.3% | 29.6% | 29.6% |
| No GI | 24.8% | 24.8% | 8.0% | 8.0% |

Final frame is 192 with GI and 24 without GI. Values are the worst normalized channel deviations over the three shaded railing masks. Disabling the screen trace option leaves the late bridge discrepancy in this configuration. No production settings or authored assets changed.
