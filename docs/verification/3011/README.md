# #3011: the outdoor gym's course routes in Unreal

Clone `L2675-1209` on `main` (`7f95859f`), Unreal 5.8.4 with `-WithRhi`. Only the course routes are delivered here; the
arm pump, the exercise points, the statistics row and other players' poses remain (see #3011).

## Checks

- `node tools/unreal-engine/gym-contract.mjs --check`: current, with five effort sequences and four routes sampled by the
  web's own `OutdoorGym` / `moveApparatus` (armgång 150.02 cm, 32 eyes; sidoklättring 140.02 cm, 30; balansgång
  1060.45 cm, 214; stubbar 573.87 cm, 116).
- `build_outdoor_gym.py`: builds and compiles without warnings (`LUNDEN_OUTDOOR_GYM_OK 011274409949f388`).
- `tests/test_gym_course.py`, three runs on a shared GPU with the video memory over budget (the editor reported
  785–1283 MB over budget, 2–8 FPS):
  - Run 1, armgång: the prompt "Träna – Armgång · E"; E starts it (no walking), the eye 0.0 cm from the route's start
    after the glide; the HUD reads "Armgång · 0 % av rundan · 0 repetitioner" with the web's course hint; F presses
    walk the hanging eye along the bar, 0.0 cm off the contract's eye at 80 % of the way out
    ([picture](monkey-out-web-unreal.jpg)), and the walk reached 300.0 of 300.04 cm with the HUD at "100 % av rundan".
    Then the frame rate fell under 4 FPS: every frame was longer than the web's `maxStep` (0.25 s), so, as on the web,
    the walk and the effort stood still and the test timed out before the round's last 0.4 mm and the repetition.
  - Runs 2 and 3 started the same way (prompt, start, eye 0.0 cm off), but ran at about 3 FPS from the first F press,
    so the walk never moved (again the web's `maxStep` rule).
  - Not verified in PIE: the repetition at the end of a round, the new round at 0 %, and balansgång's turning view.
- `capture-outdoor-gym.cjs --course`: the web's views from the same places ([web-course-states.json](web-course-states.json)).
  Half way along balansgång the web's heading is 191.31° (Unreal 78.69°, the contract's middle leg).

## Pictures

- [monkey-aim-web-unreal.jpg](monkey-aim-web-unreal.jpg): aiming at armgång from its approach point, web left,
  Unreal right ("Träna – Armgång · E").
- [monkey-out-web-unreal.jpg](monkey-out-web-unreal.jpg): hanging from the bar part way out (web at 80 % of the way out,
  Unreal at 47 % of the round), the portal's top beam across the top of the view in both.

The lighting differs as an intended deviation (#2952): Unreal's sun casts the trees' shadows on the grass.
