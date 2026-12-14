# #2841: two players' saved homes through a real Windows update

2026-12-14/15 on OLW-B-W11. The signed Windows 0.2.18 (content 20) was installed in an isolated folder and updated to the signed 0.2.19
(content 21) from the stable releases' manifests, by the signed launcher's own `UpdateStore` (`packaged-furniture/harness`: `install` with each
release's `lunden-manifest.json`). The launcher's window and Apply button were not used. The game ran offline with `run.sh`, `KEEP=1` and
scripted keys; the profile is synthetic. Only the players' standing place was set in the save files between sessions (`place_save.py`).

| Step | First player | Second player (created in 0.2.18's Byt spelare) |
|---|---|---|
| 0.2.18 | apple in the inventory, another apple in the hand, banana moved to the rug ([picture](first-0.2.18.jpg)) | apple in the inventory, TV remote in the hand, banana moved elsewhere on the rug ([picture](second-0.2.18.jpg)) |
| Update | all five `.sav` files byte-identical before and after ([SHA-256](sha256-0.2.18.txt)) | same |
| 0.2.19 | same hand and inventory ([picture](first-0.2.19.jpg)) | same ([picture](second-0.2.19.jpg)) |
| Återställ hemmet as the first player | empty hand, fruit back in the bowl, starts at START ([picture](first-after-reset.jpg)) | file unchanged by the reset; hand and inventory as before ([picture](second-after-reset.jpg)) |

0.2.19 writes the second player's file again when that player plays: the bytes up to the end of the moved things and the hand are the
same, new fields follow after them. The moved bananas are checked in the save files, not in the 0.2.19 pictures.

Keys: the menu's rows with Down, the dialogs with Tab past the menu's remaining rows (the focus stays behind the dialog, #3125).
Posted mouse clicks do not press Slate buttons, which need the real pointer over them.
