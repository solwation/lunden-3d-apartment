# #2340: the drawing fills the hand

`windows-hand.png`: Windows, UE 5.8 PIE (viewport crop, game clock at night). The sheet is in the hand, a fruit is
under the crosshair; taking it says "Lägg ifrån dig det du håller först" and another inventory place says "Lägg ned det
du håller först".

`test_drawing_preview` (`-WithRhi`) passed: no take, place selection or wheel with the sheet in the hand; E at the desk
puts it back and the same fruit can then be taken. `test_inventory` passed. Incremental `sync-import.ps1` passed.
Not run: `DrawingCloudTests` (launcher harness), and the web's F (furniture toggle) has no Unreal counterpart.

## Fixed things (second part)

The billiard cue, the christmas parcel and picking up a cat now see the drawing too, as do the other fixed things that
only looked at `Held` (list in `docs/development/unreal.md`). `test_drawing_preview` passed: with the sheet in the hand
no cue, no parcel and no cat; after putting it back all three answer. `test_inventory` passed. No picture: the view
does not change.
