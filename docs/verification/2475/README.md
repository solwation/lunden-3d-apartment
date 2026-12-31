# Static Unreal season capture (#2475)

Reproduced the Linux Chaos assertion in Windows Unreal 5.8.4 CL 58902052,
D3D12 SM6 on an NVIDIA GeForce RTX 3080. The test loaded all 16 levels of
L_Lunden and used the existing season capture with one in-memory change to
the setup. It rebuilt the 38 Nanite-enabled mesh assets attached to seasonal
actors using the same editor API as the lighting capture, then captured June,
December and June again. Each shot was 640 × 360.

| Capture implementation | Actor collision flags changed per date | Process exit | Chaos assertion |
| --- | --- | --- | --- |
| Baseline at 097eacc1 | 184, 219, 219 | 1 | PhysicsSolverBase.cpp line 510 |
| Static visual update | 0, 0, 0 | 0 | None |

The scene reported the same 219 seasonal actors, tree visibility and hidden
furniture for each date in both runs. Mean absolute RGB code-value differences
in the matched frames were 0.037, 0.020 and 0.056 on the 0–255 scale. The
unmodified scenario in the standard season capture also passed after the
change, including its new collision assertion. The version-controlled
Unreal assets were unchanged. The before/after engine reproduction was on
Windows.

![Summer capture after the fix](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2475/unreal-living-room-summer.png)

![Christmas capture after the fix](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2475/unreal-living-room-christmas.png)
