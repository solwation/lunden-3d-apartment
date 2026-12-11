# #2686: the outdoor gym's stations in Unreal

Branch `issue-2686`. Export from Windows Chrome (`export-world.mjs`). Unreal 5.8.4 with `-WithRhi`.

## Checks

- `node tools/unreal-engine/gym-contract.mjs --check`: current. The contract has five effort sequences played by
  `src/gymeffort.js`.
- Export: every zone except the new `utegym` is byte-identical to a Windows export of `main` (`cfc6b369`). `hus-l.glb`
  differs between two runs of the same commit, in one PNG only, both on `main` and on this branch.
- `import_world.py --zones utegym`, `build_outdoor_gym.py` (then `--check`), and `compose_world.py` (then `--check`) all
  pass.
- `tests/test_outdoor_gym.py` passed three times in a row, the last after the HUD layout change. Result:
  [unreal-result.json](unreal-result.json).
  - The actor's `Push` and `Decay` replay all five contract sequences frame by frame. The worst level difference from
    the web is 1.9e-15.
  - Ordinary walking works at the gym: W moves the player 113 cm. The step-up's collision stops the walk 117 cm from
    its centre.
  - Räckhäv:
    - Aiming at it shows "Träna – Räckhäv · E".
    - E starts it: walking stops and the eye sits at the bar (0.0 cm off).
    - Quick F presses reach the top ("Toppen nådd!"), and the eye rises 41.4 cm (the web's 42 cm at level 1).
    - Letting go gives "1 repetition", and `gymReps` in the statistics rises by 1.
    - E ends it, 0.0 cm from where you stood, walking again.
  - Step-up: the eye moves 33.0/−33.0/40.8 cm along the board towards the top. Two repetitions, then Space ends it.
  - Bänkpress, interrupted: lying down, three F presses lift the log 16.3 cm of 34. C ends it. Nothing is counted and the
    log is back down. Turning round and walking away hides the prompt.
  - `gymReps` rose by 3 in all, and there were exactly 3 sessions.
- `capture-outdoor-gym.cjs`: the web's views from the same approach points. At the top of a cycle the web's eye
  ([web-gym-states.json](web-gym-states.json)) equals the exported eye that Unreal uses.

The `test_gamepad_features` regression check was not run. Shared input is not touched: the gym reads its own keys, as
fishing does.

## Pictures

The Unreal pictures are the PIE viewport, cropped from the editor window. The orange editor line about competing
directional lights is #2754.

| Web | Unreal |
|---|---|
| ![](web-pullup-aim.jpg) | ![](unreal-pullup-aim.jpg) |
| ![](web-pullup-top.jpg) | ![](unreal-pullup-top.jpg) |
| ![](web-step-top.jpg) | ![](unreal-step-top.jpg) |
| ![](web-press-aim.jpg) | ![](unreal-press-aim.jpg) |
| ![](web-press-top.jpg) (top) | ![](unreal-press-lifting.jpg) (part way, then C) |

| | |
|---|---|
| ![](unreal-pullup-one-rep.jpg) | ![](unreal-walked-away.jpg) |

What the pictures show:

- **Aim views.** The prompt is shown, and the colours match the web: grey steel, black lamp posts, the corten edge.
- **Top of a cycle.** The HUD shows the status, the full meter and "Toppen nådd!".
- **After one repetition.** "Räckhäv · 1 repetition".
- **Walked away.** No prompt. The course (armgång, net, balance beams, stumps) stands there but cannot be used yet.

## Visible differences

- **Field of view and picture size.** The test viewport and the web window differ.
- **Shadows.** Unreal's sun and trees cast shadows on the pad. This is an intended realism difference (#2952).
- **HUD.** Unreal uses the web's place and colours (bottom centre, 90 px up, a blue-grey panel, a yellow meter), but
  the web capture renders without its HUD (the script draws the frame directly), so only Unreal's pictures show it.
  The aim line "Träna – … · E" is in the same panel; the web shows it as the crosshair's label.
- **Not ported (listed in the docs).** The four course routes, the arm pump, the daily-capped exercise points, the
  statistics row and other players' exercise poses. They need issues; see the report.
