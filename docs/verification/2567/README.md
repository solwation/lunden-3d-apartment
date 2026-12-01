# Windows 0.2.8 release verification

Windows Shipping contains app 0.2.8 and content 10 from
e3570246e766afb610b0f5cedffa60d0699effd9. Windows already had its daily
release. This candidate follows three separately verified changes after 0.2.7
for bridge railing illumination, the START evening scene, and reflections
across the 257 small detailed facade panes. The local brick refinement is
also present. The unchunked base is part of the compatibility identity
and requires a new app distribution when its content changes.

The Windows release script ran Unreal 5.8.4 with the import gate enabled.
The official export from this same commit contains 9,446 nodes and 14 zones.
Four GLBs differing from the warmed saved import were re-imported before
the independent readback. The complete facade contract and all attributes of
the 2,490 glass triangles were byte-matched to the export used for the saved
image comparison. Unreal cooked 5,906 packages, and archive creation finished
successfully in 3 minutes 9 seconds. The Epic Games Inc. Authenticode identity
and executable SHA-256 passed the archive gate. The release worktree remained
Git-clean. [Build information](windows-build-info.json) ·
[Official export CI](https://github.com/solwation/lunden-3d-apartment/actions/runs/46587898936) ·
[Saved-map result images](https://github.com/solwation/lunden-3d-apartment/issues/2455#issuecomment-7302552962).

The cooker repeated the existing SM5 neutral-tonemap fallback. The material
exceeded the compiler's 4,096-literal limit at 5,688; the installed probes
use D3D12/SM6. [SM5 issue and this cook receipt](https://github.com/solwation/lunden-3d-apartment/issues/2555#issuecomment-7303064666).

Each Windows channel installed its authenticated 0.2.7 baseline before applying
0.2.8 from the signed candidate tag. The probes use the ordinary Windows updater
from launcher 0.2.0 source and the actual Shipping executable in separate profiles.
Both channels downloaded exactly three changed archive files, totaling
388,482,751 bytes per channel. Each reused 20 files and completed two
hidden D3D12 starts with zero updater HTTP during offline startup.
The process starts exercised pending confirmation, the offline restart, the
previous installation, the VSync setting, and migration and retention of
the legacy save fixture. Interactive installation and gameplay acceptance
continues in [#2364](https://github.com/solwation/lunden-3d-apartment/issues/2364).
[Test receipt](windows-test-install.json) ·
[Stable receipt](windows-stable-install.json).

The official pre-promotion job downloaded and verified 37 unique payload
objects across all four channels, totaling 1,592,711,291 bytes. The promote job
finished at 2026-12-01T06:46:06Z and app-v0.2.8 became GitHub latest.
The four Linux manifest and signature files match app-v0.2.7 byte for byte.
All eight files were fetched via the latest aliases and byte-checked.
[Official promotion](https://github.com/solwation/lunden-3d-apartment/actions/runs/46592717038) · [Image hashes](images.sha256).
[Release](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.8) ·
[Channel and promotion checks](native-and-channel-results.json) ·
[All latest manifest hashes](latest-manifests.sha256).
