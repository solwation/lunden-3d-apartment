# Verification for #2461: continuous hedge clump pattern in Unreal

Linux Unreal Engine 5.8.4 verification captures (`SF_VULKAN_SM5`, software Vulkan `lavapipe`, `linux-low.ini`) of the locked `#2445` `patio-snowman` camera (`1440x810`, 14:00 clear, `snow=0`, lamps off) for 2026-01-15 and 2026-06-21, after replacing the mirrored 0.96 m two-tile hedge bake with the continuous source Worley field in `Generated/HedgeMaterials`.

- `unreal-patio-january.png` / `unreal-patio-june.png`: full 1440×810 renders.
- `hedge-crop-compare-3way-january.png` / `hedge-crop-compare-3way-june.png`: 3-way strips (Web `#2445` top, old Unreal `#2445` middle, new Unreal `#2461` bottom).
- `hedge-metrics.json`: luminance cross-correlation vs `#2445` web (+0.4077 -> +0.9393 Jan; +0.4163 -> +0.8964 Jun) and horizontal autocorrelation lags.

Limitation: captured on Linux software Vulkan (`linux-low.ini`: `r.ShadowQuality=0`, `r.ReflectionMethod=0`, `lumen=False`, static editor viewport without runtime PIE parasol fold `#2403`), not Windows DX12/SM6/Lumen.
