# #3068 verification: the reading panel and paper balls in Unreal

`tools/unreal-engine/tests/test_paper_balls.py` (PIE on `L_Lunden`, `-WithRhi`, `-FixedFps 20`, no launcher: the
drawing bridge is a temporary folder) passed with 21 of 21 checks (`result.json`). `test_drawings` through
`DrawingCloudTests` (the real launcher bridge and a loopback Worker, 3 of 3) passed too: it now takes drawings down
through the panel's "Ta ner". The web pictures come from the same eye and wall spot (Windows Chrome, `?time=13`).

- `pair-poster-panel.jpg`: E on a taped drawing opens its reading panel with the date it was drawn, "Släng", "Ta ner"
  and the keys. The Unreal card is smaller in this small editor window (the game's UI scale). The orange line is an
  editor-only lighting notice.
- `pair-crumple.jpg`: 0.25 s after "Släng" the sheet crumples into a ball in front of the eye.
- `pair-ball-on-floor.jpg`: the ball came back off the wall it was thrown at, bounced twice and lies at the bunk bed's
  ladder (a low eye beside it). In Unreal it rolled a little further, under the bed's edge.

Flight, same eye, same wall: the web ball bounced twice and lay 1.3 m back from the wall (its wall segment stops it 0.2 m short of the wall); the Unreal ball bounced twice
and lay 1.5 m back.
