# Parked-car trim in Unreal (#2494)

The export correction landed in `3216c92e`. The current `omgivning.glb` still binds the same packed 9×1 map to all 45 outdoor parked-car trim instances. Its GLB bytes match the source export from `2cde1d77` at verified source key `b21f885e`. The 10 distinct trim UV accessors retain the earlier vertex sets and use the exact nine texel centres. The packed channels reproduce the factory bytes, use nearest sampling and clamp. The 45 paint and 45 glass controls retain their original scalar roughness and metallic factors and have no packed trim map. The 23 garage cars keep their separate trim material, and the packed trim is absent from the house zone. The original source proof remains in [export.json](export.json). [Current export audit](current-export.json)

## Windows game view and binding

Unreal Editor 5.8.4 reopened the official import on Windows using the normal importer in check mode for `omgivning`. The importer automatically includes the two river-duck asset zones, whose saved content fingerprints also matched. The frozen import from #2362 supplied the three checked generated zones and the two river master packages required by the cold check. Their export hashes match the official import used for this probe. All 295 authored and 6,681 generated files were verified before and after the Windows probes.

The stock test uses the composed `L_Lunden` map and a clean synthetic profile with Hög and Virtual Shadow Maps. The camera looks at compact_2 from the street side at 14:00 on June 21 in a normal D3D12 game viewport. The live trim material and the mesh slot agree. Both the effective getter and the saved instance bind the exact same linear `Texture2D`, with nearest filtering, no mips and clamp on both axes. Both factors are 1 and both material outputs match the stock glTF master. The selected mesh retains all nine source UV bins (maximum error `2.65e-8`), including all 324 chrome instances. On the same stock map the car uses the original paint and glass instances, and the garage trim retains its own instance. [Native binding and camera](windows-capture.json)

[Original stock game view](parked-street-stock.png)

## Renderer check

The first, low rear angle ran in the same game and captured valid Roughness and Metallic buffers. The preregistered masks sampled the real foreground foliage and the four medians were 246 roughness and 0 metallic in sRGB display bytes. The paired normal renders before and after that diagnostic agreed within 2 byte levels at the 95th percentile of the 581 target samples. The chrome result is verified by its saved binding, source texel and UVs. The original rear-angle chrome mask remains occluded by foliage even with an in-memory paint-only hide, so the isolated matching value clusters are diagnostic only. [Rear-angle measurements](rear-buffer-attempt.json)

For the street-side camera, the preselected ray groups use the car triangles and an additional 20 cm margin around the exported foliage bounds. This leaves 230 plastic, 63 rim and 57 tyre pixels. Both native buffer views agree with all three source groups after applying one sRGB-to-linear inverse. The largest linear error is 0.00707 against the preregistered 0.075 limit.

| Material | Source R/M bytes | Roughness PNG | Metallic PNG |
| --- | ---: | ---: | ---: |
| Black plastic | 184 / 0 | 220 | 0 |
| Rim | 107 / 191 | 172 | 224 |
| Tyre | 242 / 0 | 249 | 0 |

The street-side view keeps the paint, glass and trim visible in every frame. Its restored lit capture agrees within one byte for 95% of the 350 samples. The native Automation test passed with four original 640×360 PNGs and one incidental engine HTTP timeout warning. The camera, all mask coordinates, individual channel errors and original-image hashes are included. [Roughness original](parked-street-roughness.png), [metallic original](parked-street-metallic.png), [restored lit original](parked-street-restored.png), [camera and masks](street-camera.json), [pixel measurements](street-buffer.json), [test receipt](verification.json)

The implementation and native verification were accepted after the [published issue receipt](https://github.com/solwation/lunden-3d-apartment/issues/2494#issuecomment-7424320398) with the four original renders pinned to the evidence revision.
