# #2837: another unnamed web feature in the Windows game

Unreal Engine 5.8.4-58902052, Windows, synced with a local export of the revision's sources (47 of 47 sync checks).

- Rendered play-in-editor test on the ordinary map (`test_secretary_finds`, `-WithRhi`): passed, through ordinary E
  input aimed with the view.
- Regression tests `test_secretary` (`-WithRhi`), `test_stats` and `test_score`: see the completion comment.
- `stats-contract.mjs --check`, `score-contract.mjs --check`, `node --test tools/unreal-engine/tests/graph-literals.test.mjs`: passed.
- Not tested: a packaged or installed build, a gamepad, and two real game clients.

No pictures: the issue forbids pictures that reveal the item.
