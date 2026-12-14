# Windows 0.2.19

Innehåll 21 och startapp 0.2.6. Windows-arkivet byggdes från `82990422b4ddf2c52153f3357316e6107936e93b` i en separat klon med fullständig LFS. Exporten kom från CI (`9d441fe4`, [exportkörning](https://github.com/solwation/lunden-3d-apartment/actions/runs/49108136847)) och var aktuell för den låsta revisionen: 73 filer och 12 309 noder. En full import utan LFS-lås lämnade arbetskopian ren (#3104). [Byggkvitto](build-info.json)

Startappen 0.2.6 signerades från `8083fd9c`. Inget i startappen har ändrats sedan dess. Tidigare försök föll i vilans utgång (#3109) och på inaktuella genererade filer (#3104, #3087). Båda är rättade i den här revisionen.

## Uppgraderingsprov

Test och stabil uppgraderades var för sig från signerad Windows 0.2.18 (innehåll 20, startapp 0.2.5). Varje kanal hämtade tre ändrade filer på sammanlagt 531 207 967 byte och återanvände 20 filer. Startappen bytte sig själv till 0.2.6. Båda kanalerna klarade två dolda D3D12-starter, profil- och sparfilsmigrering, återgång till föregående version och noll uppdateringsanrop offline. Den installerade startappen i testinstallationen öppnade menyn och sedan spelet i 1920×1080. [Testkvitto](windows-test-install.json) · [Stabilt kvitto](windows-stable-install.json) · [Fönsterprov](window-probe.json)

| Startmeny | Efter Spela |
| --- | --- |
| ![Startmenyn i Windows 0.2.19](menu.png) | ![Gården i Windows 0.2.19 efter Spela](game.png) |

Fönsterprovet visar 12 FPS, men den siffran begränsas av VSync i det dolda provfönstret och är inte spelets hastighet. Utan VSync gav samma installation 50–52 FPS på Lägsta med ett Quadro P620 ([#2753](../2753/README.md)).

## Publicering

Test och stabil verifierades mot signerade manifest. De fyra Linuxfilerna med manifest och signaturer behöll exakt samma byte. [Windowsutgåva](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.19)

Publiceringsjobbet gjorde 0.2.19 till senaste version. Alla manifest- och signaturfiler hämtades en gång till via senaste version och matchade kandidaten byte för byte. Installationsfilen hämtades anonymt och matchade startappens SHA-256 i det signerade stabila manifestet (`561ea2ee…ca09`). [Publiceringsjobb](https://github.com/solwation/lunden-3d-apartment/actions/runs/49282197097) · [Manifestens hashvärden](latest-manifests.sha256)

En fysisk handkontroll och flerspelarläget provades inte i det paketerade spelet.
