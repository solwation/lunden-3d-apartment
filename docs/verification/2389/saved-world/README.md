# Patio palm after the shared Unreal lighting change (#2389)

The saved Windows 5.8.4 D3D12 result from #2424 was reused byte for byte. It was captured from the patio
at 14:00 on June 21 in clear weather. The original leaf rectangle and green-pixel selection give
Unreal-to-web sRGB ratios of 1.028 / 1.037 / 1.018. All three are within ten percent.
[Measurement and image provenance](acceptance.json) · [identical web reference](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2424/direct-sun-parity/raw/web-patio-summer.jpg).

The patio palm's leaf primitive carries 23,040 `COLOR_0` entries with 535 distinct tuples in the matching
glTF export. A native readback opened the actual saved map and found its leaf mesh still bound to
`std_ffffff_r68_m0_vc_ds`, parented to `M_LundenGltfVertexColor`. Base color is white, roughness is 0.68,
metalness is zero and specular retains its original value of 1. The source's two-sided flag stays enabled.
The imported indoor sill leaves also use that vertex-color master. The three fern palette colors are
present in their exported mesh. Both bindings lack a dependency on the outdoor foliage season collection.
[Export evidence](export-parts.json) · [native bindings](saved-potted-materials.json).

The Windows `test_vegetation` passed with 507 trees, 9 hedges and 4,163 foliage instances. The sole warning
was an engine HTTP connectivity probe timeout. Both native runs kept all 5,545 frozen Content and Import
files byte-exact.

![Full saved Unreal patio frame](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2389/saved-world/palm-day.png)
