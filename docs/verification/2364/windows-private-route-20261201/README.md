# Installed Windows private-desktop courtyard route, 2026-12-01 (#2364)

After [the successful real-save restart](../windows-private-restart-20261201/README.md),
one further bounded hidden session checked persisted settings and a longer local route.
It used the same signed Windows 0.2.8/content 10 source `e3570246e766afb610b0f5cedffa60d0699effd9`,
isolated installation and userdata. No client or normal user files were modified.

The settings screen actually showed minimap ON and master volume 50% in the new
process. Targeted Play entered the world. S for five seconds moved back across the
courtyard; D for eight seconds moved along the building; A for sixteen seconds moved
the other way toward the street side. D eight seconds and W five seconds returned
toward the starting frontage, followed by E and Escape. The full frames show changed
positions, the continuing minimap and the final pause menu. Sending E alone is not
proof of a door interaction; none is claimed. This route covers the courtyard and
its frontage, not the apartment interiors or every world zone. No precise walked
distance is inferred from key duration or commanded speed.

All six whole 2560×1440 frames were inspected, CRC/IEND/EOF checked and hashed in
[images.json](images.json); the three most relevant frames are retained here. The
redundant back/return/pause source images remain in the private evidence directory.
The saved HUDs display 8 FPS; this is a windowed background-session observation, not
an isolated performance measurement. A separate Linux build initially overlapped.
The visible-settings label still shows 960×600 while the actual borderless HWND is
2560×1440. No claim about the internal render resolution or its cause follows.

The same private-desktop isolation used rights 0x00ff without switching rights, no
SwitchDesktop API, process-owned HWND checks before input/capture, and no global
input or user-desktop capture. The ordinary foreground handle was unchanged.
The exact native process was 11296 from 09:03:07.496 UTC. The harness completed and
observed native exit 0; its separate Process.ExitCode property remained null. Runner
exit was 0, the private desktop handle closed and an independent own-game absence
check passed before releasing slot 2. See [probe-result.json](probe-result.json) and
[supervisor.json](supervisor.json); `.raw.gz` companions preserve original JSON bytes.

The earlier visible-period question about heard audio received no answer within its
five-minute BoosterAI window. No sound result is inferred. Engine BaseEngine.ini
has UnfocusedVolumeMultiplier=0 by default; this hidden unfocused session is not an
audible-output acceptance test. #2364 remains open for audio, representative interior
coverage and reliable named-machine playability measurement. Current exact-release
update/offline receipts remain reusable from #2567. No new visible permission was
assumed. This is original Unreal evidence only, with no downstream port or changelog.
