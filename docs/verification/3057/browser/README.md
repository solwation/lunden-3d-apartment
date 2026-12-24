# #3057: the moving Kalle Anka clip in the player's browser

Unreal cannot show the clip's moving picture or sound on its TV (no web view, no licensed copy; #3020). On Christmas Eve,
E on the locked living-room TV now opens the same YouTube video in the player's browser, at the web's wall-clock place.

- `unreal-prompt.jpg` (Windows PIE, 15:30, 200 cm in front of the set): the prompt "Titta på Kalle Anka i webbläsaren · E".
  The red, white and green picture is the test's stand-in for the launcher's thumbnail, not the clip.
- `web-prompt.jpg` (web, 15:30, the #2710 picture from the sofa side): the web asks to press the TV to start the clip.

Check: `tests/test_santa.py` (PIE, `-WithRhi -WithSound -FixedFps 20`), all checks passed on 2026-12-24, including:

| Check | Result |
|---|---|
| `watch_prompt` | the prompt is shown when aiming at the locked TV |
| `watch_link` | `https://www.youtube.com/watch?v=I0SW0f0ww84&t=37s`, 0.25 s from the wall clock modulo 232 s |
| `watch_tv_stays` | the game's TV stays on and locked, and E does not switch it |
| `tv_e_again` | after 21:00 E switches the set as usual |

Not tested: opening a real browser (the test sets `NoBrowser`, so no window opens), the sound in that browser, and a
packaged game.
