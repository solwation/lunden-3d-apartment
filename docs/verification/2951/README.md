# #2951: Ponnyernas läten, andedräkt och hagens höga gräs i Unreal

Kontrollerat på Windows Unreal 5.8.4 med en lokal export av ändringen (`export-world.mjs`, alla zoner) och en fullständig
`sync-import.ps1` (`LUNDEN_SYNC_IMPORT_OK`).

- `tests/test_pony_voice.py`, D3D12 PIE (`-WithRhi -FixedFps 20`): passed 1, failed 0. Resultatet finns i [test-result.json](test-result.json):
  - gräset står i hagen med 8 502 tovor;
  - 8 s bete betar ner de 11 tovorna vid mulen från 11,0 till 0,0;
  - grässlitet hörs 5 gånger på 8 s (webbens intervall är 1,1–2,1 s);
  - ingen andedräkt syns vid 15 °C, och ingenting hörs på 60 m avstånd;
  - hovslagen hörs 8 gånger på 4 s när hon går;
  - en hälsningsfnysning kommer när hon blir nyfiken och tittar på besökaren;
  - vid −5 °C blåser hon ut sex puffar vid mulen, 54 cm från huvudbenet, som webbens punkt. Det sker 3 gånger på 8 s.
- [pony-voice-compare.json](pony-voice-compare.json): `tests/pony-voice-browser.cjs` renderar webbens `ponySound` och
  `sfx.nicker` offline i Chromium. `tests/pony-voice-compare.py` jämför dem med de bakade ljuden. Alla fem ljud ligger
  inom 1,5 dB i RMS, med kuvertkorrelation ≥ 0,98 och spektral tyngdpunkt inom 15 %.
- `node --test tools/unreal-engine/tests/paddock.test.mjs` och `node --test tools/ponysoundtest.mjs` gick igenom.

Bilder:

- `unreal-grass-before-grazing.png` och `unreal-grass-after-grazing.png`: Zoey betar på en sommarmiddag, före och efter 8 s.
- `unreal-breath-cold.png`: Zoey i sitt bås en vintermorgon med täcke. Andedräkten syns vid mulen.
- `web-cold-morning.png`: webbens bild från #2188 (`b0fb6260`), med andedräkt och gräs.
