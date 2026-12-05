# Windows 0.2.15

Innehåll 17 och signerad startapp 0.2.3 byggdes från `a417cd3d004fd31ea9f9075a52f68a2a6228699d`. Huvudgrenen hade grön Unreal-export och Pages på den revisionen. Den fulla CI-exporten från `de35bd74` passerade `check-export.mjs` mot den låsta revisionen: 24 filer, 10 053 nod-ID:n och 380 källor. `release.ps1` körde den ordinarie importen med `-SyncImport`. Importgrinden godkände 23 zoner innan Unreal 5.8.4 kokade Shipping-arkivet med den verifierade Epic-motorn. [Källa, export och flöden](provenance.json) · [Byggkvitto](build-info.json) · [Signerad startapp](launcher-build.json)

## Signerade uppgraderingar

Test och stabil uppgraderades var för sig från signerad 0.2.14 med syntetiska profiler. Testkanalen låg i den ordinarie platsen för en testinstallation, som inte fanns före provet. Stabil låg i en separat provmapp. Provkoden är den hanterade koden ur den signerade startappen 0.2.3, körd av Windows egen .NET.

I båda kanalerna hämtades först startappen 0.2.3. Den riktiga signerade byteshjälparen från 0.2.2 bytte sedan ut startappen och Windows godkände signaturen. Därefter hämtades fem innehållsfiler på sammanlagt 401 883 169 byte och 18 filer återanvändes. Två dolda, tysta D3D12-starter bekräftade versionen. Sparfil, `bUseVSync=True`, den migrerade gamla sparfilen och 0.2.14-reserven var oförändrade. Starterna offline gjorde inga anrop till uppdateraren. [Testkvitto](windows-test-install.json) · [Stabilt kvitto](windows-stable-install.json)

## Spelfönstrets namn och ikon (#2721)

Den installerade signerade startappen 0.2.3 startade testkanalens spel med `--channel test --offline` på ett eget Windowsskrivbord. Det vanliga skrivbordet var `Default` före och efter, och spelets ljud var avstängt. Spelfönstret hette **Kv. Lunden Unreal L1007**. Unreal lägger till två mellanslag efter namnet. Startappen bytte båda fönsterikonerna inom tre sekunder. 32 × 32 och 16 × 16 är identiska med startappens egen ikon. Det gällde i helskärm och i fönsterläge, och efter ett tryck på Spela.

| Fönsterläge | Stor ikon | Liten ikon |
| --- | --- | --- |
| ![Spelfönstret i fönsterläge med titeln och Lundens ikon](window-windowed.png) | ![Lundens stora ikon i spelfönstret](window-large.png) | ![Lundens lilla ikon i spelfönstret](window-small.png) |

![Startmenyn i helskärm från samma installation](window-fullscreen-menu.png)

Ett skickat Alt+Enter bytte inte fönsterläge utan tryckte på Spela. Fönsterläget provades därför med en egen start i fönsterläge. Aktivitetsfältet och Alt+Tab finns inte på ett eget skrivbord och kunde inte visas utan ett synligt fönster. [Helskärmskvitto](window-probe-fullscreen.json) · [Fönsterlägeskvitto](window-probe-windowed.json)

## Publicering

Det skyddade publiceringsjobbet verifierade anonymt 37 unika objekt på fyra kanaler. Det gjorde `app-v0.2.15` till senaste utgåva kl. 14:29:12 UTC. Första försöket stoppades av GitHubs svar 403 innan något ändrades. Omkörningen av samma jobb godkändes. Alla åtta senaste manifest- och signaturfiler hämtades och verifierades på nytt. Linuxkanalernas fyra filer är byteidentiska med 0.2.14. Installationsfilen 0.2.3 verifierades anonymt mot det stabila manifestet innan länkarna i README och webbens meny uppdaterades. [Manifestens hashvärden](latest-manifests.sha256) · [Föregående manifest](baseline-manifests.sha256) · [Skyddat jobb](https://github.com/solwation/lunden-3d-apartment/actions/runs/47530423929) · [Windowsutgåva](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.15)
