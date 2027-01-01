# Installed Windows update and restart (#2364)

The signed Windows test channel updated a separate installation from 0.2.2 / content 4 to 0.2.3 / content 5 on a Dell Precision 3551 with a Quadro P620. The candidate's cooked source is `81da728318d0be5ae13569da7fa380095d753915`. The installed tree was checked using the updater's production manifest, Authenticode and file-verification code.

| Check | Result |
| --- | --- |
| Baseline 0.2.2 installation | 615,614,126 bytes fetched |
| 0.2.2 to 0.2.3 | `Lunden-Windows.pak`, `Lunden-Windows.ucas`, and `Lunden-Windows.utoc` fetched, totaling 387,656,040 bytes |
| Unchanged files | 20 files, totaling 228,836,510 bytes |
| First installed start | Shipping ran offscreen for 30 seconds with D3D12. The launch confirmed the pending update. |
| Second installed start | Shipping ran offscreen for another 30 seconds from the confirmed installation. |
| Saved data | The isolated save marker was unchanged. 0.2.2 remained available for rollback. |

Both starts used the updater's installed-game path with update networking disabled and separate saved data. The test host stayed connected. SHA-256 of the save marker before and after was `be22a60491d0ff42fe20926997e786da868e379955f4cb37af669733040ab254`. Navigation, the map, settings and sound in a continuous installed play session remain to be verified.

[Candidate verification](../2523/README.md) · [Windows 0.2.3 release](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.3)

## Published web artifact

The published version was `a947580cc40309310c0d3d017bf04bdccaaa4b80`, with content
id `9d4583426251`. The live entry point, bootstrap script and web manifest returned
HTTP 200. Requests for the Unreal project and the example Windows `.ucas` path
returned HTTP 404.

The exact Pages deployment archive contained 810 files. Its complete inventory
contained zero Unreal or tool paths, packaged application binaries, or Git LFS
pointers. [Deployment run](https://github.com/solwation/lunden-3d-apartment/actions/runs/46259928620) · [Archive](https://github.com/solwation/lunden-3d-apartment/actions/runs/46259928620/artifacts/15309274853)

### Browser startup

Headless Chromium 145.0.7632.6 rendered the published app with software WebGL
and logged no page exceptions in either profile. The probes disabled cloud
sync and used the lazy test profile at quality 0, with fresh browser storage.

- Desktop at 1100 × 700, no touch input. The welcome screen offered “Mus & tangentbord”. [Screenshot](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2364/pages-desktop.png)
- iPhone 13 emulation in Chromium at 844 × 390, one touch point. The iOS home-screen prompt opened and its close button returned to the welcome screen with “Börja”. [Prompt](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2364/pages-mobile-install.png) · [Welcome screen](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2364/pages-mobile.png)

Browser coverage here comprises startup and the first-run controls. A physical
mobile device and Safari were outside this probe.
