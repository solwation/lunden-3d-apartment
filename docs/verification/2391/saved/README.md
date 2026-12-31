# Saved Windows railing verification

The shared direct-sun specular factor is 0.50 in the saved Blueprint from
`e9b3bb2ffe6d4447ba4437753b9dd3c35899a03e`. The bridge still uses the export's
`std_ffffff_r55_m45_vc` material with metallic 0.45, roughness 0.55 and 21,672
`COLOR_0` samples. The exported GLB contains 20,880 green and 792 galvanised
vertices. [Export readback](export-rail.json)

All four source rectangles pass ±10% per channel at frames 24 and 192 after
daylight normalisation from a separate neutral material shot (linear RGB
0.04). We applied the same inverse display tone curve and neutral reference
to the sunlit face and shaded faces. The saved production map matched the
0.50 in-memory test and kept the small highlight.

| Rectangle | Red deviation | Green deviation | Blue deviation |
| --- | ---: | ---: | ---: |
| Upper rail, inner face | +3.29% | +5.17% | +0.60% |
| Lower rail, inner face | +2.54% | +4.29% | +2.94% |
| Post | +1.20% | +3.60% | +0.80% |
| Lower rail, sunlit top | +9.49% | +7.47% | +5.59% |

The previous factor of 0.53 gave +10.88% in red on the sunlit face. The
0.47 and 0.44 trials also passed. We selected 0.50, the closest tested
setting that met all 12 individual channel limits in both frames.
[In-memory sweep](specular-sweep.json) · [Saved measurements](rail-score.json)

The regular Unreal Engine 5.8.4 Windows import completed with all 14 zones.
The locked authored assets matched the recorded bytes, and the normal
lighting build and independent check verified 28 stair-light functions.
The 17 offscreen D3D12/SM6 capture pairs passed the existing 25 image gates.
The separate dusk image also passed the full lighting crop check. The
tracked evening-wall difference remains visible at 1.66 times web luminance
in the existing crop. [#2484](https://github.com/solwation/lunden-3d-apartment/issues/2484)
· [Image gates](lighting-regression.json) · [Lighting crops](locked-lighting-crops.json)
· [Canonical import changes](canonical-generated-changes.json)
· [Native verification](native-verification.json)

![The saved Windows bridge image](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2391/saved/raw/bridge-ordinary-f192.png)

![The corresponding neutral daylight reference](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2391/saved/raw/bridge-neutral-f192.png)
