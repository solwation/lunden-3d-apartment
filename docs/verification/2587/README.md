# Windows 0.2.9 release verification

Windows Shipping contains app 0.2.9 and content 11 from b971551f81f59586806c045ac5a57eb60773f0cd. The candidate carries
the stone-frame fix (#2585), autumn leaves (#2457), glass translucency (#2459), the hedge (#2461) and windowed
resolutions (#2583).

`release.ps1` ran UE 5.8.4 with the import gate passed (9,446 nodes, 14 zones): 0 errors, 0 warnings, no X4600 line.
The Epic Authenticode identity and executable SHA-256 passed. [Build information](windows-build-info.json) ·
[Export CI on the candidate](https://github.com/solwation/lunden-3d-apartment/actions?query=workflow%3A%22Unreal+export%22)

Both channels installed signed 0.2.8 first, then updated to 0.2.9: three changed files (388,554,123 bytes), 20 reused,
two hidden D3D12 starts, zero updater HTTP offline, save migration and rollback kept.
[Test receipt](windows-test-install.json) · [Stable receipt](windows-stable-install.json) ·
[Test signing](https://github.com/solwation/lunden-3d-apartment/actions/runs/46873486025) ·
[Stable signing](https://github.com/solwation/lunden-3d-apartment/actions/runs/46874840200).

Promotion [run 46875507618](https://github.com/solwation/lunden-3d-apartment/actions/runs/46875507618): the first attempt
stopped on HTTP 403 for the release metadata, before any change; the second passed. All eight latest files match
byte for byte; the four Linux files equal those of app-v0.2.8. [Hashes](latest-manifests.sha256).
