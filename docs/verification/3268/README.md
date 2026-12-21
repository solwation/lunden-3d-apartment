# Windows 0.2.26 med startprogram 0.2.12 (#3268)

Publicerad som stabil och senaste 2026-12-21 03:43Z:
[app-v0.2.26](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.26).

## Bygge

- Kandidat `88cf3de2ace835296634bc339bbde31c834d0948` (main). Den första kandidaten var `ec592d422`, och tre fel stoppade
  releasen på vägen:
  - Den första fulla synken på `ec592d422` stannade när editorn kraschade vid stängning efter `LUNDEN_HARPOON_OK`
    (exit 3). Felet kommer bara ibland och är #3269. Synken kördes om.
  - Den andra synken stannade i `import-check` (40 av 41). Sedan #3202 ändrade byggaren den stämplade `M_PonyCoat` i
    ponnyzonerna. Rättat inom releasen i `88cf3de2a` (#3270), som blev ny kandidat.
  - Startprogrammets `release.yml` föll en gång på ett test som bara fallerar ibland (#3271). Omkörningen av det
    fallerade jobbet var grön.
- Startprogrammet ändrades efter `v0.2.10` (#2898, #2900, #3079, #3224). Taggen `v0.2.11` sitter på den första
  kandidaten och används inte. Startprogrammet byggdes som 0.2.12 från taggen `v0.2.12` på kandidaten och signerades i
  `release.yml`-körning 50706468717, försök 2 ([launcher-build.json](launcher-build.json), Svep Design Center AB).
  Launcher tests är gröna på `a5bf15d75` (50696393006). Därefter är startprogrammet oförändrat.
- Exporten `unreal-export-e2899f1b1c2e92a6` (Unreal export 50704086887) har samma källhash på kandidaten.
  `check-export.mjs` godkände den (99 filer, 13 653 noder, 509 källor).
- Klonen `L2671-1209` på OLW-B-W11, editorplats 2. Full `sync-import.ps1` på kandidaten: `LUNDEN_SYNC_IMPORT_OK`,
  41 av 41 slutkontroller, cirka 100 min. Exteriören byggdes om, eftersom bilens export ändrats (#3229).
  - Synken sparade om nio versionerade tillgångar. Sju av dem var omsparningar av samma slag som i #3198. Två var
    `BP_LundenSwingDoor` och `BP_LundenInteractionListener`, som var inaktuella i main (#3272, rättat efter kandidaten i
    `5d2212ec3`). Alla nio återställdes.
  - `sync-import.ps1 -ChecksOnly` på de incheckade versionerna gav 41 av 41.
  - Därefter körde `release.ps1 -Version 0.2.26 -Content 28 -SyncImport` med exit 0 på 9 min
    ([build-info.json](build-info.json), importgrinden `passed`, Epics runtime kontrollerad).
- `make-manifest.mjs --launcher-tag v0.2.12 --min-launcher 0.2.12 --previous <0.2.25>` gav 3 nya blobbar
  (681 632 173 byte, Lunden-Windows pak/ucas/utoc). Startprogrammet och installationsfilen 0.2.12 ligger under
  `app-v0.2.26`. Linuxparen från `app-v0.2.25` fördes över byte för byte med `carry-release-manifests.mjs`.
  Test och stabil signerades med `sign-manifest.yml --ref v0.2.12` (körningarna 50720634612 och 50721723392).
  [Hashvärden](manifests.sha256)
- Promovering: `promote-unreal-release.yml`-körning 50722342872. Försök 1 och 2 stannade på `Release metadata HTTP 403`
  från GitHubs anonyma API (först i verify, sedan i promote). Försök 3 var grönt.

## Prov på OLW-B-W11

- **Testkanalen** (före stabil): `verify-published.mjs --channel test` godkände 24 objekt (984 705 843 byte).
  Uppdateringen 0.2.25 → 0.2.26 i `Programs\Lunden-Test` gav PASS ([kvitto](test-install.json)):
  - 3 exakta nedladdningar och 20 återanvända filer;
  - startprogrammet byttes från 0.2.10 till 0.2.12 med den signerade hjälparen (filversion 0.2.12.0, Authenticode giltig);
  - två dolda D3D12-starter av Shipping;
  - sparfilen migrerades och inställningarna behölls;
  - föregående version verifierades för återställning;
  - startprogrammet gjorde inga HTTP-anrop när det startade utan nät.
- **Stabila kanalen**: samma kontroller i en isolerad installation gav PASS. Fönsterprovet startade det installerade
  startprogrammet, och spelet fick ett eget fönster (`printWindow`).
- **Efter promoveringen**: `releases/latest` pekar på `app-v0.2.26`. Alla åtta manifest och signaturer på latest är
  byte för byte lika med de verifierade kanalerna. Manifestet anger app 0.2.26, innehåll 28 och startprogram 0.2.12
  (`minLauncher` 0.2.12).

**Inte prövat:** spel efter "Spela", handkontroll och flerspelarläge.
