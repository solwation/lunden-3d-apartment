# #2679 — local billiards in the Unreal clubhouse

The web is the source: `src/billiardphysics.js`, `src/billiardrules.js`, `src/billiardscore.js` and `src/billiards.js`.
`tools/unreal-engine/billiard-contract.mjs` writes `billiard-contract.json` from them. That file holds the constants,
rack, respot grid, pockets, board/cue-rack placement, texts, five physics fixtures (stepped by the web code) and a
scripted 8-ball round with the web's own messages. The Unreal Blueprint (`BP_LundenBilliards`) is tested against
that file.

## Checks

| Check | Result |
|---|---|
| `node --test tools/unreal-engine/tests/billiard-contract.test.mjs` (contract current, rack = exported balls, board face, round covers groups/foul/keep/win) | 3/3 pass |
| `build_billiards.py --check` | `LUNDEN_BILLIARDS_OK balls=16 picks=4 respot=301 fixtures=5` |
| `test_billiards.py` PIE with `-WithRhi` (UE 5.8.4) | `LUNDEN_BILLIARDS_PIE_OK`, see `unreal-result.json` |

PIE flow, using real input only (W/mouse look, E): walk in through the playhouse portal, take a cue from the rack,
then a free-mode break with a charged E-E stroke. Switch the board to 8-ball, then play four charged strokes from
the contract layouts. Pressing E on the finished table shows the "over" text. The rack button starts a new round
("Spelare 1 inleder").

## Physics parity (Unreal vs web, max difference over all balls and steps)

| Fixture | Steps | Max difference (m) |
|---|---|---|
| roll | 60 | 4.6e-7 |
| cushion | 120 | 4.6e-7 |
| pair | 90 | 3.4e-7 |
| pocket | 60 | 6.3e-8 |
| corner (cue pocketed → respot) | 60 | 0 |

## Rules parity: scripted 8-ball round

| Stroke | Web message (contract) | Unreal message | Unreal state |
|---|---|---|---|
| P1 solid 1 into the side pocket | Spelare 1 har hela bollar, fortsätter | same | turn P1, groups hela/halva, score 1–0 |
| P1 touches nothing | Foul: ingen boll träffades, Spelare 2 skjuter | same | turn P2 |
| P2 stripe 9 | Spelare 2 fortsätter | same | score 1–1 |
| P2 the 8 too early | Spelare 2 sänkte åttan för tidigt, Spelare 1 vinner | same | over, winner P1, total 3 |
| Rack button | Spelare 1 inleder | same | mode 8-ball, fresh rack |

The charged power swings as in the web (`minPower + (1 − minPower)·k` over 1.25 s). The round's layouts work at
any power from 0.3 to 1.0, so the real charge timing (0.89–0.99 in this run) cannot change the outcome.

## Pictures

| Moment | Web | Unreal |
|---|---|---|
| Free-mode break | ![](web-break.png) | ![](unreal-break.png) |
| Groups chosen (stroke 1) | ![](web-groups-chosen.png) | ![](unreal-groups-chosen.png) |
| Round over, board | ![](web-round-over.png) | ![](unreal-round-over.png) |
| New round | ![](web-new-round.png) | ![](unreal-new-round.png) |

## Known differences (not ported in this delivery)

- The cue is not held in the hand. Taking a cue from the rack hides the rack cue, and a cue is then drawn at the table
  along the aim.
- There is no ball spin and there are no numerals or stripes on the balls: each ball is one solid colour in the
  web's colours. There are no ball sounds.
- There is no HUD badge for the charge: the board's last line shows "Laddar stöt: NN %" or the reason a stroke is refused.
  The prompt is the generic "E · Använd".
- The balls look oval near the frame edges. This is wide-angle perspective in the capture, not the mesh: balls near the
  centre are round.
- Light, material and colour differences in the room are covered by #2988/#2989. Shared play with the web is #2682.
