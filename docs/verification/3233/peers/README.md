# #3233: spindeldräkten på andra spelare

- `unreal-suit-close.jpg`: två andra spelare med `sp` i Unreal (PIE), den tredje utan dräkt bakom.
- `unreal-suit-back.jpg`: samma spelare bakifrån.
- `web-suit.jpg`: webbens figur med dräkten (`capture-avatar-looks.cjs … CODE:suit`), annan kamera och annat ljus.

`test_spider_peers` (PIE, `-WithRhi`): dräkten på figurernas delar och bara på dem, kvar när utseendet byts, egna kläder
efteråt, och egen rad 18 med dräkten på och nedlagd. Alla sju kontroller gröna.

Inte provat: dans samtidigt med dräkten (raden 19) i PIE, två spel genom en riktig server, och den paketerade versionen.
Startprogrammets `sp` åt båda håll var redan provat (`PlayerBridgeTests`, be3f6f3b) och är oförändrat.
