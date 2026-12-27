# #2837: another unnamed web feature in the Windows game

Unreal Engine 5.8.4-58902052, Windows, the revision that adds this file, synced with the export of its source hash.

- Rendered play-in-editor test on the ordinary map (`test_session_start_look`, `-WithRhi`): 8 of 8 checks over two
  sessions, through the ordinary start and the look menu's own Apply.
- Regression test of the presence frame (`test_network`): passed.
- `--check` of the affected builders (`build_save`, `build_network`, `build_ui`): passed.
- Not tested: a packaged or installed build, and two real game clients.

No pictures: the issue forbids pictures that reveal the item.
