# Windows 0.2.28 med startprogram 0.2.14 (#3286)

Publicerad som stabil och senaste 2026-12-23 03:47Z (körningen startade 03:44Z):
[app-v0.2.28](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.28).

## Bygge

- Kandidat `920d0a06dc1f78db4c535687cf646267162f3dce` (main).
  - Exporten för kandidaten är grön (51214337539). Synken använde CI-artefakten (`unreal-export-8eeef6f4…`, källhash
    `8eeef6f4…`), som `check-export.mjs` godkände. Den tidigare exporten i klonen kom från ett ändrat arbetsträd med samma
    källhash och byttes därför ut.
  - Full `sync-import.ps1` på `920d0a06d` i `L2675-1209` (OLW-B-W11, editorplats 1): `LUNDEN_SYNC_IMPORT_OK`,
    42 av 42 slutkontroller, 107 min (zonimporten 7 min, exteriören 12 min).
  - Synken sparade om `BP_LundenOven` och ljussabelns åtta ljud (`SW_LundenSaber*`). De incheckade versionerna gav
    42 av 42 med `-ChecksOnly`, så inget var inaktuellt i main. De omsparade filerna återställdes, och kandidaten är
    oförändrad.
  - `release.ps1 -Version 0.2.28 -Content 30 -SyncImport` gav exit 0 ([build-info.json](build-info.json), importgrinden
    godkänd, Epics runtime kontrollerad).
- Startprogrammet har ändrats efter `v0.2.13`. Det byggdes som 0.2.14 från taggen `v0.2.14` på kandidaten. Signerat i
  `release.yml`-körning 51216087264 ([launcher-build.json](launcher-build.json), Svep Design Center AB). Launcher tests är
  gröna på `39bd17306` (51182977197), den senaste ändringen i startprogrammet.
- `make-manifest.mjs --launcher-tag v0.2.14 --min-launcher 0.2.14 --previous <0.2.27>` gav 3 nya blobbar
  (682 705 705 byte, Lunden-Windows pak/ucas/utoc).
  - Linuxparen fördes över byte för byte från `app-v0.2.27` med `carry-release-manifests.mjs`.
  - Test och stabil signerades med `sign-manifest.yml --ref v0.2.14` (51236664503, 51237028139).
  - [Hashvärden](manifests.sha256).
- Promovering: `promote-unreal-release.yml`-körning 51240454193, grön i första försöket.

## Prov på OLW-B-W11

- **Testkanalen** (före stabil):
  - `verify-published.mjs --channel test` godkände 24 objekt (985 824 431 byte).
  - Startprogrammet 0.2.13 i `Programs\Lunden-Test` uppdaterade 0.2.27 → 0.2.28/30 med testmanifestet från
    `app-v0.2.28`. Det hämtade de tre nya filerna och bytte sig självt till 0.2.14 (filversion 0.2.14.0, Authenticode
    giltig, sha256 `39a8edfe…`). `state.json` anger 0.2.27 som föregående.
  - Shipping-spelet ur den nya versionen startade och öppnade sitt fönster ("Kv. Lunden Unreal L1007", svarade). Det
    stängdes sedan via fönstret.
- **Stabila kanalen:**
  - `verify-published.mjs --channel stable` godkände 24 objekt.
  - En torrkörning med 0.2.14 mot den installerade stabila versionen (0.2.17 på den här datorn) kräver de tre nya filerna
    och gav exit 0.
- **Efter promoveringen:**
  - `releases/latest` pekar på `app-v0.2.28`.
  - Alla åtta manifest och signaturer på latest är byte för byte lika med de verifierade.
  - Installationsfilen 0.2.14 laddas ned anonymt (74 285 336 byte).

**Inte provat:** spel efter "Spela", den fulla uppdateringen av den stabila installationen, handkontroll och
flerspelarläge.
