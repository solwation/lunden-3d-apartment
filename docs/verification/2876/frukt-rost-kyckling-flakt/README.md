# Frukt, rostningar, kycklingbitar och köksfläkten (#2876)

![Statistikmenyn efter en PIE-omstart](unreal-statistik-rost-kycklingbitar.png)

Bilden visar statistikmenyn i Unreal efter en PIE-omstart, nedskrollad till köksraderna: "Rostningar i brödrosten 1"
och "Kycklingbitar uppätna 3" (värdena sattes upp av provet). "Frukt uppäten" står högre upp, efter "Fiskpinnar
uppätna", och "Köksfläkten på" längre ned, efter "Grillen tänd"; båda kontrolleras som text av provet.

Frukt (`build_fruit.py`), brödrosten (`build_toaster.py`) och kycklingbitarna (`build_chicken_pieces.py`) räknade redan;
bara raderna är nya. Köksfläkten (`oven_hood.py` `UseHood`) räknar `hood` när den slås på, inte när den stängs av, som
`main.js`. Poängen för `hood` (3 första gången, sedan 0,2) kommer ur poängkontraktet.

Körda kontroller (renderade, realtid): `test_stats` 67 av 67 (fläkten på och av ger `hood` 1, de fyra raderna i webbens
ordning). Den första körningen föll på "up and down count two stair trips" (orört av ändringen) och fläktprovets
returvärde: `UseHood` svarar `Used = False` när fläktljudet inte startar, som utan ljudenhet (`-nosound`); provet läser
nu `HoodOn`. Andra körningen gick igenom helt. Dessutom `stats-contract.mjs --check` (40 medaljer, 75 rader),
`score-contract.mjs --check`, `graph-literals.test.mjs` och `changelogtest.cjs`.
Inte provat: att äta frukt, rosta och bryta kycklingbitar genom spelet i samma körning (deras egna prov täcker räkningen).
