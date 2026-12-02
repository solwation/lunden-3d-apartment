# Stone frame around the Windows screen (#2585, #2555)

OLW-B-W11, Windows 11 Pro, UE 5.8.4 CL 58902052, 2026-12-02. Every client ran on its own private Win32 desktop
with `-NoSound`; every run listed here but one closed with native exit 0 (the first D3D11 run of 0.2.8 hung while
closing and ended by itself).

**Cause.** `M_LundenNeutralTonemap` had no valid `PCD3D_SM5` variant (FXC X4600, 5,688 literals against 4,096), so a
client that runs D3D11/SM5 drew the engine's default post-process material: the stone frame and a dark tone curve.
The same signed 0.2.8 (content 10) shows the frame with `-dx11` and no frame with `-dx12` on the same PC
(`before/entrance-d3d11.png`, `before/entrance-d3d12.png`).

**Fix.** The patio glass AO tables are read from the float32 texture `T_PatioAOData` instead of shader arrays. The
rebuilt Lighting group is committed with the code. `build_lighting.py --check` passed in a separate process.

**Shipping cook.** `release.ps1` from `d04a1937`: 5,912 packages, 0 errors and 0 warnings, no X4600 line; the
tonemap compiled for both `PCD3D_SM6` and `PCD3D_SM5`.

**Images.** `entrance-*`, `downstairs-*` are the local Shipping archive (graphics level 2, `level0` = level 0), whole
client windows including the window frame. The frame is gone with D3D11 in both levels, outdoors, indoors and in
every new start. Outdoor D3D11 and D3D12 look alike.

**Signed client.** `signed-*` are the 0.2.9/11 test-channel installation from the signed manifest (#2587), updated from
the signed 0.2.8 install. Three starts (entrance D3D11, hall level 0 D3D11, entrance D3D12) closed with native exit 0.
No frame in any image. D3D11 and D3D12 look alike at the entrance.

**Not verified.** Intel UHD 630 on OLW-WIN10 cannot be reached from here.
Separate findings, all present without this change or only in the D3D11 fallback: #2590, #2591, #2592.
