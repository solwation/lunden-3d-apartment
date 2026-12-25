# Skytten och huvudträffen i egen träff, och flera ryck samtidigt (#2348)

Windows, Unreal 5.8.4, dolt, utan ljud och med fast steg på 20 bilder/s (`run-tests.ps1 -WithRhi -FixedFps 20`).
Webbsidan: `avatar-held.html?key=self-head-left` och `key=self-twice-left` (`capture-avatar-held.cjs`), speglad i sidled
som en spegel visar den. Unreal: `tests/test_self_hit.py` framför hallspegeln med ljussabeln i handen och den andra
spelaren till vänster.

- `web-mirror-head-left.png` / `unreal-mirror-head-left.png`: en huvudträff från vänster, 0,1 s efter: huvudet vrids och
  lutar bort från skytten, överkroppen nästan inte alls.
- `web-mirror-twice-left.png` / `unreal-mirror-twice-left.png`: två kroppsträffar från vänster med 0,1 s mellanrum: rycket
  blir större än av en träff.

Launcherns `hurt`-rad bär nu rummets skytt (`by`) och huvudträff (`head`); en äldre rad utan dem räknas fortfarande.

Skillnader: bilderna i Unreal tas genom spegeln i hallen, webbens i en tom studio, och ögonblicket i Unreal är det första
steget över en tröskel, inte exakt 0,1 s. Spegelbildens sabel har den förenklade blå klingan (#3096).
