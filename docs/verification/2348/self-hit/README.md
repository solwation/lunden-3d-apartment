# Spegelbilden rycker till vid träff och visar sabelhugget (#2348)

Windows, Unreal 5.8.4, dolt, utan ljud och med fast steg på 20 bilder/s (`run-tests.ps1 -WithRhi -FixedFps 20`).
Webbsidan: `avatar-held.html?key=self-stand`, `key=self-hit-left` och `key=self-swing` (`capture-avatar-held.cjs`),
speglad i sidled som en spegel visar den. Unreal: `tests/test_self_hit.py` framför hallspegeln med ljussabeln i handen och en
annan spelare med Nerf-blaster till vänster.

- `web-mirror-stand.png` / `unreal-mirror-standing.png`: spegelbilden står med sabeln i höger hand.
- `web-mirror-hit-left.png` / `unreal-mirror-hit-left.png`: en träff från vänster, 0,1 s efter: överkroppen och huvudet
  böjer sig åt höger, bort från skytten.
- `web-mirror-swing.png` / `unreal-mirror-swing.png`: mitt i sabelhugget: högerhanden sveper över kroppen och sabeln vrids
  med.

Kontroller (7 av 7, två körningar): sabeln tas och spegelbilden håller den; stilla utan utslag; träff från vänster böjer spegelbilden och
den egna kroppen lika åt höger (överkroppen 12,2°, huvudet 9 cm åt sidan) med grimas, och allt är tillbaka efter en
sekund; utan beväpnad spelare blir det en träff framifrån (överkroppen viker sig 17,2° framåt, huvudet slår bakåt); ett
vänsterklick ger hugget i spegeln (SwingSw upp till 0,98, handen flyttar 45 cm och kommer tillbaka).

Skillnader: bilderna i Unreal tas genom spegeln i hallen, webbens i en tom studio. Spegelbildens sabel är den förenklade
modellen med fast blå klinga (#3079), medan sabeln i handen har den slumpade färgen. Huvudträffens ryck finns inte i Unreal (launcherns `hurt`-rad saknar `head`),
och skytten är närmaste beväpnade spelare i stället för rummets `by`.

I den här checkouten tar testet sabeln med handens `Take` i stället för E: `Level_klubbhus_popcorn` saknas i git, så
handens `RestoreHome` blir aldrig klar (rapporterat till dirigenten).
