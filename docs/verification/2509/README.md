# Windows 0.2.1, innehåll 3

[Släppet för Windows](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.1) byggdes på Windows med Unreal 5.8.4 från `f103d930d0cd7dbcef3d0eedd8dce03a874e36f4`. Dess källhash `410dc44bf9476cfb` matchade den [verifierade CI-exporten](https://github.com/solwation/lunden-3d-apartment/actions/runs/46185965200) från `00403556`. Full synk och importkontroll gick igenom för alla tio zoner. Bygge och synk tog cirka 13 minuter, varav `BuildCookRun` tog 4 min 53 s. [Byggmetadata](https://github.com/solwation/lunden-3d-apartment/releases/download/app-v0.2.1/build-info-win64.json).

Den godkända Windows-startaren 0.2.0 provades mot det [signerade testmanifestet](https://github.com/solwation/lunden-3d-apartment/releases/download/app-v0.2.1/lunden-manifest-test.json). Testkanalen fick en separat verifierad 0.2.0-bas, från identiska installerade paket och förra testkanalens signerade manifest. Uppdateraren hämtade 386 593 217 byte i tre filer, återanvände 20 filer med sammanlagt 228 836 510 byte och aktiverade 0.2.1 med 0.2.0 registrerad som föregående version. Det riktiga spelfönstret öppnades och testkanalens installation bekräftades med `pending: false`. Sparmarkören utanför versionsträdet förblev byteidentisk.

Testfönstret öppnades i helskärm och stängdes efter bekräftelsen. Inget foto från det fönstret sparades. [En sparad editorbild och dess mätdata](../2447/README.md) visar samma produktionskälla.

Samma signerade Windows-startare används i stabil kanal. Det aktuella släppet bar också de båda tidigare signerade Linux-manifestparen utan byteändringar. [Testsig](https://github.com/solwation/lunden-3d-apartment/actions/runs/46188931763) · [Stabil signatur](https://github.com/solwation/lunden-3d-apartment/actions/runs/46188934668).
