# Delad sortering, knytning och ny påse i sopkärlen (#2898)

Bildpar från gemensam lokal Worker-verifiering (Chromium + `cloudflare/dev.mjs`) samt Unreal PIE (`Editor.Python.Lunden.test_waste_shared_bags -WithRhi`, UE 5.8.4):

| Steg | Webben | Unreal |
| --- | --- | --- |
| Sorterat i Förpackningar (påskant på plats) | `web-bin-sorted.png` | `unreal-bin-sorted.png` |
| Knyten påse (tomt, påslöst blått kärl) | `web-bin-tied.png` | `unreal-bin-tied.png` |
| Delad förpackningspåse på köksgolvet | `web-bag-on-floor.png` | `unreal-bag-on-floor.png` |

## Sammanfattning av kontroller

- `node --test src/lifeshare.test.mjs`: 24/24 godkända (inkl. `sb`/`tb`/`nb`, strikt sortering, fullt kärl, föråldrad version, två spelare samtidigt, lagringsfel, webbsynk och omstart av rum).
- `dotnet test unreal/Launcher.Tests --filter "FullyQualifiedName~SharedWaste"`: 6/6 godkända (inkl. `waste-bin`, `shared ws`/`wt`/`wb` med kvittenser och komplett lokal Worker-runda mellan webbklient och `PlayerBridge`).
- `python3 tools/unreal-engine/tests/closure_alias_test.py`: 3/3 godkända.
- `build_waste.py`: `LUNDEN_WASTE_BUILD_OK bins=3 containers=3`, 0 Blueprint-fel på `BP_LundenWaste`, `BPC_LundenHand` eller `BPC_LundenSharedRoom` (befintliga fel i `BP_LundenHarpoon.KeepLaid` och `BP_LundenOven.TrayFriesBox` i utcheckningen är orelaterade).
- `Editor.Python.Lunden.test_waste_shared_bags -WithRhi`: 31/31 delkontroller godkända (`LUNDEN_WASTE_SHARED_TEST_OK`, `unreal-result.json`) — delade påsar ta/lägg ned/släng + engångskredit på `rubbishOut` och `resetKitchen.rubbish`, delad sortering med vägran vid fel kärl och föråldrad version utan att tappa föremålet, bekräftad sortering med `Throws`/`LastThrown`/`Rustles` och frigjord hand, knytning med handreservation + `Ties` + ny påse i handen, samt ny påse med taggad `shared wb` + `NewBags`/`Rustles` utan att röra lokala sparvärden.
- Riktig Chromium via `~/lunden-3d-apartment/tools/browsertest.sh` mot lokal `cloudflare/dev.mjs`: 15/15 delkontroller godkända (`LUNDEN_SHARED_WASTE_WEB_OK`, `web-result.json`, 0 sidfel).

## Kända visuella skillnader i bilderna

- Kärlen under diskbänken saknar tryckta etiketter i Unreal (redan spårat i samlingsärendet #3096).
- Det gröna föremålet med vit kork i vänstra kanten av Förpackningar-kärlet är en befintlig köksdetalj i båda versionerna.
