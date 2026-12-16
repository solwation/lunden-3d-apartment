# Windows 0.2.22 med startprogram 0.2.8 (#3145)

Publicerad som stabil och senaste 2026-12-16 14:37Z:
[app-v0.2.22](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.22).

## Bygge

- Kandidat `071534bcef11ff4bdd7187b28ab4c5a2a4c23370` (main). Grön Unreal export 49801946623 på exakt den SHA:n.
  Senaste startprogramändringen (`10869b033`, #2877 `BoardsBridge.cs`) har gröna Launcher tests 49784191519;
  inget under `unreal/Launcher` ändrades efter den.
- Startprogrammet: taggen `v0.2.8` på kandidaten, signerat i `release.yml`-körning 49805180320
  ([launcher-build.json](launcher-build.json), SHA-256 `a9b2bca0…789f`, Svep Design Center AB).
- Exporten `unreal-export-9c84176d70bb0282` (körning 49798601048, samma källhash) godkändes av `check-export.mjs`
  (74 filer, 12 329 noder, 483 källor).
- Egen worktree `C:\LundenBuilds\opus55-3145\rel`, uppvärmd från `opus55-2876`. Full `sync-import.ps1`:
  `LUNDEN_SYNC_IMPORT_OK`, 60 min (två andra editorer körde samtidigt), ren arbetskopia. Sedan
  `release.ps1 -Version 0.2.22 -Content 24 -SyncImport`: exit 0 på 3 min ([build-info.json](build-info.json),
  importgrind `passed`, Epics runtime kontrollerad). En editorplats (slot-3), släppt när motorn stängdes.
- `make-manifest.mjs --launcher-tag v0.2.8 --min-launcher 0.2.8 --previous <0.2.21>`: 3 nya blobbar
  (543 880 848 byte: Lunden-Windows pak/ucas/utoc); övriga filer återanvänder tidigare adresser.
  Linuxparen från `app-v0.2.21` fördes över byte för byte med `carry-release-manifests.mjs`.
  Test och stabil signerades med `sign-manifest.yml --ref v0.2.8` (körningar 49818743939 och 49819131266).
  [Hashvärden](manifests.sha256)
- Promovering: `promote-unreal-release.yml` körning 49820412127. Första försöket: verify grönt, promote stoppade på
  `Release metadata HTTP 403` (inget ändrat i arbetsflödet sedan 0.2.21); omkörning av det jobbet lyckades 14:37Z.
- Efter promoveringen: `verify-published.mjs --channel stable` mot latest: 24 unika objekt, 846 908 526 byte;
  manifestet anger app 0.2.22, innehåll 24, startprogram 0.2.8 (`minLauncher` 0.2.8). Linuxparen på latest har
  samma SHA-256 som i 0.2.21.

## Prov på SOLWATION-W11

**Testkanalen** (före promoveringen): `verify-published.mjs --channel test` godkände 24 objekt. Det installerade
startprogrammet i `Programs\Lunden-Test` (0.2.7 med 0.2.21) startades med testmanifestet på ett eget, osynligt
skrivbord. Det uppdaterade sig självt till 0.2.8 (filversion 0.2.8.0), installerade 0.2.22 (innehåll 24) och startade
spelet, som fortfarande körde efter 40 s; sedan stängdes spel och startprogram. [Utskrift](test-channel-watch.txt)

**Inte prövat:** det paketerade provet av Inställningar → Skärm och en spegel. Windows hade 5,5 GB och sedan 0,7 GB
ledigt minne medan två andra arbetare körde editorer, under minnesgränsen för en paketerad körning. Användarens
stabila installation uppdaterades inte av agenten (den gör det själv vid nästa start). Spel efter "Spela",
handkontroll och flerspelarläge prövades inte.
