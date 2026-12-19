# #3057 verification: Christmas Eve's sofa, the player in Santa's place, the kept gifts and the recorded laugh

Unreal: `tools/unreal-engine/tests/test_santa_life.py` (PIE `-WithRhi -WithSound`, real time, bridge marker
`santa-2710-fixture`), all 13 checks green (`result.json`); `tests/test_santa.py` (#2710's test, `-FixedFps 20`) green
after the change. Web: the real page at the same civil times (`web-state.json`: Santa's state and `sofa.spots[i].taken()`).

- `pair3057-his-seat.jpg`: 24 December 15:30 with the player on Santa's seat (left web, from the TV's side; right Unreal,
  the seated view): he stays away on both.
- `pair3057-beside.jpg`: the player on the next seat: he sits beside the player on both.
- `pair3057-asleep.jpg`: 18:00 with the player up: he sleeps; the web reserves all four sofa spots, Unreal parks all four
  (`whole_sofa_taken`, `no_seat_while_asleep`).
- `pair3057-restart.jpg`: Unreal before (left) and after (right) a restart: the gift held wrapped is back in the hand, the
  opened toy put down is back at the same point and turn (`gifts_restored`).
- `recorded_laugh`: the mixer, ambience at 0, is silent before and peaks at 0.22 (RMS 0.022) over a greeting.

Not covered here (moved to #3239): breathing, head turns, waving, sips, blush, the speech bubble, the hand's five
places, E via the hand and a late-join test. The clip stays a still (decision in `docs/development/unreal.md`).
