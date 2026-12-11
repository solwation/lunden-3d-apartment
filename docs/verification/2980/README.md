# Windows 0.2.18

Innehåll 20 och startapp 0.2.5. Windows-arkivet byggdes från `013a4e9e9a4e4da295122140c0fc75cfdfd8de86` i en separat klon med fullständig LFS. CI-exporten `unreal-export-40624e939f18dd20` (från `bc6c1544`) var aktuell för den låsta revisionen och omfattade 69 filer och 11 977 noder ([exportkörning](https://github.com/solwation/lunden-3d-apartment/actions/runs/48743044272)).

Första bygget stoppades av releasegrinden. Importen hade skrivit om `BP_LundenCoffee` och `BP_LundenHob`, som i 0.2.17 (#2955). De omskrivna filerna sparades åt sidan och klonen återställdes till den låsta revisionen. Det andra bygget lyckades. [Byggkvitto](build-info.json)

## Uppgraderingsprov

Test och stabil uppgraderades var för sig från signerad Windows 0.2.17 (innehåll 19). Varje kanal hämtade tre ändrade filer på sammanlagt 430 787 930 byte och återanvände 20 filer. Startappen 0.2.5 var oförändrad. Båda kanalerna klarade två dolda D3D12-starter, profil- och sparfilsmigrering, återgång till föregående version och noll uppdateringsanrop offline. Den installerade startappen öppnade menyn och sedan spelet i 1920×1080. [Testkvitto](windows-test-install.json) · [Stabilt kvitto](windows-stable-install.json) · [Fönsterprov](window-probe.json)

| Startmeny | Efter Spela |
| --- | --- |
| ![Startmenyn i Windows 0.2.18](menu.png) | ![Gården i Windows 0.2.18 efter Spela](game.png) |

## Publicering

Test och stabil verifierades mot signerade manifest. De fyra Linuxfilerna med manifest och signaturer behöll exakt samma byte som i 0.2.17. [Windowsutgåva](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.18)

Publiceringsjobbet gjorde 0.2.18 till senaste version. Alla manifest- och signaturfiler hämtades en gång till via senaste version och matchade kandidaten byte för byte. Installationsfilen hämtades anonymt och matchade startappens SHA-256 i det signerade stabila manifestet (`5069f3c5…c5f1`). [Publiceringsjobb](https://github.com/solwation/lunden-3d-apartment/actions/runs/48758438822) · [Manifestens hashvärden](latest-manifests.sha256)

Handkontrollsprovet från 0.2.17 (#2815) upprepades inte, eftersom inget i handkontrollens väg har ändrats sedan dess.
