# Windows 0.2.33 med startprogram 0.2.18 (#3447)

## Bygge

[Bygget](build-info.json) från [ace74bea4](https://github.com/solwation/lunden-3d-apartment/commit/ace74bea45920feeae288b7d0eabba9daebf2e15)
använder Unreal 5.8.4. Det innehåller #3441, #3445 och #3446. Granen i #3444 kom efter låsningen.
[Exportkontrollen](https://github.com/solwation/lunden-3d-apartment/actions/runs/52746182004)
godkände exporten från 645eb0abc med samma källhash. 104 filer, 14 022 noder och 591 källor.

Första importen visade inaktuella byggstämplar för ugnen, delade föremål och handens grepp om
14 flaskor. Alla tre resurserna byggdes om. De fyra källkontrollerna godkändes med elva varningar
för föremål som använder handikonen. Separat kompilering av fyra Blueprint-resurser gav inga fel
eller varningar. I den låsta kopian var 62 av 62 byggstämplar aktuella och 49 av 49 importprov
godkända. BuildCookRun gav inga fel eller varningar. Spelets körbara fil verifierades mot Epic.
[Startprogrammet](launcher-build.json) är samma signerade version som i 0.2.32.

## Grafik

DefaultEngine.ini i pakchunk0-Windows.pak hade SHA-256
`172c093fd1b813ae3080e35cbd362bfd183720c436d7a27107b70c329dc85ed3`.
Den anger DirectX 12 och både PCD3D_SM5 och PCD3D_SM6. Det paketerade spelet startade
med `-d3d12 -sm5` i en separat profil på NVIDIA RTX 3080. Processen laddade d3d12.dll
och D3D12Core.dll. När fönstret stängdes avslutades spelet med kod 0.
Provet bekräftar att läget kan starta på testdatorn. Den ursprungliga kraschen i #3441
har inte återskapats där.

![Kontroller i startmenyn vid prov med DirectX 12 och SM5](sm5.png)

## Signering och testinstallation

[Testkanalen](https://github.com/solwation/lunden-3d-apartment/actions/runs/52753749189)
och [den stabila kanalen](https://github.com/solwation/lunden-3d-apartment/actions/runs/52754276773)
fick var sitt signerat manifest. Samtliga 25 filers SHA-256 stämde. Nedladdningsproven
verifierade 54 unika objekt och 1 022 558 980 byte per kanal.

Den installerade testklienten gick från 0.2.32 med innehåll 34 till 0.2.33 med innehåll 35.
Startprogram 0.2.18 hämtade 537 562 474 byte. Aktivt manifest stämde byte för byte,
föregående installation var 0.2.32 och ingen uppdatering var väntande eller avvisad.
Testets pakchunk0-Windows.pak matchade paketet som använts för grafikprovet.
Simulerad uppdatering på den stabila kanalen lämnade den lokala installationen oförändrad.

![Välkomstmenyn efter testuppdateringen](trial-menu.png)

Fönstret stängdes normalt. Startprogrammet avslutades med kod 0.
PowerShell visade ingen numerisk slutkod för själva spelet i detta prov.
[Spelprov med publicerade klienter](https://github.com/solwation/lunden-3d-apartment/issues/2327) följer separat.

## Stabil version

[Windows 0.2.33](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.33)
blev stabil den 30 december 2026 kl. 13.16.04 UTC. [Publiceringsjobbet](https://github.com/solwation/lunden-3d-apartment/actions/runs/52757310983)
slutfördes kl. 13.16.06. GitHub angav därefter utgåva 503911298 som senaste version.
[De fyra nedladdade filerna](manifests.sha256) stämde byte för byte med de två provade manifesten
och deras signaturer. stable-download.mjs kontrollerade installationsfilen och uppdaterade båda länkarna.
