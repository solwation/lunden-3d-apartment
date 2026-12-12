# #2712 verification: authorised manual report from the Windows game

Source: branch `issue-2712` from `144457562`; Unreal Engine 5.8.4 editor (PIE) on Windows 11, launcher test project on
.NET 10 (WSL). The receiver is a local `cloudflare/dev.mjs` on loopback with a test session secret, never the production
Worker. No packaged build carries the dialog yet, so the game side ran in the editor's PIE with the launcher's real
`ReportBridge` (the class the launcher starts with `-LundenReportBridge=`).

| Picture | Shows |
|---|---|
| [felanmalan-inloggning.png](felanmalan-inloggning.png) | Felanmälan opened from the pause menu: the admin code field (a password field), Logga in and Stäng. |
| [felanmalan-rapport.png](felanmalan-rapport.png) | Signed in: the synthetic report text, the screenshot choice, Skicka, Logga ut and Stäng. |
| [felanmalan-kvitto.png](felanmalan-kvitto.png) | The receipt line after the report with the screenshot: "Rapporten med 1 bild är sparad och väntar på granskning." |
| [mottagen-skarmbild.jpg](mottagen-skarmbild.jpg) | The screenshot exactly as the receiver stored it (1280 × 720 JPEG, 41 966 bytes; PIE ran at night game time). |

The pictures are the editor viewport cropped from `shot showui`; the dimmed pause menu stands behind the dialog.

## Checks

- **PIE dialog** (`tools/unreal-engine/tests/test_report.py`, served by
  `ReportBridgeTests.ServesTheGameDialogInPie`): `LUNDEN_REPORT_PIE_OK out denied in net sent0 sent1 out`
  ([felanmalan-pie.json](felanmalan-pie.json)). A wrong code is refused (403 at `/report-session`) and the field is
  empty at once; the real admin code signs in (supplied from the environment, written nowhere). The report without a
  picture had its first reply dropped on the way back (the receiver had stored it): the dialog said "Kunde inte ansluta"
  with the text kept, and the unchanged retry used the same report id and got `200` (stored once). The report with the
  game-view screenshot got `201`. Logga ut signed out, Stäng returned to the paused menu, and the bridge left no request
  file (the code is deleted as soon as it is read).
- **Receipt** ([receipt.json](receipt.json)): the admin read of the local receiver holds exactly the two synthetic
  reports, one with the screenshot (SHA-256 recorded), and the field list `created, id, [image,] playerName, text,
  untrusted`. Every request named the web origin; only the PUTs carried the session (no token in the game). Reading
  `/reports` without the admin token is refused (403). The player name is the receiver's "Okänd spelare" because the PIE
  player had no name set.
- **Launcher tests** (`unreal/Launcher.Tests`): `ReportBridgeTests` 4/4 (the PIE harness one only runs when opted in; plus the real-code sign-in with
  `LUNDEN_TEST_PRIVATE_CODE`), and the whole suite 170 passed, 7 skipped (opt-in), 0 failed.
- **Unreal builds**: `build_report.py` then `build_ui.py` twice, then `build_ui.py --check` (`LUNDEN_UI_OK`) and
  `build_report.py --check` (`LUNDEN_REPORT_WIDGET_OK check`) in a fresh editor.

## Not covered

- A packaged Windows build: the dialog reaches players with the next test-channel build; this run used PIE and the
  launcher class. The launcher wiring (`Program.cs`) passes the bridge argument like the other bridges.
- The production Worker was not contacted. The launcher names the web's `Origin` there, which the production receiver
  accepts the same way as the local one (`cloudflare/worker.js` `ORIGINS`).
