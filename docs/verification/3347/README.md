# #3347: reading the book in Unreal

`tests/test_book.py` in PIE on L_Lunden (`-WithRhi -FixedFps 20`, hidden, 2026-12-27), the book taken into the production
hand and opened with the real right mouse button. All 11 checks passed (`book-report.json`): nothing opens with an empty
hand; taking the book rustles and shows "Högerklick: läs"; the right mouse button opens the title spread (title page,
page 1, "Uppslag 1 av 7") with UI-only input and the cursor shown, counting `read` and rustling; › turns to pages 2–3,
past the last spread nothing turns or rustles, ‹ turns back; × gives the game its input back and shows the prompt again;
opened again it is at the same spread and `read` is 2; put down, no prompt and the right mouse button opens nothing.

| Unreal (PIE viewport, 1014 × 550) | Web (1014 × 550) |
|---|---|
| ![](unreal-open-title.png) | ![](web-open-title.png) |
| ![](unreal-open-pages-2-3.png) | ![](web-open-pages-2-3.png) |

Unreal only: `unreal-held.png` (the book in the hand and the prompt). The rooms behind the panel differ by setup: the
Unreal test sets the sky to midsummer, the web shot runs on 27 December, when the Christmas tree stands in the armchair's
corner. The web capture in WSL has no Georgia (Chromium falls back to a wider serif), so its lines break earlier than
Unreal's Gelasio, which has Georgia's letter widths. The panel follows Unreal's UI scale, so in the small PIE window it is
drawn at about half the web's CSS pixels.
