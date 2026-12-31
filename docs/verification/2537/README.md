# Unreal aim dot (#2537)

Windows Unreal 5.8.4 CL 58902052, D3D12 SM6 on an NVIDIA GeForce RTX 3080.
The normal player HUD ran in a temporary Play In Editor level with offscreen rendering.
The untouched screenshots include the editor frame, so their dimensions differ from
the actual play viewport.

| Screenshot | Play viewport | Viewport center in screenshot | Measured dot center |
| --- | --- | --- | --- |
| 1280 × 720 | 1014 × 550 | 511.00, 409.00 | 511.00, 409.00 |
| 960 × 540 | 753 × 364 | 383.50, 319.00 | 383.50, 319.00 |

The center measurement compared consecutive captures with the HUD dot visible
and temporarily collapsed. It used the centroid of pixels within six pixels of
the play viewport center that brightened by at least 25 in every RGB channel.
The offscreen capture and the normal UI automation both exited 0. The UI test
verified the center anchor, the dot across start, settings, pause and resume, and
the existing E prompt for reachable, out-of-reach, occluded and paused targets.

![Aim dot during play, larger viewport](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2537/aim-dot-1280x720.png)

![Aim dot during play, smaller viewport](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2537/aim-dot-960x540.png)

![Pause menu after the aim dot was hidden](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2537/aim-dot-pause.png)
