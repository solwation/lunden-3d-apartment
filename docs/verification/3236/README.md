# Windows 0.2.25 med startprogram 0.2.10 (#3236)

Publicerad som stabil och senaste 2026-12-20 02:22Z:
[app-v0.2.25](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.25).

## Bygge

- Kandidat `a3af3f05930b5a3947e9c344a0b30335feb123a4` (main). Två fel stoppade releasen på vägen, och båda rättades inom den:
  - Launcher tests var röda sedan `7f95859f4` (#3002), eftersom ett test inte räknade med biljardköns `cq`-rader. Rättat i
    `800fbbb83` (#3235). Launcher tests 50549799099 är gröna där.
  - Den första fulla synken på `800fbbb83` stannade på `spider-suit-check`. Ytan för att ta upp spindeldräkten saknade
    dräktens tagg, så kontrollen föll alltid efter #3042. Rättat i `a3af3f059` (#3243).
- Startprogrammet ändrades efter `v0.2.9` (#2946, #2962, #2965, #2995, #2996, #2998, #3002, #3016, #3024). Därför finns
  taggen `v0.2.10` på `800fbbb83`, signerad i `release.yml`-körning 50550448842
  ([launcher-build.json](launcher-build.json), Svep Design Center AB). Mellan `800fbbb83` och kandidaten ändrades
  inget i startprogrammet.
- Exporten `unreal-export-24f5bbbb06fab3d7` har samma källhash på kandidaten (Unreal export 50560693537, grön).
  `check-export.mjs` godkände den (99 filer, 13 448 noder, 506 källor).
- Klonen `L2671-1209` på OLW-B-W11, editorplats 2. Full `sync-import.ps1` på kandidaten: `LUNDEN_SYNC_IMPORT_OK`,
  37 av 37 slutkontroller, cirka 78 min. Synken sparade om `BP_LundenOven` och `BP_LundenSausages` utan
  innehållsändring (#3198). De återställdes. Därefter körde `release.ps1 -Version 0.2.25 -Content 27 -SyncImport`
  med exit 0 på 5 min ([build-info.json](build-info.json), importgrinden `passed`, Epics runtime kontrollerad).
- `make-manifest.mjs --launcher-tag v0.2.10 --min-launcher 0.2.10 --previous <0.2.24>`: 3 nya blobbar
  (679 417 447 byte, Lunden-Windows pak/ucas/utoc). Startprogrammet och installationsfilen 0.2.10 ligger under
  `app-v0.2.25`. Linuxparen från `app-v0.2.24` fördes över byte för byte med `carry-release-manifests.mjs`.
  Test och stabil signerades med `sign-manifest.yml --ref v0.2.10` (körningarna 50568715429 och 50569266528).
  [Hashvärden](manifests.sha256)
- Promovering: `promote-unreal-release.yml`-körning 50569712611. Både verify och promote var gröna på första försöket.

## Prov på OLW-B-W11

- **Testkanalen** (före stabil): `verify-published.mjs --channel test` godkände 24 objekt (982 470 637 byte).
  Uppdateringen 0.2.24 → 0.2.25 i `Programs\Lunden-Test` gav PASS
  ([kvitto](test-install.json)):
  - 3 exakta nedladdningar och 20 återanvända filer;
  - startprogrammet byttes från 0.2.9 till 0.2.10 med den signerade hjälparen (filversion 0.2.10.0, Authenticode giltig);
  - två dolda D3D12-starter av Shipping;
  - sparfilen migrerades och inställningarna behölls;
  - föregående version verifierades för återställning;
  - startprogrammet gjorde inga HTTP-anrop när det startade utan nät.
- **Stabila kanalen**: samma kontroller i en isolerad installation gav PASS. Fönsterprovet startade det installerade
  startprogrammet, och spelet fick ett eget fönster (`printWindow`).
- **Efter promoveringen**: `releases/latest` pekar på `app-v0.2.25`. Alla åtta manifest och signaturer på latest är
  byte för byte lika med de verifierade kanalerna. Manifestet anger app 0.2.25, innehåll 27 och startprogram 0.2.10
  (`minLauncher` 0.2.10).

**Inte prövat:** spel efter "Spela", handkontroll och flerspelarläge.
