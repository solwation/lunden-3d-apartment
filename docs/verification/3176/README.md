# #3176 — the furred outdoor cat looked darker in shade in Unreal

**Cause: the capture, not the coat.** `tests/capture_cat_fur.py` shot the fur picture first, on a freshly made blank level,
and with `--lumen` that first capture comes out before Lumen's scene (surface cache, sky) has settled: the cat's indirect
light, nearly all the light it gets in shade, is too low in it. Shooting fur, plain, fur on the same level
(`--order=fur,plain,fur`) shows it: the first fur shot is a quarter darker with dark blotches, the second fur shot is not.

![first fur shot, plain, fur again (shade, Lumen, +3 EV)](forsta-bilden-mork-unreal.png)

The capture now renders one discarded shot before the pictures it keeps (`--order=` picks the order and repeats). The
material is unchanged. Rerun (Unreal 5.8, Lumen, the tiger zone; web pictures from #2921):

![sun (top) and shade (bottom), web left, Unreal right, both with fur](utekatt-tiger-sol-skugga-web-unreal.png)

Unreal fur, plain and their difference (grey = no change, ×4), shade at +3 EV above, sun below:

![fur, plain, difference](pals-minus-slat-unreal.png)

Luminance of fur minus plain (0–255) in the cat's box as in [#2921](../2921/README.md#sun-and-shade-2026-12-18),
over pixels that changed by more than 1.5:

| Case | plain mean | changed | mean, sd | whole box |
|---|---|---|---|---|
| Web, sun (#2921) | 96.7 | 27.3 % | +13.5, 11.0 | |
| Unreal, sun, after | 112.7 | 28.4 % | +13.4, 13.8 | +3.9 |
| Web, shade (#2921) | 49.9 | 0.3 % | −0.0, 1.9 | |
| Unreal, shade, before (fur shot first) | 53.8 | 49.1 % | −13.6, 11.9 | −6.7 |
| Unreal, shade, after (warm-up shot; fur twice, plain again) | 53.8 | 12.0 % | +7.4, 4.7 | +1.0 |

Repeated shots now agree (the two fur shots differ by nothing measurable, plain against plain changes 0.0 %). In sun the
fur now brightens the flank as much as on the web. In shade it lifts the head and upper chest by about 2 % of the cat's
mean: the sheen sits in the base colour, so the sky light also lifts it a little where the web shows none. This is the
documented deviation in [Unreal version](../../development/unreal.md) (cat coat, #2921), not the darkening this issue
reported. Other differences between the pictures come from the two blank test scenes (the web's blue fill and grey ground
against Unreal's sky and bright ground), not from the coat.
