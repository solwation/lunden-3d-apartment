# Tejpade teckningar håller sig undan från lapparna på kylen · #3074

Webben (`src/posters.js` `overNote` och `reserved`, #340) godtar inte en plats där teckningens rektangel skulle täcka
ändringslappen eller ärendelapparnas yta. Unreals `BPC_LundenDrawings` gör nu samma prov (`OverNote` i `drawing_hand.py`):
inom 8 cm i djup och med överlappande rektanglar, ändringslappen med webbens halva storlek 10 × 13 cm och ärendelapparna
med hela 3 × 4-blocket så länge de sitter uppe.

`tools/unreal-engine/tests/test_drawing_notes.py` (PIE, -WithRhi, en egen tabell med 12 lappar i
`-LundenTodoBridge=`) med ett ritat ark i handen:

| Prov | Resultat |
|---|---|
| Kylen, strax under lapparna (arket skulle nå 5 cm upp över dem) | nekas (`OverNote`), ingen förhandsbild |
| Kylen, 6 cm under lapparnas yta | godtas, förhandsbilden syns |
| Frysen, strax under ändringslappen | nekas (`OverNote`) |
| Kylen, samma ställe som första provet, utan lappar (ingen tabell) | godtas |

| Strax under lapparna: ingen förhandsbild | Längre ned: förhandsbilden syns |
|---|---|
| ![nekas](fridge-near-notes.png) | ![godtas](fridge-below-notes.png) |

![Strax under ändringslappen: ingen förhandsbild](freezer-near-note.png)

Avvikelse: webben krymper ärendelapparnas yta till de lappar som visas. Här är ytan hela blocket, vilket ger samma resultat
med 12 eller fler öppna ärenden (det vanliga).
