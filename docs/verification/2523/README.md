# Windows 0.2.3

Epic Unreal 5.8.4 built content 5 from source `81da728318d0be5ae13569da7fa380095d753915`. The complete import matched all 11 zones. BuildCookRun exited 0 in 91.73 s. Zen transiently dropped a connection between cook and stage. The build recovered through the normal retry, wrote its IoStore outputs and passed the release checks. The archive uses the inventory-pinned Epic Shipping runtime.

The test channel's signature and 24 CDN objects totaling 690,270,022 bytes were verified. The signed 0.2.0 launcher independently read the candidate and planned the same three updated files. The isolated Windows UpdateStore run upgraded a baseline copied from the previous Windows archive with matching hashes for all 23 files. It downloaded three changed files totaling 387,656,040 bytes and reused 20. Its test save marker was preserved.

The installed Shipping runtime ran with D3D12 for 45.44 seconds, created an isolated Saved directory, loaded five inspected staged DLLs and reported no top-level handle. The updater confirmed the candidate and preserved 0.2.2 for rollback. This was a startup check. The interaction and minimap gameplay evidence is from the source revision's editor checks.

Stable and test manifests were verified from the public latest endpoint at 10:34:39 UTC. The Linux 0.3.1 manifests and signatures were carried byte for byte. The Windows launcher remains 0.2.0.

[Release](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.3) · [Test signature](https://github.com/solwation/lunden-3d-apartment/actions/runs/46251259183) · [Stable signature](https://github.com/solwation/lunden-3d-apartment/actions/runs/46252667221) · [Promotion](https://github.com/solwation/lunden-3d-apartment/actions/runs/46252851981)

## Linux 0.3.2 candidate

The complete native synchronization passed all 14 steps on the same source revision. BuildCookRun exited 0 after 891.11 seconds. The post-build wrapper looked for archive/Linux, while Unreal omitted the platform subdirectory because the output path already contained a component named linux. All 16 archived files were verified byte for byte against staging, including the inventory-pinned Epic Shipping executable. The verified candidate was placed at the expected layout with unchanged payload bytes. The build command now explicitly requests archive/Linux.

The Linux candidate was uploaded as a draft. Its installed and offline smoke checks and stable promotion are pending. The latest public Linux version at the stop was 0.3.1.
