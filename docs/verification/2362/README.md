# Direct sun on Höje å's near water

The near water uses a dielectric Specular value of 0.20. The value reaches the existing directional light through the generated material on `omgivning/bridges-water`. World time and exposure come from the normal level. The ripple normals, folded diffuse colour, custom sky reflection and bank tint retain their existing inputs. The far continuation keeps its existing water mask and zero water Specular.

## Matched captures

Chromium ran the current production scene at desktop Ultra. Unreal Editor 5.8.4 ran Windows D3D12 Play in Editor with the normal `L_Lunden` map and a temporary camera at the same measured pose. All published pictures are unmodified 1440 × 810 PNGs. The sunny comparison uses June 21, 2026 at 18:00 with clear weather. The original valley and bridge views use the same date at 14:00.

| Northern bank | Original image |
| --- | --- |
| Web | ![Sunlit ripples and the drifting surface in the web scene](web-north-bank.png) |
| Windows, Specular 0 | ![Windows near water before enabling direct specular](windows-north-bank-before.png) |
| Windows, baked Specular 0.20 | ![Windows near water with the restored sun glint](windows-north-bank-after.png) |

[Web valley view](web-river-valley.png) and [Windows valley view](windows-river-valley.png). [Web bridge view](web-river-bridge.png) and [Windows bridge view](windows-river-bridge.png). The [temporary purple material signal](windows-water-visibility-control.png) identifies the near-water pixels in the ordinary Windows viewport. The [web with its direct glint removed](web-north-bank-no-glint.png) comes from an isolated render control with the foam and leaves hidden.

## Measurement

In the north-bank camera the regular Windows water slot was switched among precompiled diagnostic strengths without moving the camera. The game clock held the same wave phase across all strength variants and the sun control. Gamma-encoded Rec. 709 luminance is measured in the same fixed-pixel rectangle. A separate colour signal isolates the Windows water mesh. The web delta comes from disabling only direct water specular with its drift hidden in both frames.

| Strength | Pixels brighter by at least 3/255 | Pixels brighter by at least 10/255 | Peak increase |
| --- | ---: | ---: | ---: |
| Web direct specular | 8,189 | 3,490 | 161.5/255 |
| Windows 0.15 | 30,618 | 19,089 | 132.4/255 |
| Windows 0.20, baked | 32,614 | 21,421 | 133.1/255 |
| Windows 0.25 | 33,867 | 22,911 | 133.4/255 |
| Windows 0.50 | 36,202 | 25,697 | 133.4/255 |

At 0.20 the area is 9.9% smaller than at 0.50. Lowering it further to 0.15 shrinks that area another 6.1%. The Windows reflection stays wider than the web's at all sampled strengths. On the web, water shadow reception breaks up the sun's footprint into smaller bright patches, and the lighter unshadowed area widens when that reception is switched off. Reproducing the shape of the tree shadows on the native water is a separate remaining material task under #2362.

Turning off the Sun's specular alone returned all 69,810 marked pixels in the reflection rectangle to the exact zero-specular RGBs. Restoring the Sun and the stock candidate slot returned the same pixels to the exact baked 0.20 RGBs. No pixel in the 28,600-pixel off-glint water rectangle changed by 3/255 luminance. At the original 14:00 bridge camera the web's bright drifting dots disappeared when surface drift was hidden, while the direct specular control changed luminance by at most 1/255. The foam and drifting leaves belong to the existing habitat follow-up [#2665](https://github.com/solwation/lunden-3d-apartment/issues/2665).

[Calibration data](calibration.json), [Windows camera and material readbacks](windows-capture.json), [Web north-bank camera](web-north-bank-camera.json), [web valley controls](web-valley-pixels.json), [web bridge and bank controls](web-bridge-and-bank-pixels.json) and [PNG dimensions and hashes](pngs.json).

## Verification

- The stock `omgivning` import, a separate cold `import_world.py --check` and the hidden, silent D3D12 PIE test returned 0/0/0. PIE passed 1/1 and saved nine originals across its three cameras and diagnostic variants.
- Official export `2c5c781f3265e419ac0a2aaecb1ad69db0de324663c2320d577d2aedc7f42cba` from `8f711e65` passed the source and artifact gate with 24 files and 10,053 unique nodes. All 295 authored assets passed SHA-256 before and after the Windows chain.
- The scoped reimport's GLB hash and content fingerprint match the verified SiteWorld stamp. The current fishing and surface-swimming geometry, collision definitions and movement inputs follow the same export. The 19 pure web water and drift tests passed. The two water GLBs matched 3,609 near and 54,789 far vertices against the web source.
- The preliminary commandlet showed a simplified terrain sheet covering the river, as in #2298. The images above come from the actual game viewport, which draws the live channel and its assigned material.

The wider #2362 work also covers wood grain on the entrance bench, palm bark and the remaining verified material families. The palm-stem colour difference still needs isolation. Related open issues already cover L1007 floor speckles ([#2487](https://github.com/solwation/lunden-3d-apartment/issues/2487)), glazing ([#2488](https://github.com/solwation/lunden-3d-apartment/issues/2488)), the patio grill ([#2462](https://github.com/solwation/lunden-3d-apartment/issues/2462)) and mirror pixelation ([#2536](https://github.com/solwation/lunden-3d-apartment/issues/2536)).
