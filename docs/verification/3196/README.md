# Windows 0.2.24 med startprogram 0.2.9 (#3196)

Publicerad som stabil och senaste 2026-12-19 01:57Z:
[app-v0.2.24](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.24).

## Bygge

- Kandidat `7f8d5be52337e6067273a17a0e650973ca3e9b01` (main). Den rättar verktygstestet som gjorde Unreal-exporten röd
  sedan `cedff6f33` (#3195). Unreal export 50408829233 är grön på exakt den SHA:n.
- Startprogrammet ändrades efter `v0.2.8` (#2877, `BoardsBridge.cs`; Launcher tests 50171135648 gröna). Därför finns
  taggen `v0.2.9` på kandidaten, signerad i `release.yml`-körning 50409600995
  ([launcher-build.json](launcher-build.json), Svep Design Center AB). `68429ab57` (#2946) ändrar startprogrammet
  igen. Den är nyare än kandidaten och följer med i nästa startprogram.
- Exporten `unreal-export-63b06f19b8e43266` från samma körning godkändes av `check-export.mjs` (98 filer, 13 405 noder,
  499 källor).
- Klonen `L2671-1209` på OLW-B-W11, editorplats 2. Full `sync-import.ps1`: `LUNDEN_SYNC_IMPORT_OK`, cirka 60 min.
  Synken sparade om `M_LundenGlassWater` utan innehållsändring, som vid 0.2.23. Filen återställdes, och felet följs
  upp i #3198. Därefter körde `release.ps1 -Version 0.2.24 -Content 26 -SyncImport` med exit 0 på 6 min
  ([build-info.json](build-info.json), importgrinden `passed`, Epics runtime kontrollerad).
- `make-manifest.mjs --launcher-tag v0.2.9 --min-launcher 0.2.9 --previous <0.2.23>`: 3 nya blobbar
  (581 834 813 byte, Lunden-Windows pak/ucas/utoc). Startprogrammet och installationsfilen 0.2.9 ligger under
  `app-v0.2.24`. Linuxparen från `app-v0.2.23` fördes över byte för byte med `carry-release-manifests.mjs`.
  Test och stabil signerades med `sign-manifest.yml --ref v0.2.9` (körningarna 50426462364 och 50427509471).
  [Hashvärden](manifests.sha256)
- Promovering: `promote-unreal-release.yml`-körning 50428314548. Både verify och promote var gröna på första försöket.

## Prov på OLW-B-W11

- **Testkanalen** (före stabil): `verify-published.mjs --channel test` godkände 24 objekt (884 863 427 byte).
  Uppdateringen 0.2.23 → 0.2.24 i `Programs\Lunden-Test` gav PASS
  ([kvitto](test-install.json)):
  - 3 exakta nedladdningar och 20 återanvända filer;
  - startprogrammet byttes från 0.2.8 till 0.2.9 med den signerade hjälparen (filversion 0.2.9.0, Authenticode giltig);
  - två dolda D3D12-starter av Shipping;
  - sparfilen migrerades och inställningarna behölls;
  - föregående version verifierades för återställning;
  - startprogrammet gjorde inga HTTP-anrop när det startade utan nät.
- **Stabila kanalen**: samma kontroller i en isolerad installation gav PASS. Fönsterprovet startade det installerade
  startprogrammet, och spelet fick ett eget fönster (`printWindow`). Startprogrammet avslutades med 0.
- **Efter promoveringen**: `releases/latest` pekar på `app-v0.2.24`. Alla åtta manifest och signaturer på latest är
  byte för byte lika med de verifierade kanalerna. Manifestet anger app 0.2.24, innehåll 26 och startprogram 0.2.9
  (`minLauncher` 0.2.9).

**Inte prövat:** spel efter "Spela", handkontroll och flerspelarläge.
