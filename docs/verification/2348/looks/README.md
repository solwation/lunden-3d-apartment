# Kroppsbyggnad, hårlängd och ålder i Unreal (#2348)

Windows, Unreal 5.8.4, dolt. Webbens bilder kommer från `avatar-looks.html` (`capture-avatar-looks.cjs`), Unreals från
`tests/capture_avatar_looks.py` med koderna i `Saved/avatar-looks-shots.txt`. Kameran är densamma: 4,2 m framför
figuren och 600 × 800. Bakgrund och ljus skiljer sig, eftersom webben visar en tom sida och Unreal en provnivå med sol.

| Kod | Vad | Webb | Unreal |
|---|---|---|---|
| `310231011177k4` | kvinna, medel, långt hår | `web-310231011177k4.png` | `unreal-310231011177k4.png` |
| `310231011177k0h8q100` | mycket smal, längsta håret, ålder 10 (vitt hår och skägg) | `web-…k0h8q100.png` | `unreal-…k0h8q100.png` |
| `410231011177d2h1q70` | trådens gamla bygge 2 (kraftig), kort hår, ålder 7 | `web-…d2h1q70.png` | `unreal-…d2h1q70.png` |
| `012340100k4` | man, medel, kort hår | `web-012340100k4.png` | `unreal-012340100k4.png` |
| `012340100k8q50` | mycket kraftig, ålder 5 | `web-012340100k8q50.png` | `unreal-012340100k8q50.png` |

Kontroller:

- `avatar-looks.mjs --check`: 4000 slumpade utseenden, 16 prov och 114 000 menyval stämmer med webben (28 val, 190 värden).
- `avatar-parts.mjs --check`, `avatar-life.mjs --check`: stämmer. Morfmålen interpoleras exakt mot webbens
  `bodyOffset` i alla nio steg (största fel 1e-17 m).
- `test_avatar_looks`: 16 koder åt båda hållen med 55 fält, och 21 utseenden har webbens morfvikter och ålder (`AgeA`, `AgeB`).
  Delarna har de morfmål som exporten skrev, och `M_LundenLook` har användningsflaggan för morfmål. Spegeln, menyn och
  en omstart fungerar i spel.
- `test_avatar_choices`: 28 val sätts i spel med menyns egen knapp, och den egna kroppen, spegeln och en annan spelare bär samma kod.
- `test_self_hit` och `test_peer_sway`: klarade. I `test_peer_sway` ändrar svängningen 1453 bildpunkter mot 240 i brus.

Fel som hittades och rättades: `M_LundenLook` saknade `used_with_morph_targets`. När bygget alltid är aktivt ritades
alla delar med standardmaterialet, och figuren blev grå. Det syntes i `test_peer_sway`, som först misslyckades
(85 mot 37 i brus).

Avvikelser: armarna hänger lite längre ut från kroppen i Unreal, liksom före ändringen (Unreals vilopose). Åldersrynkorna
i ansiktet (webbens `scAge`) följer inte med. Strånas fas är inte webbens hash, så samma ålder blir grå i andra strån.
Axlarnas och höfternas utbredning är en förskjutning i bindposen, så en lyft arm bär den lite snett.
