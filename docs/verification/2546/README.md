# Windows 0.2.6 release verification

The Windows Shipping build contains app 0.2.6 and content 8 from revision
`da7e23fea02c9fee21168635c1b1b40dd7095222`. Unreal Engine 5.8.4 cooked and archived the
package on Windows. The import gate covered 14 zones, and the archive check verified
the stock Shipping executable's hash and Epic Games Authenticode signature.
[Build record](windows-build-info.json) ·
[Unreal export](https://github.com/solwation/lunden-3d-apartment/actions/runs/46492508826) ·
[Build script tests](https://github.com/solwation/lunden-3d-apartment/actions/runs/46492508836)

The signed test manifest was fetched anonymously from the versioned release. Its
signature and all 24 referenced download objects passed verification. The signed
0.2.0 launcher also read the same manifest in a Windows dry run.
[Test signature workflow](https://github.com/solwation/lunden-3d-apartment/actions/runs/46492980573) ·
[Versioned release](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.6)

An isolated Windows 11 installation on the RTX 3080 used the 0.2.0 launcher's updater code
to install the previous signed test release, then update from 0.2.5/7 to 0.2.6/8.
The updater downloaded five changed files (391,739,163 bytes) and reused 18. The first
hidden D3D12 start confirmed the installation, and the second started the confirmed
version. Both processes ran for 25 seconds with updater HTTP disabled. The previous
installation was retained and the save-directory marker was byte-identical.
[Installed test result](windows-test-install.json)

The packaged gameplay had already been verified in the Windows editor. Those issue comments
include the centre aiming dot in two viewport sizes and the fuse-box power cut and
repair. The complete interactive release route is tracked in a separate issue.
[Aiming dot](https://github.com/solwation/lunden-3d-apartment/issues/2537#issuecomment-7284755077) ·
[Fuse box](https://github.com/solwation/lunden-3d-apartment/issues/2531#issuecomment-7288588691) ·
[Interactive acceptance](https://github.com/solwation/lunden-3d-apartment/issues/2364)
