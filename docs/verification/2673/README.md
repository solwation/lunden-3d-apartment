# #2673 — shared world time: signed Windows, web and mobile

Run 2026-12-11 08:05–08:12 UTC on OLW-B-W11 with `tools/unreal-engine/tests/packaged-world-clock/run.sh`
(branch `issue-2673`, web and Worker from `origin/main` `e0962f79` plus the harness commits).

- **Windows:** installed signed Lunden 0.2.17 (GitHub release `app-v0.2.17`, source `8685f27f`), content 19,
  manifest `b3f85778…`, Authenticode verified by the launcher's own `SignerIdentity.Compiled`; launcher and
  game files read-only (`install-receipt.json`, `extract.json`).
- **Web:** Playwright Chromium 1280×720, `pointer: fine`, 0 touch points.
- **Mobile:** Playwright Chromium Pixel 7 profile at 915×412, `pointer: coarse`, touch points > 0, touch HUD.
- **Room:** local `cloudflare/dev.mjs` behind `relay.mjs`, which logs every frame and projects the Worker's
  authoritative `tm` anchor. Errors below are client stamp minus the Worker projection at the same instant.

| Phase | Worker time | Web | Mobile | Windows |
|---|---|---|---|---|
| Shared pause from web (q=1) | 2026-04-15 23:59:57.000, paused | 0 ms | 0 ms | 0 ms |
| Windows (Esc menu) and mobile (pause menu) away and back on q=1 | same, paused | 0 ms | 0 ms | 0 ms |
| Resume from the mobile clock panel, past midnight (q=2) | 2026-04-16 00:00:02.743 | −2 ms | −46 ms | 0 ms |
| 13:30 typed and paused from the web panel (q=3, q=4) | 2026-04-16 13:30:00.837, paused | 0 ms | 0 ms | 0 ms |

- Identities unchanged after away/reconnect (Windows `318b9f01`, mobile `dba5d21d`); 4 away closes (4100), no leave
  (`x`) events; Windows kept its clock anchor while away and reanchored the same revision on its new welcome; the
  mobile's silent same-revision welcome added no notice.
- Events applied once: exactly 4 client `tm` sends for 4 changes, no `tm` on welcome; each change applied once on web
  and mobile. A duplicate `tm` frame injected by the relay at q=1 was ignored by mobile and Windows (`world-time.csv`
  unchanged). The sending web client re-applied it (same state, no notice) because `src/ghosts.js` passes `who = null`
  for its own echo; the Worker never repeats a broadcast, so this is a synthetic case only.
- No page errors in either browser.

Images (Windows window capture, web and mobile screenshots at the same shared instant):

- `windows-after-midnight.jpg`, `desktop-after-midnight.jpg`, `mobile-after-midnight.jpg` — 00:00–00:03 on 16 April,
  night sky and lit windows; the mobile clock panel shows 00:03, `16 april`.
- `windows-daylight.jpg`, `desktop-daylight.jpg`, `mobile-daylight.jpg` — 13:30 paused, midday sun; the web panel
  shows `13:30 · 16 april · pausad`.

The web views stand at the House L façade while Windows stands in the courtyard (save placed for #2815), so the
framing differs by design. `world-clock-2673.json` holds every sample and the relay's full wire trace.
