# Windows 0.2.30 med startprogram 0.2.16 (#3305)

Den första utgåvan med innehållet i chunkar (#3300). Publicerad som stabil och senaste 2026-12-25 07:43Z (körningen
startade 07:40Z): [app-v0.2.30](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.30).

## Bygge

- Kandidat `d94a3a37da7cd4b644f5a97d4f68141c07c80281`: `dac3ffa6e` (grön Pages och Unreal-export) plus en ombyggd
  `BP_LundenNerf`. Den incheckade tillgången föll på `build_nerf.py --check`, precis som i #3297. Med den ombyggda gav
  `-ChecksOnly` 45 av 45. Committen slogs ihop med main i `ae650f66`.
- Export: CI-artefakten `unreal-export-e3b80a87113e7fd4` (körning 51709621395), godkänd av `check-export.mjs`.
- Klon `C:\LundenBuilds\orkester-20261204-release-win` (solwation-w11). Full `sync-import.ps1 -ExportFrom` gav
  `LUNDEN_SYNC_IMPORT_OK`, 45 av 45, på 82 minuter. Synken sparade om 14 versionerade paket (diskmaskinens två material,
  `BP_LundenChickenPieces`, `BP_LundenMess`, `BP_LundenWaste`, `BP_LundenNerf` och sabelns åtta ljud, #3287). Alla
  utom `BP_LundenNerf` återställdes.
- `release.ps1 -Version 0.2.30 -Content 32 -SyncImport` gav exit 0 på cirka 5 minuter ([build-info.json](build-info.json)).
  Arkivet har `pakchunk0`–`pakchunk10-Windows` (pak, ucas och utoc) och `global`.
- Startprogram 0.2.16 från taggen `v0.2.16` på `dac3ffa6e`, signerat i `release.yml`-körning 51731971956
  ([launcher-build.json](launcher-build.json)). Startprogrammet ändrades i `a3ec1a516` och `5e6341eeb`, och Launcher
  tests är gröna på `5e6341eeb` (51708789392).
- `make-manifest.mjs --min-launcher 0.2.16 --previous <0.2.29>` gav paketen `chunk-0`–`chunk-10` och `global`, med
  33 nya blobbar på 695 587 290 byte. `global` och motorfilerna återanvänds. Linuxparen fördes över byte för byte från
  `app-v0.2.29`. Test och stabil signerades i `sign-manifest.yml` 51746901437 och 51746931649
  ([hashvärden](manifests.sha256)).
- Befordran: `promote-unreal-release.yml`-körning 51749070926, grön i första försöket.

## Prov på solwation-w11

- `verify-published.mjs` för test och stabil: 54 objekt, 998 741 904 byte vardera.
- Riktig testuppdatering i `Programs\Lunden-Test` från 0.2.29 med testmanifestet från `app-v0.2.30`. Startprogrammet
  bytte sig självt till 0.2.16 (Authenticode giltig). Det hämtade alla 33 chunkfiler, 695 587 290 byte, och
  Shipping-spelet öppnade sitt fönster från 0.2.30. `state.json` anger 0.2.29 som föregående.
- Återställning: med `pakchunk9-Windows.utoc` borttagen ur 0.2.30-katalogen startade startprogrammet (offline) 0.2.29
  i stället ("Versionskatalogen är inte komplett", "Startar den föregående fungerande versionen"). Filen och
  `state.json` lades sedan tillbaka, och 0.2.30 startade igen.
- Torrkörning med 0.2.16 mot den installerade stabila 0.2.29: exit 0, 695 587 290 byte att hämta.
- Efter befordran: `releases/latest` är `app-v0.2.30`, alla åtta manifest och signaturer på latest är byte för byte
  lika med de verifierade och installationsfilen laddas ned anonymt (74 318 104 byte).

**Inte provat:** spel efter "Spela", den fulla uppdateringen av den stabila installationen, handkontroll och
flerspelarläge. Nästa innehållsändring blir den första som bara hämtar ändrade chunkar.
