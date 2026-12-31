# Signed Windows 0.2.3 and Linux 0.3.2 releases (#2523)

## Windows 0.2.3

Epic Unreal 5.8.4 built content 5 from source `81da728318d0be5ae13569da7fa380095d753915`. The complete import matched all 11 zones. BuildCookRun exited 0 in 91.73 s. Zen transiently dropped a connection between cook and stage. The build recovered through the normal retry, wrote its IoStore outputs and passed the release checks. The archive uses the inventory-pinned Epic Shipping runtime.

The test channel's signature and 24 CDN objects totaling 690,270,022 bytes were verified. The signed 0.2.0 launcher independently read the candidate and planned the same three updated files. The isolated Windows UpdateStore run upgraded a baseline copied from the previous Windows archive with matching hashes for all 23 files. It downloaded three changed files totaling 387,656,040 bytes and reused 20. Its test save marker was preserved.

The installed Shipping runtime ran with D3D12 for 45.44 seconds, created an isolated Saved directory, loaded five inspected staged DLLs and reported no top-level handle. The updater confirmed the candidate and preserved 0.2.2 for rollback. This was a startup check. The interaction and minimap gameplay evidence is from the source revision's editor checks.

Stable and test manifests were verified from the public latest endpoint at 10:34:39 UTC. The Linux 0.3.1 manifests and signatures were carried byte for byte. The Windows launcher remains 0.2.0.

[Release](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.3) · [Test signature](https://github.com/solwation/lunden-3d-apartment/actions/runs/46251259183) · [Stable signature](https://github.com/solwation/lunden-3d-apartment/actions/runs/46252667221) · [Promotion](https://github.com/solwation/lunden-3d-apartment/actions/runs/46252851981)

## Linux 0.3.2

The complete native synchronization passed all 14 steps on the same source revision. BuildCookRun exited 0 after 891.11 seconds. The post-build wrapper looked for archive/Linux, while Unreal omitted the platform subdirectory because the output path already contained a component named linux. All 16 archived files were verified byte for byte against staging, including the inventory-pinned Epic Shipping executable. The verified candidate was placed at the expected layout with unchanged payload bytes. The build command now explicitly requests archive/Linux.

The three changed IoStore and pak files total 482,186,045 bytes. The 0.3.2 installation reuses 11 of 14 paths and retains the verified 0.3.1 rollback tree. The official 0.3.0 launcher first applied the signed candidate using artifacts retrieved from its draft. A second update applied the published test manifest to a clean 0.3.1 installation with the production updater. The CDN returned HTTP 200 for all three changed files, totaling 482,186,045 bytes. The updater verified the complete installed tree against the signed 0.3.2 manifest.

The installed 0.3.2 Shipping client reached the Swedish start menu at 640×360 and exited with code 0 after a window-close event. The offline launch used the production updater's installed-game path, including signature, tree, mode and per-file hash checks. A private Xvfb display, Vulkan llvmpipe, SM5 and an explicit CPU-device option supplied graphics for the smoke. A separate network namespace had no active network interface. The test preserved the save marker and verified 0.3.1 remained available for rollback. This is a software-rendered startup smoke. The feature-specific interaction images and gameplay checks referenced above are from Windows editor runs on the same source. A first offline attempt rolled the isolated installation back after the game returned 1. The repeat with an explicit window-close event exited 0.

![Installed Linux 0.3.2 start menu without network access](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2523/linux-offline-start.png)

A separate mouse-input check opened Kontroller from the installed Shipping start menu and showed the movement, view, use and pause bindings. The client then exited normally.

![Controls opened from the installed Linux 0.3.2 start menu](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2523/linux-packaged-controls.png)

[Linux release](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.3.2) · [Stable signing](https://github.com/solwation/lunden-3d-apartment/actions/runs/46266874393) · [Four-channel publication check](https://github.com/solwation/lunden-3d-apartment/actions/runs/46267221424)
