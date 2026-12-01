# Installed Windows private-desktop restart, 2026-12-01 (#2364)

The same isolated signed Windows 0.2.8/content 10 installation and real save from
[the visible check](../windows-visible-20261201/README.md) were restarted with the
client's default RHI selection, without forcing D3D12. Source remains
`e3570246e766afb610b0f5cedffa60d0699effd9`. This is a new bounded method after the
older 0.2.4 private-desktop/D3D12 start exited before creating a game window.
No product code, normal installation or normal userdata was changed.

## Observed result

The game started on a freshly created private Win32 desktop. Its requested rights
were `0x00ff`, excluding `DESKTOP_SWITCHDESKTOP`, and the harness has no SwitchDesktop
API. Only HWNDs belonging to its exact native PID were enumerated, captured or sent
messages. The ordinary foreground handle was identical before and after. No global
keyboard/mouse events, user-desktop images or visible user-desktop window were used.
The prior ten-minute visible permission was not reused.

On OLW-WIN10 (Windows 11 Pro 10.0.26300, Intel UHD 630, driver 31.0.101.2141),
23.481 GiB Windows memory was free immediately before launch. The harness independently
rechecked all 14 EXE/DLL Authenticode signatures as Valid and used the previously
verified 23-file payload. Native PID 29688 started at 08:57:36.136 UTC. It displayed
the welcome menu; targeted Enter activated Play. The full after-image shows the same
view as the end of the earlier walk and the persisted minimap is visible again.
The decoded save position is unchanged (0 cm delta), and `hud.map=true` and
`audio.master=0.5` remain stored. Together with the same-view game image, this supports
actual restoration of that saved place and map preference. An unchanged file alone
would not establish loading. The volume UI and physical audio were not tested in
this restart.

The two whole, untouched 2560×1440 PNGs were inspected and checked for all chunk CRCs
and exact IEND/EOF. [Image identity](images.json) records their hashes. A private raw
save was retained locally; no raw player profile or save is published.

## Shutdown and limits

The bounded detached supervisor returned runner code 0. The harness observed native
exit 0 through its held process handle; its separate Process.ExitCode property was
null, which is retained in the receipt. The desktop handle closed. The independent
after-check found the own game absent, then released slot 2. Total harness time was
34.319 seconds; the supervisor's fixed maximum was 180 seconds and did not expire.
The exact evidence is in [probe-result.json](probe-result.json),
[supervisor.json](supervisor.json) and [save-comparison.json](save-comparison.json).
Each JSON also has a `.raw.gz` companion containing its original bytes before any
Git text normalization. The source harnesses are retained for review.

This completes the narrow real-save restart observation, not all of #2364. A broader
representative installed route, sound-output observation and isolated playability
measurement remain. The saved frame's 8 FPS display is not a sampled benchmark,
and a separate Linux import was running. Actual RHI selection was not instrumented.
No public downstream transfer, player changelog or web-to-Unreal port is applicable
to this original-only verification delivery.
