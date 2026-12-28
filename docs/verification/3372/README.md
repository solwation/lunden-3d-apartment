# Testbilder efter Nanite-strömning · #3372

Vyn `footpath` i `test_river_habitat.py` (öga `[-25546.8, 24149.87, -417.03]` cm, horisontell FOV 40°, 15 juli 13:00),
fångad med världen pausad. Strömningspoolen nollställdes till rotsidorna (`r.Nanite.Streaming.ResetStreamingPool`) precis
före första bilden; sedan en bild per tick.

| Bara rotsidor (som en bild inom ett tick) | Efter 3 tick |
|---|---|
| ![rotsidor](footpath-root-pages.png) | ![3 tick](footpath-3-ticks.png) |
| ![staket rotsidor](fence-root-pages.png) | ![staket 3 tick](fence-3-ticks.png) |

Undre raden: bara `paddock-fence` ritad. Staketet gav 4 283 pixlar med rotsidorna och 28 422 från tredje ticket. Hela bilden
ändrades inte mer upp till 120 tick (0 pixlar skiljer från tick 3 till 120).

`tools/unreal-engine/tests/capture_warm.py` fångar därför en ny vy över 20 pausade tick innan den riktiga bilden tas.
Samma vy fångas inte om. Hjälpen loggar `LUNDEN_CAPTURE_WARM` med tiden per vy.

Kontroller (`run-tests.ps1 -WithRhi`, checkout på `main` a5f46aca5, import från CI-export c210ae3c4):

| Test | Resultat | Strömmade vyer | Tillagd tid |
|---|---|---|---|
| `test_river_habitat` | grön, staketet helt i `unreal-footpath.png` | 3 | 1,1 s (förut 3 × 90 tick) |
| `test_squirrel_trees` | grön | 2 | 0,9 s |
| `test_gulls` | grön | 3 | 1,1 s |
| `test_river_fish` | grön | 9 | 2,9 s |
| `test_small_birds` | grön | 5 | 1,5 s |
| `test_paddock_ponies` | grön | 5 | 1,6 s |

Varje strömmad vy tog 0,25–0,6 s; ett test fick 0,9–2,9 s längre körtid (testerna tar 2–3,5 min). Medan vyn strömmar är
världen pausad, så att en ponny, fågel eller fisk står kvar i samma ställning som när bilden skulle tas.
