# Windows 0.2.32 med startprogram 0.2.18 (#3439)

[Version 0.2.32](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.32) blev stabil den 30 december 2026 kl. 10.40.09 UTC.
[Publiceringsjobbet](https://github.com/solwation/lunden-3d-apartment/actions/runs/52732424121) slutfördes kl. 10.40.12.
GitHubs senaste utgåva hade därefter id 503739749. Båda manifesten och deras signaturer hämtades på nytt.
[Alla fyra filer](manifests.sha256) var byteidentiska med de provade filerna.
Verktyget stable-download.mjs kontrollerade installationsfilen och uppdaterade länkarna i webbmenyn och README.

## Bygge och signering

- Föregående stabila version 0.2.31 byggdes från 004615237 och publicerades den 29 december kl. 08.56.55 UTC.
- [Bygget](build-info.json) använde Unreal 5.8.4 och [exporten](https://github.com/solwation/lunden-3d-apartment/actions/runs/52709116723)
  från e12312f009f5a30814e9afb5f7aedd123908cbba. 104 filer, 14 001 noder och 590 källor. Alla 49 importkontroller godkändes.
  BuildCookRun gav inga fel eller varningar. Epic-filen verifierades. [Tolv tidigare saknade resurser](proof.txt) finns i paketen.
- [Startprogrammet](launcher-build.json) klarade 67 tester. [Signeringen](https://github.com/solwation/lunden-3d-apartment/actions/runs/52716823848)
  gav giltig Authenticode med tidsstämpel för Svep Design Center AB.
- [Testkanalen](https://github.com/solwation/lunden-3d-apartment/actions/runs/52728749189) och
  [den stabila kanalen](https://github.com/solwation/lunden-3d-apartment/actions/runs/52729278717) har var sitt signerat manifest.
  Alla 29 filer i utgåvan matchade lokala SHA-256. Nedladdningsprovet verifierade 54 objekt och 1 022 080 182 byte per kanal.

## Installerad uppdatering

Lunden-Test uppdaterades från 0.2.31 med innehåll 33 till 0.2.32 med innehåll 34.
Startprogrammet uppdaterades till 0.2.18. Spelinnehållet krävde 23 ändrade filer, 537 599 237 byte.
Startprogrammet stämde byte för byte med den signerade filen. Aktivt manifest stämde och inga väntande eller avvisade uppdateringar återstod.

![Välkomstmenyn efter uppdateringen](trial-menu.png)

Fönstret stängdes normalt. Startprogrammet avslutades med kod 0. PowerShell visade ingen numerisk slutkod för själva spelet.
Den stabila installationen kontrollerades med simulerad uppdatering och hade oförändrad state.json.
Spelprov följs i [#2327](https://github.com/solwation/lunden-3d-apartment/issues/2327).
Fickikonerna i 4d54187d9 tillkom efter låsningen. Den rapporterade D3D11-kraschen följs i [#3441](https://github.com/solwation/lunden-3d-apartment/issues/3441).
