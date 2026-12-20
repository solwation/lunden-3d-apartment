# #3067 verification: binoculars and the yellow letterbox

The port itself was delivered in #2897; #3067 reran its PIE test on main 80791c7f1.

- `test_mailbox` (PIE, `-WithRhi`, `-FixedFps 20`): passed 1, 33 of 33 checks ok (`result.json`).
- `pair-hatch-open.jpg`: the open hatch with the binoculars, web (from #2897) and Unreal.
- `pair-binoculars-4x.jpg`: the same view through the binoculars at 4x, web and Unreal. The Unreal run took place at
  the real clock's early morning, so its pictures are dark (the time of day, not a material fault).
- The web code (`src/mailbox.js`, `src/mailboxbody.js`, `src/binoculars.js`) is unchanged since #2897.
