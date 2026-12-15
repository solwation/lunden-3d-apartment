# Windows 0.2.21 med startprogram 0.2.7 (#3133, #3131)

Publicerad som stabil och senaste 2026-12-15 20:17Z:
[app-v0.2.21](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.21).

## Bygge

- Kandidat `60586521a0a4f89d1ae9dfb9b5d97ece1213b660` (main, innehåller fixen från #3131). Gröna körningar på exakt
  den SHA:n: Launcher tests 49619776262, Unreal export 49619776200, Pages 49619776310.
- Startprogrammet: taggen `v0.2.7` på kandidaten, signerat i `release.yml`-körning 49621105467
  ([launcher-build.json](launcher-build.json), SHA-256 `e057f48c…5b3d`, Svep Design Center AB).
- 0.2.20-arkivet kunde inte återanvändas: `make-manifest.mjs` binder taggen och `build-info.json` till appversionen,
  `app-v0.2.20` var redan senaste, och arkivet låg bara på OLW-B. Därför ett nytt bygge som 0.2.21, innehåll 23.
- Exporten `unreal-export-9915040db2447244` (samma källhash som 0.2.20) godkändes av `check-export.mjs`.
- Full `sync-import.ps1` i en egen Windowsklon (uppvärmd från en annan klon): `LUNDEN_SYNC_IMPORT_OK`, 47 min, ren
  arbetskopia. Sedan `release.ps1 -Version 0.2.21 -Content 23 -SyncImport`: exit 0 på 10 min
  ([build-info.json](build-info.json), importgrind `passed`, Epics runtime kontrollerad).
- `make-manifest.mjs --launcher-tag v0.2.7 --min-launcher 0.2.7 --previous <0.2.20>`: 5 nya blobbar
  (543 888 366 byte), övriga filer återanvänder 0.2.20:s adresser. Linuxparen från `app-v0.2.20` fördes över byte
  för byte med `carry-release-manifests.mjs`. Test och stabil signerades med `sign-manifest.yml --ref v0.2.7`
  (körningar 49634036151 och 49634632715). [Hashvärden](manifests.sha256)
- Promovering: `promote-unreal-release.yml` körning 49637050163 (verify + promote gröna).

## Prov på SOLWATION-W11

**Testkanalen** (före promoveringen, mot testmanifestet i `app-v0.2.21`): det installerade startprogrammet 0.2.6
kopierades till `Programs\Lunden-Test` (utgångsläge 0.2.1). Det uppdaterade sig självt till 0.2.7, installerade 0.2.21
(innehåll 23) utan DirectML-felet och startade spelet. [Utskrift](test-channel-launcher-output.txt)

**Stabil, den riktiga installationen** (efter promoveringen): startprogram 0.2.6 med 0.2.19 aktiv, samma installation
som visade felet i #3131. Det uppdaterade sig till 0.2.7 (filversion 0.2.7.0, Authenticode giltig), hämtade
543 888 366 byte, aktiverade 0.2.21 ([state](stable-state.json)) och öppnade startmenyn.
[Utskrift](stable-launcher-output.txt)

![Startmenyn i 0.2.21 efter uppdateringen](stable-menu.png)

`launcher.log` skrivs bara vid fel; den har inga nya rader efter de gamla DirectML-felen.
Spelet och startprogrammet stängdes efter provet. Inte prövat: spel efter "Spela", handkontroll och flerspelarläge.
