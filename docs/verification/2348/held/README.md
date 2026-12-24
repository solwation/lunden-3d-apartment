# Saker som andra spelare håller (#2348)

Bas: `905fcf847` med den här delen. Windows, Unreal 5.8.4, dolt och utan ljud.

- `node tools/unreal-engine/avatar-held.mjs --check`: 33 kategorier stämmer med webben.
- `test_peer_held.py` (`run-tests.ps1 -WithRhi`): godkänt. Åtta till tio kategorier av alla bärsätt: saken sitter vid
  handen (inom 0,4 cm från sitt läge), handlederna når webbens mål inom 0,1 cm (hängande arm undantagen: Unreals arm är
  kortare än målet, cirka 10 cm), tvåhandssaker tar båda armarna, harpunen följer blicken 35 grader, ficklampan sitter i
  handen och en tom hand släpper.
- `test_avatar_idle.py` (`-WithRhi -FixedFps 20`): godkänt, med den nya regeln att en hållen kopp tar höger arm. Utan fast
  bildtakt (8 bilder/s) hann den första vilogesten inte ritas.

Bilderna `web-held-*` kommer ur `avatar-held.html` (neutral studio), `unreal-held-*` ur spelprovet vid ån. Samma
utseendekod, olika bakgrund, ljus och kameravinkel.

Inte provat: två riktiga spelklienter. Inte porterat: lutningen under en tung sak, fingrarnas grepp, saken i spegeln och
det Windows-spelaren själv håller (utöver ficklampa, nöt och kö).
