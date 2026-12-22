# Windows 0.2.27 med startprogram 0.2.13 (#3282)

Publicerad som stabil och senaste 2026-12-22 03:44Z:
[app-v0.2.27](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.27).

## Bygge

- Kandidat `26e7d9aeb9fd54d75384dfed6bd90950b3595b36` (main). Den första kandidaten var `d87420dc0`.
  - Full `sync-import.ps1` på `d87420dc0` i `L2675-1209` (OLW-B-W11, editorplats 1): `LUNDEN_SYNC_IMPORT_OK`,
    41 av 41 slutkontroller, 21 min.
  - Synken sparade om `BP_LundenMess`, `BP_LundenWaste` och `BP_LundenNerf`. Med de incheckade versionerna föll
    `nerf-check`, eftersom `BP_LundenNerf` var inaktuell i main. De ombyggda klasserna gav 41 av 41 med `-ChecksOnly`.
    De checkades in i `26e7d9aeb`, som blev kandidat.
  - `release.ps1 -Version 0.2.27 -Content 29 -SyncImport` gav exit 0 ([build-info.json](build-info.json), importgrinden
    godkänd, Epics runtime kontrollerad).
- Startprogrammet har ändrats efter `v0.2.12`. Det byggdes som 0.2.13 från taggen `v0.2.13` på `d87420dc0`, med samma
  startprogram som kandidaten. Signerat i `release.yml`-körning 50929818768 ([launcher-build.json](launcher-build.json),
  Svep Design Center AB). Launcher tests är gröna på `b251f9ac5` (50895552011).
- Exporten för kandidaten är grön (50928783243). Synken använde CI-artefakten för samma källhash.
- `make-manifest.mjs --launcher-tag v0.2.13 --min-launcher 0.2.13 --previous <0.2.26>` gav 3 nya blobbar
  (682 066 986 byte, Lunden-Windows pak/ucas/utoc).
  - Linuxparen fördes över byte för byte från `app-v0.2.26` med `carry-release-manifests.mjs`.
  - Test och stabil signerades med `sign-manifest.yml --ref v0.2.13` (50945852853, 50946673225).
  - [Hashvärden](manifests.sha256).
- Promovering: `promote-unreal-release.yml`-körning 50965718705, grön i första försöket.

## Prov på OLW-B-W11

- **Testkanalen** (före stabil):
  - `verify-published.mjs --channel test` godkände 24 objekt (985 161 136 byte).
  - Startprogrammet 0.2.12 i `Programs\Lunden-Test` uppdaterade 0.2.26 → 0.2.27/29. Det bytte sig självt till 0.2.13
    (filversion 0.2.13.0, Authenticode giltig). `state.json` anger 0.2.26 som föregående.
  - Shipping-spelet ur den nya versionen startade och öppnade sitt fönster.
- **Stabila kanalen:**
  - `verify-published.mjs --channel stable` godkände 24 objekt.
  - En torrkörning med 0.2.13 mot den installerade stabila 0.2.26 kräver de tre nya filerna och gav exit 0.
- **Efter promoveringen:**
  - `releases/latest` pekar på `app-v0.2.27`.
  - Alla åtta manifest och signaturer på latest är byte för byte lika med de verifierade.
  - Installationsfilen 0.2.13 laddas ned anonymt (74 260 760 byte).

**Inte provat:** spel efter "Spela", den fulla uppdateringen av den stabila installationen, handkontroll och
flerspelarläge.
