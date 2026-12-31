# Linux 0.3.1 release verification (#2515)

The Linux x86_64 Shipping package was built from `000568fc4d514102562250784fb91d66c75d6828` using Epic Unreal 5.8.4 CL 58902052 on Ubuntu 24.04 under WSL2. The pinned CI export checked against all ten import zones and a real native sync passed before the 5,815-package cook. The exact Linux runtime bytes matched the installed Epic engine.

A test installation applied the official signed 0.3.0 manifest and then upgraded to the signed 0.3.1 candidate using the project updater. The update fetched four files totaling 480,864,670 bytes, retained 366,712,952 bytes and preserved a saved-data sentinel. After startup and graceful exit the verified 0.3.1 install was confirmed with 0.3.0 available for rollback.

![Linux 0.3.1 Shipping start screen](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2515/linux-shipping.png)

The installed Shipping image is from its own 640×360 window on an isolated Xvfb server, using software Vulkan and SM5. The packaged client accepted the window-close event and exited zero. The software graphics profile is a startup smoke.

[Build and test results](result.json) · [Linux release](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.3.1) · [Test signing](https://github.com/solwation/lunden-3d-apartment/actions/runs/46196860567) · [Stable signing](https://github.com/solwation/lunden-3d-apartment/actions/runs/46197019994)

The promotion gate verified all four platform/channel pairs and 38 unique payloads totaling 1,588,490,976 bytes. Public latest then returned Linux 0.3.1 content 21 in both channels, with Linux launcher 0.3.0. The existing launcher also read this live stable manifest successfully. The two official Windows manifest/signature pairs remained byte-identical to the carried 0.2.1 pairs.

[Successful publication and payload check](https://github.com/solwation/lunden-3d-apartment/actions/runs/46197262143)
