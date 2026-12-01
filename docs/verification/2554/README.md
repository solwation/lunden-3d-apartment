# Windows 0.2.7 release verification

Windows Shipping contains app 0.2.7 and content 9 from
`fdaa81cccc347e4ceff4ba555ba6712db97c6792`. The usual Windows release script
ran Unreal Engine 5.8.4 with the export/import gate enabled. The native
export check verified 9,446 nodes; the import gate verified all 14 zones.
All 5,545 checked import and content files matched the verified Windows
import byte for byte before and after the Shipping build. Shipping archived
5,900 cooked packages. The editor cook, UnrealPak, AutomationTool, release
script and its enclosing Windows run exited with code 0. The archive gate
verified the stock runtime's Epic Games Inc. Authenticode signature and
SHA-256. [Build record](windows-build-info.json) ·
[Candidate export CI](https://github.com/solwation/lunden-3d-apartment/actions/runs/46540155287)

The cook produced two warnings about the same `PCD3D_SM5` material failure.
The compiler exceeded the SM5 literal limit in the neutral tonemap material,
so Unreal selected a fallback for that shader format. The ordinary Windows
configuration and the installed launch smoke used D3D12/SM6. [SM5 follow-up](https://github.com/solwation/lunden-3d-apartment/issues/2555)

The signed test and stable counterpart manifests for 0.2.6 contained the same
payload list, hashes and URLs. Each baseline was installed and verified in a
separate test directory. Both candidate probes used the ordinary Windows
updater logic with a hidden/offscreen process callback and a disposable
profile. The stable probe used launcher 0.2.0 source revision
`41bf1c17d81a1caf556e85e11f82450808cd9c00`. The exact signed launcher
download remains version 0.2.0. Each receipt records the real download and the
two offline process starts. The game applied its own graphics preset on the
exploratory attempt. The completed probes check VSync and the legacy save slot.
[Official launcher release](https://github.com/solwation/lunden-3d-apartment/releases/tag/v0.2.0) ·
[Test installation](windows-test-install.json) · [Stable installation](windows-stable-install.json)

The ordinary saved-map render and PIE measurements were completed separately.
The original images checked for this release are listed with hashes.
The full interactive installed game route has its own acceptance issue.
[Saved-map tests and images](https://github.com/solwation/lunden-3d-apartment/issues/2424#issuecomment-7295497355) ·
[Image hashes](images.sha256) · [Interactive acceptance](https://github.com/solwation/lunden-3d-apartment/issues/2364)

The official promotion gate verified 37 unique payload objects across all
four channels, totaling 1,592,462,654 bytes. The promote job finished at
00:13:42 UTC on 2026-12-01. The four Linux manifest and signature files match
the immediately preceding latest release, `app-v0.3.5`, byte for byte.
All eight files were fetched again by the anonymous latest routes with the
recorded exact hashes. [Promotion](https://github.com/solwation/lunden-3d-apartment/actions/runs/46543096821) ·
[Release](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.7) ·
[Latest manifest hashes](latest-manifests.sha256) · [Native exit codes and channel results](native-and-channel-results.json)
