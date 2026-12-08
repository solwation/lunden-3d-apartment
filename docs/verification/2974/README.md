# Windows 0.2.17

Innehåll 19 och startapp 0.2.5. Windows-arkivet byggdes från `8685f27fa352dccbaa5b4974dc8e333f0025c621` i en separat klon med fullständig LFS. CI-exporten från `92ce4159` var aktuell för den låsta revisionen och täckte 69 filer, 11 977 noder och 68 importerade zoner. Importen skrev om två versionshanterade köksassets. De sparades åt sidan och klonen återställdes till originalfilerna för den låsta revisionen. Importgrinden passerade igen före paketeringen. [Byggkvitto](build-info.json) · [Signerat startappsbygge](https://github.com/solwation/lunden-3d-apartment/actions/runs/48068607110)

## Uppgraderingsprov

Test och stabil uppgraderades separat från signerad Windows 0.2.16 med syntetiska profiler. Varje kanal hämtade tre ändrade innehållsfiler på sammanlagt 428 659 170 byte och återanvände 20 filer. Den signerade byteshjälparen uppdaterade startappen från 0.2.4 till 0.2.5. Varje kanal verifierade två dolda D3D12-starter, sparfilsmigrering, profil och inställningar, den tidigare versionen som reserv och noll uppdateringsanrop offline. [Testkvitto](windows-test-install.json) · [Stabilt kvitto](windows-stable-install.json)

| Startmeny | Efter Spela |
| --- | --- |
| ![Startmenyn i Windows 0.2.17](menu.png) | ![Gården i Windows 0.2.17 efter Spela](game.png) |

## Handkontroll

Det paketerade spelet provades med den skriptade XInput-handkontrollen från #2815. Högerspaken tittade upp, ned och åt höger i rätt riktning. Vänsterspaken flyttade spelaren framåt. Upp och ned verifierades mot var taket respektive golvet hamnade i bilden.

| Högerspaken upp | Högerspaken ned |
| --- | --- |
| ![Kameran tittar uppåt](right-stick-up.png) | ![Kameran tittar nedåt](right-stick-down.png) |

## Publicering

Test och stabil verifierades mot signerade manifest. De fyra Linuxfilerna med manifest och signaturer behöll exakt samma byte som i 0.2.16. [Windowsutgåva](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.17)

Publiceringsjobbet kontrollerade alla fyra kanaler och gjorde 0.2.17 till senaste version. Alla åtta manifest- och signaturfiler hämtades en gång till via senaste version och matchade den verifierade kandidaten. Installationsfilen hämtades anonymt och matchade startappens SHA-256 i det signerade stabila manifestet. [Publiceringsjobb](https://github.com/solwation/lunden-3d-apartment/actions/runs/48122917603) · [Manifestens hashvärden](latest-manifests.sha256)
