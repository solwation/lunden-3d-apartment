# #3595: the local figure's shader

Windows 11, i9-10900K, RTX 3080 (Direct3D 11), headless Chrome 159 at 1389×948, `?shot&time=13&weather=clear&month=6&day=20`, driven over CDP.

| | Before | After |
|---|---|---|
| CPU at 13 % before the "before" run, 40 % before the "after" run: first view | 55.5 s | 40.4 s |
| The same pair: longest block before the first view | 13.1 s | 1.9 s |
| Overloaded PC (56 % before the "after" run, 99 % before the "before" run), empty cache: longest block | 50.1 s | 5.0 s (the trees' shadow program of #3585, waiting in the queue) |
| Programs when everything is prepared | 665-670 | 348-355 |
| The figure's program alone, empty cache | 24 s | not compiled; in the suit about a seventh of that |

The overloaded pair did not run at the same load, so only the size of the difference counts. Frame times in play are not compared before and after:
"after" had 29-41 frames per second at full quality (flat, kitchen, street, yard), limited by the processor. The JavaScript heap is
unchanged, 570-660 MB.

- `before-suit.jpg`, `after-suit.jpg`: the mirror in the bathroom with the suit on (the lean shader).
- `after-mirror0.jpg`: Foundry's person in the same mirror.
- `before-selfdown.jpg`, `after-selfdown.jpg`: our own body from above. Before, the local figure still showed there while the person was built.
- `after-yard.jpg`: the yard.

Chrome and the shower glass reflect slightly flatter than before, as on phones: the room probe now stores the tone-mapped picture.
