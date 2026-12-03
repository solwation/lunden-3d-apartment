# Windows 0.2.10 release verification

Windows Shipping contains app 0.2.10 and content 12 from 583e0ead406b77e4822739b4c8cd34bbcf038f46. The candidate carries
the lifts in Hus L, A, B and C (#2329), the visitable flats L1004 and L1201 (#2601) and the lamps' web strength.

`release.ps1` ran UE 5.8.4 with the import gate passed (9,446 nodes, 14 zones; export from a55216a2 with the same source
hash). Shipping runtime SHA-256 and the Epic Games publisher are in the [build information](windows-build-info.json).

Both channels installed signed 0.2.9 first, then updated to 0.2.10: three changed files (394,345,784 bytes), 20 reused,
two hidden D3D12 starts, zero updater HTTP offline, save migration and rollback kept.
[Test receipt](windows-test-install.json) · [Stable receipt](windows-stable-install.json) ·
[Test signing](https://github.com/solwation/lunden-3d-apartment/actions/runs/46930828762) (first attempt stopped at the
release-list gate during GitHub's 2026-12-02 outage; the rerun passed) ·
[Stable signing](https://github.com/solwation/lunden-3d-apartment/actions/runs/47058830209).

Promotion [run 47059440676](https://github.com/solwation/lunden-3d-apartment/actions/runs/47059440676) passed; `latest`
is app-v0.2.10. The four Linux files equal those of app-v0.2.9 byte for byte. [Hashes](latest-manifests.sha256).
