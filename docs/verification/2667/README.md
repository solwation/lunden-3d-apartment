# #2667: Hittad and counted actions in the Unreal Djurbok

Windows Unreal 5.8.4-58902052 (Release-5.8), D3D12 PIE with `-RenderOffScreen`, OLW-B-W11, on the normal map `L_Lunden`,
15 June 13:00, clock stopped, no rain. Base revision and web revision `92ce4159` (origin/main at the start; the web's
`src/bestiarystore.js` `record`, `src/paddock.js` `pet`, `src/cat.js` `pet` and `src/catbinder.js` unchanged since).
The imported export is `fe8fe596` (no export source changed: `build_bestiary.py` and `bestiary_ui.py` are builders).

Checks:

- `build_bestiary.py` and `build_bestiary.py --check`: exit 0, `LUNDEN_BESTIARY_OK ... 38 cards 52 watched tags 76b6120f3ca0b52c`.
- `tests/test_bestiary_found.py` (`result.json`, automation result Success, 15 checks): every pat is the real E press.
  Zoey: one pat makes `pony:Zoey` seen and found with `pet` 1, recorded 0.14 s after the press; a second E during the
  pat (the web renews it without counting) leaves `Pets` 1 and the count 1; a fresh pat after she walked on counts 2,
  still one row. The indoor cat behind a real door (figure `siames`): one pat finds `cat:siames:siames:adult`, `pet` 1.
  The save equals the live book at once. The book: "Hittad · Klappningar: 2" and "Hittad · Klappningar: 1", seen-only
  cards "Sedd", count line "Sedda djur: 4 av 38 · Hittade: 2 av 38". PIE started again: the same profile, the same
  collection after three observe ticks (nothing counted twice), the same book lines. Profile B (switched with the
  ordinary player selector): no seen or found card, "Hittade: 0 av 38"; A's save unchanged. Saves isolated
  (`save_isolation.py`).

Images: `pony-pat.png` (the pat on Zoey), `cat-pat.png` (the pat on the indoor cat), `profile-a-found.png` (Zoey found,
Princess only seen), `profile-a-found-cat.png` (the indoor cat's card found), `restart-found.png` (after the restart),
`profile-b-book.png` (profile B's book).
