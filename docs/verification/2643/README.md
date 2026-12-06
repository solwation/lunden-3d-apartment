# #2643 · Kaffets ljud i Unreal

Kaffebryggaren i Windows-versionen låter nu som på webben: klick på strömbrytaren, kannans vatten som hälls i tanken,
skopan i burken och i filtret, bryggningens sjudande och droppande, kaffet som hälls i koppen och klicket när kannan är
klar. Ett strömavbrott tystar bryggningen och den fortsätter där den var när strömmen kommer tillbaka, också efter en
omstart av spelet. Allt kontrollerades tyst: Unreals slutliga utgång stod på noll (`au.LinearGainScalarForFinalOutut=0`)
och ljudet spelades in från mixern före enhetsutgången.

## PIE i Unreal 5.8.4, 6 december 2026

`test_coffee_audio` (`-RenderOffScreen`, levande men tyst mixer, isolerad sparprofil) på `L_Lunden` efter
`build_coffee.py`. Exporten kom från `ec9f78b5` (den officiella exporten, se muggen nedan). Resultat:
`LUNDEN_COFFEE_AUDIO_OK`, 16 av 16 kontroller, editorn avslutades med kod 0. [Tillstånd och ljudlogg](unreal-result.json).

| Steg med E | Hördes (plats inom 2 cm) |
| --- | --- |
| Strömbrytaren på en tom bryggare | klick vid bryggaren, ingen bryggning, ingen röst |
| Kannan fylls vid den rinnande kranen | klick vid bryggaren (som webbens `fillJug`) |
| Kannan töms i tanken | hällning vid tankens vatten |
| Skopan fylls, töms i filtret, fylls igen och hängs tillbaka | `scoop-fill` vid burken, `scoop` vid filtret, `scoop-fill`, klick vid burken |
| Strömbrytaren | klick och bryggrösten från vågens början |
| Strömavbrott efter 4 s | rösten tonas ut (0,3 s), kannan pausar |
| Strömmen tillbaka efter 1,5 s | rösten fortsätter vid bryggtiden 4,02 s med 1,5 s intoning |
| PIE stoppas mitt i och startas om | den sparade kannans röst fortsätter vid 6,56 s; klick när kannan är klar, rösten klingar ut själv |
| Skåpdörren, koppen på bänken, kannan över koppen två gånger | klick vid dörren; hällning vid koppen, sedan bara klick (koppen full) |

- [Pågående bryggning efter strömavbrottet](brewing.png): den tända bryggaren med vatten i tanken.
- [Servering](served.png): den randiga koppen på bänken och kannan i handen. Ingen ånga över koppen, se nedan.

Det befintliga `test_coffee` (#2341, utan ljudenhet) passerade också med de nya ljuden. Utan ljudenhet ger
`SpawnSoundAtLocation` ingen röst; `SoundBrew` hoppar då över intoningen i stället för att ge Blueprint-fel.

## Tyst jämförelse med webbsyntesen

Webbens egna funktioner (`sfx.click`, `pour`, `scoop`, `brew`) renderades i Chromium med `OfflineAudioContext`, torrt och
utan mastervolym (`tests/coffee-audio-browser.cjs`). Webbens strömavbrott (`stop()` och en ny `sfx.brew(pos, 18 − t)`)
följde Unreals inspelade tidslinje. `tests/coffee-audio-compare.py` jämför: [mätvärden](coffee-audio.json),
[kurvblad](coffee-audio.png) (webb mörk, Unreal ljus).

| Ljud | Nivå webb / bakad (dBFS) | Längd till −40 dB | Spektral tyngdpunkt webb / bakad | Hölje r | Mixern: vågform / topp |
| --- | --- | --- | --- | --- | --- |
| klick | −28,53 / −28,88 | 0,015 / 0,015 s | 12 665 / 11 845 Hz | 1,000 | 0,79 / −0,5 dB |
| hällning (1,2 s) | −45,39 / −45,36 | 0,960 / 0,955 s | 1 124 / 1 110 Hz | 0,998 | 1,00 / −0,2 dB |
| skopa i filtret | 16 dragningar −49,8…−48,9 / −49,15 | 0,37…0,46 / 0,44 s | 5 371…9 798 / 8 037 Hz | 0,69 (dragningarna 0,48…0,70) | 0,96 / +0,3 dB |
| skopa i burken | 16 dragningar −49,3…−48,0 / −48,22 | 0,19…0,26 / 0,26 s | 7 136…9 883 / 9 224 Hz | 0,74 (dragningarna 0,44…0,81) | 0,96 / +0,3 dB |
| bryggning 18 s | −39,60 / −39,55 | 17,94 / 17,94 s | 613 / 611 Hz | 0,94 (100 ms) | — |

Skopans tio korn faller på slumpade tider med slumpad styrka; webben drar nya varje gång, Unreal spelar en fast dragning
som ligger inom webbdragningarnas spridning (nivå, tyngdpunkt, längd, och höljet mot dragningarnas medel minst lika bra
som den minst typiska webbdragningen).

Bryggningen med strömavbrott: modellen av det Unreal spelar mot webben, hölje r 0,975, nivå under bryggning −38,9 / −39,1
dBFS och efter återkomsten −38,9 / −39,1 dBFS. Mixerns inspelning: hölje r 0,94 efter 0,06 s förskjutning, nivån under
avbrottet −65,89 dBFS, lika med världens egna ljud före strömbrytaren (−65,88 dBFS) och 22,7 dB under bryggningen;
efter återkomsten 0,03 dB från nivån före. Mixerns bryggnivå (−43,2 dBFS) ligger 4 dB under den torra webbrenderingen
som spelas mitt i lyssnaren: den positionerade rösten panoreras (−3 dB per kanal) en dryg meter från bryggaren. Vågformen i den första provkörningens inspelning hittades vid 4,83 s i vågen 0,84 s efter
återkomsten (förväntat 4,85 s) och vid 8,57 s 2 s in i den omstartade kannan (6,57 + 2): `StartTime` söker rätt i den
komprimerade vågen. Omstarten: −43,1 dBFS fram till slutet, −58,1 dBFS 0,35–0,6 s efter klicket (vågens egen avklingning)
och −65,2 dBFS efter 1,4 s.

## Lundens mugg

Kommentaren om etiketten på `coffee-cup-2-1-material`: den officiella exporten (körning 47308635339, `l1007-coffee.glb`
SHA-256 `eb9b309a…`) och den `Import/l1007-coffee.glb` som Unreal-projektet byggdes från här är byte för byte samma fil;
alla fem baskulörer (tre koppar, burken och locket) har 0 avvikande pixlar. Skillnaden på 2 232 pixlar gällde alltså
den lokala avgränsade exporten, inte den mugg spelet använder. En ny lokal avgränsad export (`6fb5e64b`, WSL och
Playwrights Chromium) gav samma fil som vid #2341 och exakt samma 2 232 pixlar, alla i texten "Lunden L1007"
(x 283–485, y 42–61). `src/cups.js` skriver den med det generiska `bold 26px sans-serif`, som varje dator löser till sitt
eget typsnitt; huset, pilen, alfa och geometrin är identiska. Webbens egen mugg varierar på samma sätt mellan enheter, så
det är ingen skillnad mellan webb och Unreal. [Etiketterna och skillnaden](mugg.png) (officiell, lokal, avvikande
pixlar i rött), [mugg.json](mugg.json).

## Kända avvikelser

- Webbens brus och skopkorn dras på nytt varje gång; de bakade vågorna är en fast dragning (samma statistik, se tabellen).
- En nystartad PIE startar mixern ungefär 0,4 s efter spelklockan, så en återställd kannas röst ligger så mycket efter;
  kannan klickar därför lite före vågens slut, som sedan klingar ut av sig själv.
- Mixern lägger till projektets rumsklang (0,03–0,30 s längre svans), som den torra webbrenderingen saknar med flit.
- Ångan över koppen och kaffedammet när skopan töms i filtret syns på webben men inte i Unreal: #2875.
