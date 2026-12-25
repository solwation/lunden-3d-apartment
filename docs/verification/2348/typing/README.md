# "Skriver…" över spegelbilden medan man skriver i chatten (#2348)

Windows, Unreal 5.8.4, utan ljud och med fast steg på 20 bilder/s (`run-tests.ps1 -WithRhi -FixedFps 20`).
Webbsidan: `avatar-held.html?key=self-typing` (`capture-avatar-held.cjs`), speglad i sidled som en spegel visar den, med
samma atlas som spelet (`src/mirrortyping.js`). Unreal: `tests/test_mirror_typing.py` framför hallspegeln.

- `web-mirror-typing.png` / `unreal-mirror-typing.png`: chatten öppen och en tangent nyss tryckt. Bubblan "Skriver" med
  de tre prickarna står över huvudet och läses spegelvänd, som i en riktig spegel.
- `unreal-mirror-not-typing.png`: chatten stängd, ingen bubbla.

Kontroller (7 av 7): med stängd chatt finns bubblan men den är dold, syns bara i spegelns capture och sitter på
spegelfigurens rot på `GHOSTS.tagY + (tall − 1) × 1,8` m (200,1 cm). En tangent i den öppna chatten visar den. Efter
4,5 s utan tangent försvinner den, fast chatten är öppen. En ny tangent tar tillbaka den, och när chatten stängs går
den igen. Med en längre figur (195 cm) flyttas fästpunkten med (218,6 cm). `test_self_hit.py` (11 av 11) och
`test_peer_sway.py` (6 av 6) är gröna i samma editorsession.

Testet tar rummet som anslutet genom att läsa ett rumshuvud varje bildruta (som `test_help.py`). Tangenten anropar
widgetens `DraftChanged`, eftersom `SetText` från Python inte utlöser `OnTextChanged`.

Skillnader: i Unreal ser bubblan lite gråare ut och texten ljusare än webbens skarpa vita bubbla. Det är atlasen
utan mipmaps sedd genom spegelns capture och tonmappning (finputs, rad i #3097). Prickarnas fas kan skilja mellan
bilderna, eftersom båda följer klockan. Webbens bild är tagen i en tom studio, Unreals genom hallspegeln.
