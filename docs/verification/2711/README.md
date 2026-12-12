# #2711: bounded Windows diagnostics from the launcher to `/crash`

**Consent path (decided here, overturnable):** clear notice in the Windows privacy text before Play, only the six
contract fields, on by default like the web's anonymised crash reports, never sent with `--offline` (kept until an
online start), and `--no-crash-reports` neither keeps nor sends. No player question was raised.

## Builds and references

- Launcher: `unreal/Launcher` from this branch (sources identical to `1cd2d458d`, where it was built),
  `dotnet publish -c Release -r win-x64 --self-contained -p:PublishSingleFile=true -p:Version=0.2.5` with the
  repository's public manifest key (`LUNDEN_MANIFEST_PUBLIC_KEY`). `Lunden.exe` SHA-256
  `c8c746268233dc4e03f0ffc0f3ddd895a8c29d97738356351b8fcee59b05bad2`.
- Game: the installed test-channel release, app `0.2.18`, content 20, published 2026-12-11T09:37:21Z, manifest hash
  `C1553D2D4997143F5A2478AA05CD8D347167ED55FF97A3BBBA33E45293118953`, started through the launcher with its own signed
  manifest (`--manifest`, no download). `UnrealGame-Win64-Shipping.exe` SHA-256
  `e083ad2f827b2fbab8eb4e04d6d1d541be3d42d4883aaddf26bab3df62195953`.
- Receiver: `cloudflare/dev.mjs` on 127.0.0.1 with memory storage and its own token, behind
  `tools/unreal-engine/tests/crash-receipt-proxy.mjs`. `--worker http://127.0.0.1:18712/` sent every Worker route of
  the launcher and game there. Nothing went to the production Worker.

## Run (`tools/unreal-engine/tests/crash-launcher-e2e.mjs`, Windows 11, 2026-12-12)

| Step | How the real game ended | Sent (receiver answer) | Waiting on the computer |
|---|---|---|---|
| normal | window closed (WM_CLOSE), exit 0 | nothing | 0 |
| startup | forced end about 2 s after start (synthetic failed start) | `startup-exit`, uptime 3 s (200, id) | 0 |
| game | forced end after 20 s of play | `game-exit`, uptime 21 s (200, id) | 0 |
| offline | `--offline`, forced end at start | nothing | 1 |
| unreachable | receiver down, forced end at start | nothing reached it | 2 (the first after 2 attempts) |
| retry | receiver up, normal start and close | both waiting reports at start, with their original `sig` (200, 200) | 0 |
| optout | `--no-crash-reports`, forced end at start | nothing | 0 |

Every launcher exited 0. [Steps, waiting files, stored reports and public view](e2e.json) ·
[Byte-exact receipt of each POST](receipt.jsonl)

- Each request body has exactly `client`, `typ`, `kind`, `build`, `sig`, `uptimeSec`. The only headers are
  `content-length`, `content-type: text/plain; charset=utf-8` and `host`: no User-Agent and no cookies.
- The Worker stored exactly those fields plus its own `received` time. The public view shows two groups,
  `Windows Unreal` `startup-exit` ×3 and `game-exit` ×1, without `sig`.
- A retry of one event is counted once: the launcher's live test against `dev.mjs` gets `dup: true`
  (`CrashReportsTests.TheLocalWorkerStoresOnlyTheContractFields`).

## Player information

![The Windows privacy text before Play](unreal-privacy-crash-reports.png)

The Windows block in `index.html` (`data-privacy="windows"`) now says which fields are sent, what never leaves the
computer, how the IP address is used, and how `--offline` and `--no-crash-reports` behave. The start menu was rebuilt
(`build_ui.py`, `--check` passes), and `capture_ui.py` (PIE, `-WithRhi`) read every block against the source and paged
to the end.

## Other checks

- `unreal/Launcher.Tests`: `CrashReportsTests` (4) covers classification, exact fields, loopback-only receivers,
  retries with the same `sig` through unreachable and 503, dropping a 400, attempt and queue limits, headers, and the
  live Worker. The full launcher suite: 165 passed, 7 skipped.
