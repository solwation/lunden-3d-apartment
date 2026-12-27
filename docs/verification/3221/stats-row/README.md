# Statistikraden "Klipp sedda på laptopen" i Unreal (#3221)

Laptopens klippflöde räknar redan varje klipp som `clips` ([klippflödet](../tube-feed/README.md)). Nu visar statistikfönstret också webbens rad **📱 Klipp sedda på laptopen**, på samma plats som på webben: efter "Tv / dator på" och före "Frågat de smarta högtalarna". `stats-contract.mjs` läser raden och `main.js`-regeln `l.onClip = (key) => bump('clips', 1, key)` från webben, och `build_stats.py` byggde om `BPC_LundenStats` och dess widgetar. Bygget använde CI-exporten `ab8ca655e2de502a` på `main` 3c69926d.

## Verifiering

- `node tools/unreal-engine/stats-contract.mjs --check` och `score-contract.mjs --check` gick igenom.
- `build_stats.py` gav `LUNDEN_STATS_OK` (40 medaljer).
- `test_stats.py` (renderad PIE) kördes två gånger. Båda gångerna visade spelare B:s rader `Tv / dator på   0`, `Klipp sedda på laptopen   3` och `Frågat de smarta högtalarna   2` i webbens ordning, och kontrollen blev grön ([resultat](result.json), [med -FixedFps 20](result-fixedfps.json)).
- I varje körning föll en annan tidskänslig kontroll som inte hör till raden. Med `-FixedFps 20` föll "time in the flat". Utan `-FixedFps` föll "the garage and the lift count as rooms". Båda är tillagda som #3355.
