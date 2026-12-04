# Windows game window identity

Unreal reads `ProjectDisplayedTitle` from its Game config when it creates the Windows window. The Windows project config supplies **Kv. Lunden Unreal L1007**. The launcher applies its existing application icon to the native window owned by the verified game process. Explorer shortcut pins and the executable file description use their own metadata.

## Native readback

The Windows probe started the signed stock Epic Shipping executable from the isolated 0.2.14 installation, with a new synthetic profile and a separate Windows desktop. Its active input desktop reported `Default` before and after the probe. The game HWND belonged to the new child PID and reported class `UnrealWindow`. Loading the new title setting from the fixture's generated Game config produced the expected HWND title. The existing package booted with the equivalent setting in a fresh generated `Game.ini`. Verification of the packaged source config belongs to the next Windows content build.

The probe read two icons from the signed 0.2.2 launcher resource group 32512 then applied them with `WM_SETICON` on the real game HWND. `WM_GETICON` returned both expected icon images. Each resulting PNG matches the corresponding signed launcher PNG byte for byte.

| Size | Epic window before | Game HWND after | Signed launcher resource |
| --- | --- | --- | --- |
| 32 × 32 | ![Default large game icon](epic-large.png) | ![Lunden large game icon](window-large.png) | ![Signed launcher large icon](launcher-large.png) |
| 16 × 16 | ![Default small game icon](epic-small.png) | ![Lunden small game icon](window-small.png) | ![Signed launcher small icon](launcher-small.png) |

The stock Epic and Lunden launcher executable hashes and Authenticode signatures matched before and after. See the [native receipt](window-probe.json). This verification covered HWND title and icon readback. Explorer taskbar pinning requires a separate shell check. The WSL launcher suite passed 76 tests with seven platform or fixture skips.

## Production watcher build

A private Windows x64 .NET 10 apphost compiled the exact launcher watcher source. Its existing icon group and all six icon resources matched the signed launcher byte for byte. Windows Application Control stopped the apphost at process creation with Win32 error 4551, before the watcher or game could start. The Windows watcher and its reapplication after the engine's small-icon reset still need verification from an approved launcher build. The [application-control receipt](watcher-app-control.json) records the source, apphost and unchanged signed executable hashes.

The Windows Launcher tests workflow runs a synthetic `UnrealWindow` in a separate process. The fixture references the production launcher assembly, embeds the same icon, compares both native icon images and checks that the watcher reapplies the small icon after the engine's class-icon write. It also requires the child and watcher to exit normally. This test needs neither the Unreal installation nor a signed game release. The fixture cross-built in WSL. Its hosted Windows run is the integration check.
