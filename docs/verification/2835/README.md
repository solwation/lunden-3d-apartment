# Verifiering #2835 — Unreal: Kaffeturbo efter flera koppar kaffe

- **Ärende:** `solwation/lunden-3d-apartment#2835`
- **Målversioner (#2968):** Endast Unreal-versionen (Windows och Linux x86_64) — portning av befintlig webbfunktion `src/turbo.js` (`TURBO` i `src/config.js`, #217, grupp G19). Webben har redan funktionen; den publika downstream-versionen `solwation/kvarteret-lunden` saknar kaffe och spelmekanik.
- **Basrevision / exportkälla:** `9ccda22f8` (exportkälla `38c6c44a1bfe4edec62af5ce6f3000a9a3a91a9c`, artefakt `unreal-export-b032a59f36017608`)
- **Unreal Engine / Windows-bygge:** `5.8.4-58902052+++UE5+Release-5.8` på Windows 11 (26H2, 10.0.26300.9974), i9-10900K, RTX 3080, `-RenderOffScreen` och tyst mixer (`au.LinearGainScalarForFinalOutut=0`, `-WithRhi -WithSound`).
- **Rå mätdata:** [result.json](result.json)

## Jämförelse webb vs Unreal

| Mätpunkt | Webb (`src/turbo.js`, `src/config.js`) | Unreal (`BP_LundenTurbo`, uppmätt i PIE på `L_Lunden`) | Avvikelse |
|---|---|---|---|
| Kopptröskel (`TURBO.cups`) | `3` koppar (`15` klunkar á `0.2` kopp) | `3` koppar (`14` klunkar inaktiv, `15`:e klunken startar) | `0` |
| Tidsfönster (`TURBO.window`) | `300 s` realtid | `300 s` (äldre klunkar rensas; 2 gamla + 2 nya startar ej, 3:e ny startar) | `0` |
| Varaktighet (`TURBO.seconds`) | `120.0 s` | `120.004 s` (start `26.801 s` → slut `146.806 s` i realtid) | `+0.004 s` |
| Förlängning & tak (`extend`, `max`) | `+40 s` per extra kopp, tak `240 s` | `+40 s` (`150.0 s` vid t=10 s), tak `240.0 s` | `0.000 s` |
| Gångfart inomhus (`PLAYER.walk`) | `1.60 m/s` → `2.88 m/s` (`1.80×`) | `160.0 cm/s` → `288.0 cm/s` (`1.800×`) → `160.0 cm/s` | `0.00 cm/s` |
| Sprintfart inomhus (`PLAYER.run`) | `3.20 m/s` → `5.76 m/s` (`1.80×`) | `320.0 cm/s` → `576.0 cm/s` (`1.800×`) → `320.0 cm/s` | `0.00 cm/s` |
| Hukgång (`walk × crouchSpeed`) | `0.80 m/s` → `1.44 m/s` (`1.80×`) | `80.0 cm/s` → `144.0 cm/s` (`1.800×`) | `0.00 cm/s` |
| Sprintfart utomhus (`PLAYER.runOutdoor`) | `4.80 m/s` → `8.64 m/s` (`1.80×`) | `480.0 cm/s` → `864.0 cm/s` (`1.800×`) | `0.00 cm/s` |
| In-/uttoning `k` (`dt×3`, `dt×1.5`) | `src/turbo.js` stegvärden | Max fel `0.0` (in) / `0.0` (ut) mot kontrakt | `0.0000` |
| Synfält (FOV, 16:9 `MaintainYFOV`) | `72°` → `78°` vert (`104.5049°` → `110.4300°` horis) | `104.5049°` → `110.4300°` → `104.5049°` | `< 0.0001°` |
| Musikslinga (`MUSIC.game[0]`) | `music/inertia.ogg` (`0.5 × masterGain`, loop, `1.25×` sista `5 s`) | `SW_LundenTurboMusic` (`SC_LundenMusic`, `SM_LundenTurbo`, loop, `1.25×` sista `5 s`) | Matchar |
| Ljudnivå på `SM_LundenTurbo` | Tyst före / efter, hörbar under turbo | Före `-210.31 dBFS`, 2 koppar `-210.31 dBFS`, under turbo **`-32.40 dBFS`**, efter `-210.31 dBFS` | Matchar |
| Ny omgång efter slut | Kräver 3 nya koppar | 1 ny kopp startar ej (`Count=1`), 3 nya koppar startar omgång 2 (`Count=2`) | Matchar |

## Genomförda kontroller

1. **Webb-kontrakt & statiska kontroller (Node + Python):**
   - `node --test tools/unreal-engine/tests/turbo-contract.test.mjs` — 2/2 gröna (`LUNDEN_TURBO_CONTRACT_OK`, låser `TURBO`, `CUPS.sip`, `PLAYER`, `MUSIC.game[0]` och riktiga `src/turbo.js`-fixturer).
   - `python3 tools/unreal-engine/tests/closure_alias_test.py` — 3/3 gröna.
2. **Unreal-bygge & kontroll (`5.8.4`):**
   - `build_coffee.py --force`, `build_drinks.py --force`, `build_turbo.py --force`, `build_turbo.py --check` (`LUNDEN_TURBO_OK`, 0 fel, 0 varningar).
3. **Unreal PIE-test med ljud och HUD (`-WithRhi -WithSound`):**
   - `run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_turbo` — **29/29 kontroller gröna** (`LUNDEN_TURBO_TEST_OK`, se [result.json](result.json)).

## Resultatbilder

- [01-before-turbo-holding-cup.png](01-before-turbo-holding-cup.png): Före Kaffeturbo — spelaren håller den första fyllda kaffekoppen (`K`) i L1007:s kök framför det öppna koppskåpet och Moccamastern.
- [02-turbo-pop-hud.png](02-turbo-pop-hud.png): Direkt efter 3:e koppen (15:e klunken) — stor `"Kaffeturbo!"`-text mitt på skärmen med regnbågsram runt kanten medan koppen hålls i köket.
- [03-turbo-active-hud.png](03-turbo-active-hud.png): Under aktiv Kaffeturbo (efter 1,8 s pop) — kompakt `"Kaffeturbo!"`-skylt med nedräkningsmätare upptill i mitten och skiftande regnbågsram.
