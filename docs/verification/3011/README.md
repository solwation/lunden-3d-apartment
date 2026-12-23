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
- Follow-up with `run-tests.ps1 -FixedFps 20` (#3216, every frame 0.05 s of game time), on the same shared GPU at
  about 8 FPS: the first run found a real fault, and after the fix `test_gym_course.py` passed
  ([unreal-result.json](unreal-result.json)):
  - armgång: start 0.0 cm off; the eye 0.0 cm off the contract at 80 % out and 0.0 cm from the bar's far end (sampled
    every frame); "Rundan klar!" at 100 %; letting go gives one repetition, `gymReps` +1 and a new round at
    "0 % av rundan · 1 repetition"; E ends 0.0 cm from where you stood;
  - balansgång: half way (550 cm) the eye is 0.0 cm off the contract, the walker's heading turned 135° → 78.7° (the
    middle leg, 78.69°) and the view turned with it to 78.7°; Space ends mid-round and nothing is counted.
  - The fault: `Course` set `CurrentYaw` before it turned the view, and the turn is a pure chain on `CurrentYaw`, so the
    view's step was computed again from the new heading. The last, shorter step onto a leg turned the walker but not the
    view (stuck at 87.3° against 78.7°). The view is now turned first.
- `capture-outdoor-gym.cjs --course`: the web's views from the same places ([web-course-states.json](web-course-states.json)).
  Half way along balansgång the web's heading is 191.31° (Unreal 78.69°, the contract's middle leg).

## Pictures

- [monkey-aim-web-unreal.jpg](monkey-aim-web-unreal.jpg): aiming at armgång from its approach point, web left,
  Unreal right ("Träna – Armgång · E").
- [monkey-out-web-unreal.jpg](monkey-out-web-unreal.jpg): hanging from the bar part way out (web at 80 % of the way out,
  Unreal at 47 % of the round), the portal's top beam across the top of the view in both.
- [monkey-round-done-unreal.jpg](monkey-round-done-unreal.jpg): Unreal at the end of the round, "100 % av rundan" and
  "Rundan klar!".
- [balance-turned-web-unreal.jpg](balance-turned-web-unreal.jpg): half way along balansgång, the view turned onto the
  middle leg, web left, Unreal right. The web capture loads lazily without the trees; that is the capture, not a game
  difference.

The lighting differs as an intended deviation (#2952): Unreal's sun casts the trees' shadows on the grass.

## The arm pump and other players' training poses (2026-12-23)

Clone `L2675-1209` on `main` (`1787b146`), Unreal 5.8.4, `run-tests.ps1 -WithRhi -FixedFps 20`.

- `build_stats.py` (`LUNDEN_STATS_OK`), `build_avatar_looks.py --pump-only` (`LUNDEN_AVATAR_PUMP_BUILD_OK`),
  `build_network_peers.py` (`LUNDEN_NETWORK_PEERS_OK`), `build_network.py` (`LUNDEN_NETWORK_OK`) and
  `build_outdoor_gym.py` (`LUNDEN_OUTDOOR_GYM_OK`, `--check` passes) build; Blueprint errors during the builds are the
  usual intermediate ones of recreated functions, and `check_blueprints.py` compiled the rebuilt assets cleanly.
- `node tools/unreal-engine/gym-contract.mjs --check`: current, now with the stations' root coefficients (`poses`) and
  the spectator body's hand targets (`hands`, from `applyGymBodyPose` itself).
- `tests/test_gym_pump.py`: a fresh save has no pump; one real räckhäv repetition gives 0.0100; `GrowGymPump(49)` 0.50;
  on a loaded copy of the save a time one hour ahead gives 0, 18 hours back 0.25 and 72 hours back 0; the mirror's figure
  and the first-person body wear the sampled 0.50, the upper-arm bone's X/Y scale is 1.1549 (√(1 + 0.3 + 0.03375)) with
  Z, the elbow's scale and the arm's lengths (28 and 29 cm) unchanged; a full pump gives 1.3172; after a restart of play
  the saved pump is still there and worn.
- `tests/test_gym_pose.py`: training räckhäv, `LocalFrame` has 20 rows, row 20 "6,0.979" at the effort level 0.979,
  the position the web's root to 0.0 cm and the yaw −45° (the heading); after E an ordinary 16-row frame. A remote
  figure given "gx p-gym 6 0.5" holds both hands 0.0 cm from the web's targets halfway up the pull-up, "4 1" at the
  top of the dips likewise, and "0 0" lets go (hands back within 3 cm of the plain idle pose).
- `tests/test_gym_course.py` still passes.

Pictures:

- [arm-plain-pumped-unreal.jpg](arm-plain-pumped-unreal.jpg): the player's own figure (the hall mirror's) from in front
  of and beside the left arm, without (left) and with (right) a full pump: the upper arm wider, the forearm and hand
  the same.
- [remote-pullup-unreal.jpg](remote-pullup-unreal.jpg): another player halfway up a pull-up at räckhäv, both hands on the
  bar, seen from the approach point.
- [unreal-pump-result.json](unreal-pump-result.json) and [unreal-pose-result.json](unreal-pose-result.json): the two
  tests' measurements.

Deviations: the upper arm swells evenly with the web's volume instead of the web's mid-arm peak; the pump is not sent
to other players (the launcher's frame has no field for it); the remote figure moves only its arms (standing, or lying
for sit-ups and the bench press, at the web's root), and the bench press's shared log is not moved by a remote presser.

## The arm pump on the wire, game side (2026-12-23)

Clone `L2675-1209` on `main` (`d712ef55`), Unreal 5.8.4, `run-tests.ps1 -WithRhi -FixedFps 20`. The launcher's side
(`PlayerRoom.cs` `bp`) is `d25fd6d5`.

- `build_network_peers.py` (`LUNDEN_NETWORK_PEERS_OK`), `build_network.py` (`LUNDEN_NETWORK_OK`) and the two committed
  classes that hash their sources, `build_mess.py` (`LUNDEN_MESS_BUILD_OK`) and `build_waste.py`
  (`LUNDEN_WASTE_BUILD_OK`), build, and all four pass `--check`. The Blueprint errors during the build are the usual
  intermediate ones of recreated functions, and `check_blueprints.py` compiled the rebuilt assets cleanly.
- `tests/test_gym_pump.py` (extended): with no pump `LocalFrame` has its 16 rows. At 0.50 it has 21 rows, with rows
  17–20 empty and row 21 "0.5". A remote figure given "bp p-pump 0.73" has `GymPump` and its look's `Pump` at 0.73, and
  its upper-arm bone's X/Y scale is 1.2288 (√(1 + c·p + 3/8·c²·p²) with c 0.6, p 0.73). Z, the elbow and the arm's lengths
  (28 and 29 cm) stay the same, and "bp p-pump 0" brings back 1.0. The earlier steps still pass
  ([unreal-pump-result.json](unreal-pump-result.json)).
- `tests/test_network.py`, `tests/test_gym_pose.py` and `tests/test_gym_course.py` still pass.

Picture: [peer-pump-plain-pumped-unreal.jpg](peer-pump-plain-pumped-unreal.jpg) shows another player's figure from in
front of and beside the left arm, with "bp 0" (left) and "bp 0.73" (right). The upper arm is wider, and the forearm and
the hand are the same.

Not ported: a remote presser does not move the bench press's shared log (`src/outdoorgym.js` `observe`).

## The bench press's shared log for remote pressers (2026-12-23)

Clone `L2675-1209` on `main` (`255a29b5`), Unreal 5.8.4, `run-tests.ps1 -WithRhi -FixedFps 20`.

- `gym-contract.mjs` adds `observer.reachCm` (250, the web's `OUTDOOR_GYM.use.observerReach`); `--check` is current.
- `build_outdoor_gym.py` builds (`LUNDEN_OUTDOOR_GYM_OK 714c8eec07ee7820`) and passes `--check`.
- `tests/test_gym_pose.py` (extended, step 3): with "gx p-c 7 0.9" alone at the press's root the log is 30.60 cm up
  (0.9 × `LogLift`); adding "gx p-b 7 0.5" (a lower id, spawned later) moves it to 17.00 cm, the own press's `Pose` at
  level 0.5 for a figure of `HeightScale` 1 (tolerance 0.5 cm) while p-c's 0.9 is ignored; p-b at phase 0, then both at
  kind 0, then p-b 3 m away all leave it at rest (0.00 cm); lying on the press locally keeps the log at the own level
  (0.00 cm at level 0 although p-b sends 0.5); after the session with nobody pressing it rests
  ([unreal-press-log-result.json](unreal-press-log-result.json)).
- `tests/test_gym_course.py`, `tests/test_gym_pump.py` and `tests/test_outdoor_gym.py` still pass.

Picture: [press-log-remote-unreal.jpg](press-log-remote-unreal.jpg) shows the bench press from its foot with the remote
figure "p-b" at phase 0.5: the log is lifted off its posts.

Deviations: Unreal's remote figures have no hidden state, so every shown figure counts (the web also requires
`root.visible`); the own press's lift takes no own height scale (the web multiplies by `rest.scale`), so only for a
figure of scale 1 are the local and the remote heights the same.
