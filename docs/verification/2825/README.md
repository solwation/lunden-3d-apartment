# Windows 0.2.16

Innehåll 18 och signerad startapp 0.2.4 byggdes från `9f7c7c4adf5efd810df8daa176a694b86c117f31` i en ny Windowsklon med `lfs.fetchexclude ""` och fullständig `git lfs pull`. På den revisionen var Unreal-exporten, Pages och startappens tester i Linux och Windows gröna. CI-exporten från `ec9f78b5` passerade `check-export.mjs` mot den låsta revisionen: 24 filer, 10 100 nod-ID:n och 399 källor. `release.ps1` körde den ordinarie importen med `-SyncImport`. Importgrinden godkände 23 zoner innan Unreal 5.8.4 kokade Shipping-arkivet med den verifierade Epic-motorn (15:15–16:02 UTC). [Källa, export och flöden](provenance.json) · [Byggkvitto](build-info.json) · [Signerad startapp](launcher-build.json)

## Signerade uppgraderingar

Test och stabil uppgraderades var för sig från signerad 0.2.15 med syntetiska profiler. Testkanalen låg i den ordinarie platsen för en testinstallation, som inte fanns före provet. Stabil låg i en separat provmapp. Provkoden är den hanterade koden ur den signerade startappen 0.2.4, körd av Windows egen .NET.

I båda kanalerna hämtades först startappen 0.2.4. Den riktiga signerade byteshjälparen från 0.2.3 bytte sedan ut startappen, och Windows godkände signaturen. Därefter hämtades tre innehållsfiler på sammanlagt 409 829 315 byte och 20 filer återanvändes. Två dolda, tysta D3D12-starter bekräftade versionen. Sparfil, `bUseVSync=True`, den migrerade gamla sparfilen och 0.2.15-reserven var oförändrade. Starterna offline gjorde inga anrop till uppdateraren. [Testkvitto](windows-test-install.json) · [Stabilt kvitto](windows-stable-install.json)

## Den installerade testkanalen

Den uppgraderade startappen 0.2.4 startade testkanalens spel med `--channel test --offline` på ett eget Windowsskrivbord med ljudet avstängt. Det vanliga skrivbordet var `Default` före och efter. Fönstret hette **Kv. Lunden Unreal L1007**, och båda ikonerna var identiska med startappens ikon. Det verkliga decembervädret syntes: det snöade vid kvällsljus. Bilderna togs med PrintWindow på ett skrivbord som inte visas, så bildfrekvensen i hörnet gäller inte ett vanligt spelfönster. [Fönsterkvitto](window-probe.json)

| Startmenyn | Efter Spela |
| --- | --- |
| ![Startmenyn i 0.2.16 med snöfall i bakgrunden](menu.png) | ![Spelet efter Spela: gården vid L-huset en snöig kväll](game.png) |

Handkontrollen (#2815) provades inte i det paketerade bygget, eftersom datorn saknar en virtuell handkontroll.

## Publicering

Det skyddade publiceringsjobbet verifierade anonymt 37 unika objekt på fyra kanaler. Det gjorde `app-v0.2.16` till senaste utgåva, och jobbet var klart 16:25:51 UTC. Alla åtta senaste manifest- och signaturfiler hämtades och verifierades på nytt. Linuxkanalernas fyra filer är byteidentiska med 0.2.15. Installationsfilen 0.2.4 verifierades anonymt mot det stabila manifestet innan länkarna i README och webbens meny uppdaterades. [Manifestens hashvärden](latest-manifests.sha256) · [Föregående manifest](baseline-manifests.sha256) · [Skyddat jobb](https://github.com/solwation/lunden-3d-apartment/actions/runs/47672627151) · [Windowsutgåva](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.16)
