# Topplistor i Windows-spelet

Öppna **Topplistor** från start- eller pausmenyn. Panelen visar webbens listor **Flest klara vardagsuppdrag** och **Flest utmärkelser** med ordningen från Worker. **Uppdatera** hämtar resultat på nytt. **Stäng** återgår till menyn. Panelen ger en kort status när listorna laddas, saknar resultat eller är otillgängliga.

Startprogrammet hämtar det publika svaret från `GET /boards` när panelen begär det. Listorna använder webbens befintliga räkning av uppdrag och medaljer. Den här delen av [#2343](https://github.com/solwation/lunden-3d-apartment/issues/2343) läser publicerade resultat. Spelhändelser för nya uppdrag, gemensamma belöningar och egna statistikvyer hör till uppföljningen i ärendet.

## Reproduktion

- `node --test cloudflare/boards.test.mjs` provar Worker-rangordningen, bland annat serverns medaljberäkning och sortering vid lika resultat.
- `dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~BoardsBridgeTests` startar webbens riktiga Worker på loopback med en tom databas i minnet. Två syntetiska webbklienter publicerar olika resultat. Testet kontrollerar tomma listor, båda ordningarna, nya starter och ett avbrott, samt att hämtningen lämnar de publicerade resultaten orörda.
- Bygg `tools/unreal-engine/python/build_boards.py` före `build_ui.py`, följt av `build_ui.py --check`. Kör det dolda spelets menyprov från en isolerad Windows-kopia med `test_boards.py` kopierad till `unreal/Lunden/Content/Python`. Sätt `LUNDEN_TEST_BOARDS_EDITOR` till `UnrealEditor-Cmd.exe` för UE 5.8.4 och `LUNDEN_TEST_BOARDS_OUTPUT` till en tom resultatkatalog. Samma .NET-test öppnar därefter den ordinarie pausmenyn i `L_Lunden` med en syntetisk profil och den riktiga bryggan. Offlineprovet kör med en egen syntetisk profil.

## Resultat den 4 december 2026

- Worker-testerna passerade 10 av 10. Startprogrammets tester passerade 4 av 4, med både online- och offlineprov i den dolda stockeditorn UE 5.8.4 med D3D12 på RTX 3080.
- Online visade uppdragslistan Åva 26 före Bosse 21. Utmärkelselistan visade Bosse 3 före Åva 1. Offline visade panelen sin status och tomma listor. Båda proven öppnade panelen via ordinarie pausmeny, uppdaterade den, återgick till pausmenyn och öppnade panelen igen. [Onlineprov](topplistor-online.json) · [Offlineprov](topplistor-offline.json)
- Editorrapporten registrerade en timeout för den egna anslutningskontrollen `generate_204` i vardera körningen. Båda proven fick lyckat resultat med varning, utan underkända eller överhoppade tester.
- Det ordinarie menybygget och `--check` passerade med specifikation `ee7e722f66402245`. Hashkontrollen jämförde alla 280 versionshanterade grundpaket före byggandet. Förändringen omfattar fyra ombyggda menypaket och två nya topplistpaket. [Paketens SHA-256](authored-packages.tsv)

![Topplistor med två syntetiska profiler i det dolda spelprovet](topplistor-online.png)

![Topplistor med tydlig offline-status i det dolda spelprovet](topplistor-offline.png)
