# Windows 0.2.29 med startprogram 0.2.15 (#3297)

Publicerad som stabil och senaste 2026-12-24 06:15Z (körningen startade 06:08Z):
[app-v0.2.29](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.29).

## Bygge

- Kandidat `3c531a486b4b063aa3bba38ae4d948657b48e8dd`: `4c74ef886` (grön Pages och Unreal-export) plus en ombyggd
  `BP_LundenNerf`. Den incheckade tillgången föll på `build_nerf.py --check`. Med den ombyggda gav `-ChecksOnly` 42 av 42.
  Committen slogs ihop med main i `eee24f55`, så att kandidaten ligger i mains historik utan de senare ändringarna.
- Export: CI-artefakten `unreal-export-d87647c6d5763fb4` (körning 51475008371), godkänd av `check-export.mjs`.
- Klon `C:\LundenBuilds\orkester-20261204-release-win` (solwation-w11). Första synken, i en kall klon, föll i
  `hand-classes`: handen läser genererade klasser som inte fanns (bio, graffiti, jetpack, soffans TV). Ignorerat genererat
  innehåll kopierades från `opus55-2860` (bara filer som saknades) och full `sync-import.ps1` gav sedan
  `LUNDEN_SYNC_IMPORT_OK`, 42 av 42. Synken sparade om `BP_LundenMess`, `BP_LundenOven`, `BP_LundenWaste` och sabelns
  ljud; de incheckade versionerna godkändes och återställdes.
- `release.ps1 -Version 0.2.29 -Content 31 -SyncImport` gav exit 0 ([build-info.json](build-info.json)).
- Startprogram 0.2.15 från taggen `v0.2.15` på `4c74ef886`, signerat i `release.yml`-körning 51501546072
  ([launcher-build.json](launcher-build.json)). Launcher tests är gröna på `6c557f50e` (51482668557), den senaste
  ändringen i startprogrammet.
- `make-manifest.mjs --min-launcher 0.2.15 --previous <0.2.28>` gav 5 nya blobbar. Linuxparen fördes över byte för byte
  från `app-v0.2.28`. Test och stabil signerades i `sign-manifest.yml` 51519991515 och 51520295823
  ([hashvärden](manifests.sha256)).
- Befordran: `promote-unreal-release.yml`-körning 51523806291, grön i första försöket.

## Prov på solwation-w11

- `verify-published.mjs` för test och stabil: 24 objekt, 986 662 082 byte.
- Riktig testuppdatering i `Programs\Lunden-Test`. Installationen stod på 0.2.22 och uppdaterades först till 0.2.28
  (startprogram 0.2.14), sedan med testmanifestet från `app-v0.2.29` till 0.2.29/31. Startprogrammet bytte sig självt till
  0.2.15 (Authenticode giltig), `state.json` anger 0.2.28 som föregående och Shipping-spelet öppnade sitt fönster.
- Torrkörning med 0.2.15 mot den installerade stabila versionen (0.2.23): kräver de fem nya filerna, exit 0.
- Efter befordran: `releases/latest` är `app-v0.2.29`, alla åtta manifest och signaturer på latest är byte för byte lika
  med de verifierade och installationsfilen laddas ned anonymt (74 318 104 byte).

**Inte provat:** spel efter "Spela", den fulla uppdateringen av den stabila installationen, handkontroll och
flerspelarläge.
