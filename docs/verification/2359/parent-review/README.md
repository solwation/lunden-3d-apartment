# Föräldragenomgång av G20: jul, nyår och tomtens besök (#2359)

Genomgången gjordes 2026-12-26 på `main` `055a365f0` med en lokal webbexport av samma revision och en full
`sync-import.ps1` (47 av 47 slutkontroller). Webbens säsongskod (`src/christmas.js`, `src/newyear.js`, `src/santa*.js`,
`src/fireworks.js`, `src/xmastree.js`) är oförändrad sedan barnärendena levererades, så deras webbilder gäller fortfarande:
[#2709](../../2709/README.md) (nyår) och [#2710](../../2710/README.md) (julafton).

## Hittat och rättat

- **Tomten och nyårsfirandet försvann efter en synk.** `build_interaction.py` bygger om `Level_l1007_interaction` från
  importen. `build_santa.py` och `build_new_year.py` hoppade över sig själva när klassen var aktuell, så nivån saknade
  `santa:l1007` och `new-year:l1007` (bekräftat i editorn: 0 aktörer). Nu räknas klassen som aktuell bara när nivån har
  sin enda aktör, och `--check` fäller samma fall.
- **Fåtöljhörnet har fem delar.** Boken på sidobordet följer bordet ut ur rummet i december (som på webben). Proven
  väntade sig fyra.
- **`test_seasons.py` kollade för tidigt.** Världsklockan ger Sky sitt datum efter BeginPlay och säsongskomponenten
  följer vid nästa `ClockTick` (0,25 s). Provet väntar nu på att komponenten har samma datum som Sky.

## Prov (PIE, `-WithRhi`, en editor per prov)

| Prov | Resultat |
| --- | --- |
| `test_seasons.py` | alla datum och dagens läge stämmer (26 december: gran framme, hörnet borta, snögubben ute). Automationen säger ändå Fail på ett körfel i `BPC_LundenDrawings` (eget buggärende). |
| `test_season_world_clock.py` | godkänt: 30 november, 1 december, nyårsnatten, återöppning 6 januari, 7 januari |
| `test_new_year.py` | 24/24 |
| `test_new_year_glasses.py` (`-WithSound`) | 16/16 |
| `test_new_year_shared_toast.py` | 9/9 |
| `test_santa.py` (`-WithSound -FixedFps 20`) | 33/33 |
| `test_santa_life.py` (`-WithSound`) | 13/13 |

`test_santa.py` utan fast bildfrekvens gav 2 underkända av 39 (`watch_link`, `tv_e_again`: E räknades två gånger)
när datorn var hårt belastad (3–9 fps). Med `-FixedFps 20`, som provets dokumentation anger, gick alla igenom.

## Bilder (Unreal, samma revision)

| Bild | Visar |
| --- | --- |
| [unreal-nov30-corner.jpg](unreal-nov30-corner.jpg) | 30 november: fåtöljhörnet med boken på sidobordet |
| [unreal-dec1-tree.jpg](unreal-dec1-tree.jpg) | 1 december: granen, hörnet och boken borta |
| [unreal-jan7-corner.jpg](unreal-jan7-corner.jpg) | 7 januari: hörnet tillbaka |
| [unreal-newyear-cheer.jpg](unreal-newyear-cheer.jpg) | "Gott nytt år! 2027" på vardagsrummets TV |
| [unreal-newyear-fireworks.jpg](unreal-newyear-fireworks.jpg) | fyrverkerierna från gården |
| [unreal-santa-sitting.jpg](unreal-santa-sitting.jpg) | julafton 15.30: tomten i soffan |
| [unreal-santa-gift.jpg](unreal-santa-gift.jpg) | gåvan i handen efter hälsningen |
