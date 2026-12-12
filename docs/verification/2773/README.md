# #2773: three-client live test of shared things

`PlayerBridgeTests.WindowsGameAndBrowserShareTheRemoteLive` (opt-in, `LUNDEN_TEST_THINGS_LIVE_DIR`) on 2026-12-12, source
`74d0b83b` plus this change, on OLW-B-W11. The setup:

- a private local room: `cloudflare/dev.mjs` on loopback;
- the launcher's `PlayerBridge`, with `dotnet test` in WSL;
- a real browser on the game page (`things-live-web.cjs`, player "Åsa");
- the Windows game in PIE with `-WithRhi` (`test_things_live.py`, player "Klara").

Result: `THINGS_LIVE_OK`, passed in 11 m 39 s. The busiest second at the launcher was 3 messages (the room's limit is 6).

In every picture pair, the Windows game is on the left and the browser on the right.

| Pair | What it shows |
|---|---|
| ![web put](web-put-pair.jpg) | The web player took the remote and put it on the floor. |
| ![windows put](windows-put-pair.jpg) | The Windows player took it there with a real E and put it on the living-room floor with a real E. |
| ![after reconnect](after-reconnect-pair.jpg) | Both reconnected (the page reloaded; the launcher went away and back). Both still show the remote in the same place. |

## Receipt

These are the remote's (`e0`) rows in the game's Shared table, as `th id rev mode mine refused [x y z pitch yaw roll]`. Positions are in Unreal cm and degrees.

| Step | Welcome | Row the game applied | Web side |
|---|---|---|---|
| ready | `things 1` | none (at home at 398, 1072, 48.4) | `room: home` |
| the web takes it | `things 2` | `th e0 1 held 0 0`: hidden, held by another | `held`, by 7cb3f686 |
| the web puts it on the floor | `things 2` | `th e0 2 world 0 0 420 990 0.1 0 -28.601 0` | `world` at 4.2, 0.001, 9.9 m (0.000 m apart) |
| the Windows player takes it (real E) | `things 3` | `th e0 4 held 1 0` | `held` by ea4846c3, not visible |
| the Windows player puts it on the living-room floor (real E) | `things 3` | `th e0 5 world 1 0 330 930 0.1 0 -45.028 0` | `world` at 3.3, 0.001, 9.3 m (0.000 m apart) |
| both reconnect | `things 4` | `th e0 6 world 1 0 330 930 0.1 0 -45.028 0` | new id 873ef670: `world` at 3.3, 0.001, 9.3 m |

After reconnecting, both sides have exactly one thing away from home (`e0`) and agree on where it lies (0.000 m apart).

The launcher re-welcomed once without being asked (`things 2` → `things 3`), which is #3092. Revision 3 is the room's re-sent
row for that welcome.

The first take, `th e0 1 held` arriving after a later welcome, is the case #3091 fixed.

The Windows player put the remote on the floor here. A put on the coffee table that is not exactly at the remote's home
is counted as a put, not as `home`: `test_shared_things` step 3 checks that it is sent as `put` with its place.

## Test changes

- The two players no longer stand in the same spot:
  - The browser player now starts 0.6 m east of where the Windows player stands to take and look. Both used to start
    there, so the browser player's avatar stood in the Windows player's line of sight, and the real E found nothing to
    take.
  - Each side steps back to where it stood after taking its own picture.

## Running the launcher test on Windows (#3092)

Run this opt-in test in Windows PowerShell from a checkout on a Windows drive, with Windows .NET 10,
Node and full Chrome. This keeps the editor and the launcher bridge on the same side of the WSL file
boundary. The Windows test process starts the local worker and browser driver with Windows Node.

```powershell
npm.cmd install --prefix . --no-save --no-package-lock --no-audit --no-fund playwright@1.58.2
$env:CHROME_PATH = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:LUNDEN_TEST_THINGS_LIVE_DIR = Join-Path $env:TEMP ('Lunden-things-' + [guid]::NewGuid().ToString('N'))
dotnet test unreal/Launcher.Tests/Lunden.Launcher.Tests.csproj --filter FullyQualifiedName~WindowsGameAndBrowserShareTheRemoteLive
```

Once `bridge.txt` appears in the run directory, join its relative path to that directory. Use the resulting
path as the Windows game's `-LundenPlayersBridge` value when starting the PIE run with
`tools/unreal-engine/tests/test_things_live.py` and `-WithRhi`. The output is stored under the run directory's `out`
folder unless `LUNDEN_TEST_THINGS_LIVE_OUT` is set.
