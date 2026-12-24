# #2353: Klossars topplista på skärmen i Unreal

Webbens stoppade Klossar (start och "Slut!") lägger ett mörkt lager över brädet och visar "Topplista" till höger
(`drawBlocks`/`drawTopList`). Unreal visade bara det egna rekordet. Nu ritas samma överlägg, med rummets delade lista
när den har kommit, annars profilens egna omgångar (`DrawRounds`, som Meteoriter redan använder).

| Bild | Vad den visar |
|---|---|
| `web-slut.png`, `web-start.png` | Webbens `drawBlocks` på samma 512 × 299 duk (Lime), samma poäng. |
| `unreal-slut.png` | Unreals skärmduk efter en avslutad runda: omgången finns i listan. |
| `unreal-start-efter-omstart.png` | Samma profil efter att PIE startats om: båda omgångarna läses tillbaka. |
| `unreal-rum-efter-omstart.png` | Samma startbild i spelkameran (fov 34). |

Avsedda eller mindre skillnader (#3097): Unreal vänsterställer texten och behåller "Rekord" och tangentraderna;
raderna saknar porträtt och namn i den lokala listan (samma som Meteoriters kort); webbens nedtonade sidopanel
(Nästa/Poäng) ritas inte.

## Kontroller (Unreal 5.8.4, `-WithRhi -FixedFps 20`, ej paketerat bygge)

- `test_clubhouse_blocks`: godkänt. Ordinära tangenter, en runda till slut, listan har en rad på skärmen; efter
  omstart av PIE läses `[181, 136]` tillbaka och två rader ritas ([result.json](result.json)).
- `test_lime_screens` (regression): godkänt; åskådarbilden av Klossar och Meteoriter med delad lista och återanslutning.
- `node --test tools/unreal-engine/tests/game-catalogue.test.mjs`: 4/4 (katalogens källhash för `src/config.js` uppdaterad).

Inte provat: den delade listan för Klossar mot en levande Worker i detta steg (inläsningen är gemensam med Meteoriter,
som `test_lime_screens` täcker).
