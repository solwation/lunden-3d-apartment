# Grillad kyckling och smarta högtalare (#2876)

![Statistikmenyn efter en PIE-omstart](unreal-statistik-hogtalare.png)

Bilden visar statistikmenyn i Unreal efter en PIE-omstart, med den nya raden "Frågat de smarta högtalarna" (värdet 2
sattes upp av provet). Den grillade kycklingen har ingen egen rad på webben, så den syns bara som poäng och i räknaren.
Minustecknet i "Avdrag" visas som en tom ruta; det fanns före ändringen (#3097).

Körda kontroller (renderade): `test_stats` (65 av 65 kontroller, raden även efter omstart), `test_score`, `test_grill`
(66 av 66, `grilledChicken` räknas en gång vid gyllene, behålls och räknas inte igen efter omstart),
`stats-contract.mjs --check` och `score-contract.mjs --check`.
Inte provat: kyckling som blir gyllene i ugnen (samma kod som grillen), och spel i ett paketerat bygge.
