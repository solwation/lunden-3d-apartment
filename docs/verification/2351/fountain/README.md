# #2351: drickfontänen vid fotbollsplanen (Unreal)

Vald del: webbens direkta klunk ur fontänen (`src/footballlife.js`), som saknades i Unreal.

- `unreal-fountain.png` / `web-fountain.png`: strålen under en klunk, samma plats och vy (webbilden är dukens
  600x390, utan HUD; `capture-football-fountain.cjs`, `eyeAboveFootCm` 169.9).
- `result.json`: `test_football_fountain.py` (dold PIE, D3D12, `-WithRhi`), 10/10: ledtexten, strålen, ett vatten
  i statistiken efter 1,2 s, 5 s väntan, avbrott när man går iväg, full hand och utom räckhåll.
- `test_football_air.py` (fotbollens fysik, E, skott och nick) går igenom med `-FixedFps 30` efter ändringen. En körning i
  realtid föll på nickens fart (798 mot minst 799 cm/s, luftmotstånd under några bildrutor innan avläsningen).

Inte provat: ljudet (klunken) hörs inte i ett tyst prov, handkontrollens X och ett paketerat spel. Ledtexten visas på
fotbollstavlan (webben visar den vid hårkorset).
