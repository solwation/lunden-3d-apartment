# Den man själv träffar rycker till, med huvudet vid huvudträff (#2348)

Windows, Unreal 5.8.4, dolt, utan ljud och med fast steg på 20 bilder/s (`run-tests.ps1 -WithRhi -FixedFps 20`).
Webbsidan: `avatar-held.html?key=knock-head` (`capture-avatar-held.cjs`). Unreal: `tests/test_peer_knock.py`, den
andra spelaren från sin högra sida, som i [knock/](../knock/README.md).

- `web-head-front.png` / `unreal-head-front.png`: en huvudträff framifrån, när rycket är som störst: huvudet slängs
  bakåt, överkroppen rör sig knappt (jämför kroppsträffen i [knock/](../knock/README.md), där överkroppen viks).

Testet går också genom `BP_LundenNerf.OnHit` (rummets `hit`-rad) med oss fem meter framför figuren: huvudträffen ger
huvudets ryck utan överkroppens; kommer livsfallet (`lv`) först ersätts dess kroppsryck av huvudträffens; en
kroppsträff följd av sitt livsfall blir ett enda ryck. Launchern tar oss som skytt i `lv`-raden i två sekunder efter
rummets `hit` (`PeerLivesTests.OurHitMakesUsTheShooter`).

Skillnader: Unreal står på gräsmattan vid ån, webben i en tom studio; ögonblicket i Unreal är det första steget över
en tröskel, inte exakt 0,1 s.
