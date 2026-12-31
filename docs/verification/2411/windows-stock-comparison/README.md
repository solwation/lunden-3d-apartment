# Windows comparison of the hedge and entrance sign

Windows Unreal 5.8.4 used D3D12 SM6 with conventional shadows, FXAA, Lumen
off and separate translucency enabled. The run returned exit 0. It read the
effective hedge and sign material bindings in the loaded world, saved no
packages, and left all authored and generated package hashes unchanged.
[Capture metadata](capture.json) records the exact settings, cameras and
source `3fc9908e`. The scene uses the verified ten-zone export from `000568fc`.

The measurement kept the June 21, 14:00 clear-weather cameras and the
[original crop contract](../measurement-contract.json). Values are ratios
to the corresponding web image.

| Object and metric | Windows/web | Acceptance |
| --- | ---: | --- |
| Patio hedge R/B | 0.548 | Outside 0.85–1.15 |
| Patio hedge saturation | 0.711 | Outside 0.85–1.15 |
| Entrance A sign luminance | 1.215 | Within 0.80–1.25 |

The full patio view shows the hedge's original bright green form and dark
front detail. The sign remains visible in context at Entrance A. The hedge
colour mismatch remains in this second platform profile. The comparison used
the stock material chains and the issue remains open.
[Crop statistics](crop-stats.json) and [scored results](score.json) record
the unchanged gates and hashes.

![Windows Unreal hedge from the patio](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2411/windows-stock-comparison/unreal-patio-lawn.png)

![Windows Unreal sign at Entrance A](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2411/windows-stock-comparison/unreal-entrance-a.png)
