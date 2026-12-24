# #2355: what a catch counts in Unreal

The web's `main.js` `onCatch` / `onCooked` / `fishQuest.pay`, ported: the species' Djurbok card records the catch and the
longest length, a catch cooked through counts `fishCooked`, and the finished quest counts `fishQuest` (score total).

- `unreal-bestiary-catch.png`: the Mört card after two catches: "Fångster: 2", "Längsta fångst: 15 cm".
- `unreal-quest-badge.png`: a fried catch taken out of the pan: the quest's badge.

Checks (5.8.4, PIE with RHI, editor viewport shots): `tests/test_fish_quest.py` passed (card after one and two catches,
`fishCooked` 0 while raw, then 1; score +154 = 4 + 150; the same counts and card after a restart) and
`tests/test_bestiary_found.py` passed (`-d3d12`; the book's other cards unchanged). Not checked: a packaged build, and a
catch on a grill (the same `cooking` step as the pan). The harpoon's catch is not part of this.
