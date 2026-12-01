# Slutprov av installerad Windows 0.2.8 och publicerad webb

Proven genomfördes den 1 december 2026. Windows körde den signerade
utgåvan **0.2.8, innehåll 10**, från revision
`e3570246e766afb610b0f5cedffa60d0699effd9`. Publicerad webb körde
`0d2f7fc` med innehållsrevision `c20d99fb871e`.

## Från webbkälla till installerad klient

Den officiella exporten från Windows-byggets revision omfattade 14 zoner
och 9 446 noder. Bygget importerade om fyra GLB-filer och verifierade hela
fasadkontraktet och attributen på 2 490 glastrianglar från de
smala fasadrutorna i #2455. Unreal 5.8.4 kokade 5 906 paket, och
arkivet passerade signaturkontrollen.
[Export](https://github.com/solwation/lunden-3d-apartment/actions/runs/46587898936) ·
[Signering test](https://github.com/solwation/lunden-3d-apartment/actions/runs/46591588300) ·
[Signering stabil](https://github.com/solwation/lunden-3d-apartment/actions/runs/46592179596) ·
[Kedja och byggkvitto](https://github.com/solwation/lunden-3d-apartment/blob/c6b6ab59969cb2ff45e8c6d4a2e3bc46db579d09/docs/verification/2567/README.md).

Uppdateringen från **0.2.7/9** hämtade tre ändrade arkiv i respektive
signerad kanal. Varje kanal återanvände 20 filer.

| Fil | Hämtade byte per kanal |
| --- | ---: |
| `Lunden-Windows.pak` | 11 450 093 |
| `Lunden-Windows.ucas` | 375 674 448 |
| `Lunden-Windows.utoc` | 1 358 210 |
| Summa | 388 482 751 |

Båda kanalerna startade klienten två gånger medan uppdaterarens HTTP var
spärrad. Föregående installation, VSync och sparfilen bevarades.
Uppdateraren lämnade den äldre syntetiska sparfilen byteidentisk, och
spelet migrerade och sparade dess namn, utseende och ID. På OLW-WIN10
läste samma signerade version in den sparade spelpositionen med 0 cm
avvikelse samt minikarta på och huvudvolym 50 procent.
[Testkvittot](https://github.com/solwation/lunden-3d-apartment/blob/c6b6ab59969cb2ff45e8c6d4a2e3bc46db579d09/docs/verification/2567/windows-test-install.json) ·
[Stabilkvittot](https://github.com/solwation/lunden-3d-apartment/blob/c6b6ab59969cb2ff45e8c6d4a2e3bc46db579d09/docs/verification/2567/windows-stable-install.json) ·
[Meny och inställningar på OLW-WIN10](https://github.com/solwation/lunden-3d-apartment/issues/2364#issuecomment-7305903542) ·
[Gård och återläst sparfil](https://github.com/solwation/lunden-3d-apartment/issues/2364#issuecomment-7306279896).

## Installerad interiör på OLW-B-W11

OLW-B-W11 körde Windows 11 Pro, bygge 26300, med Intel Core i7-10850H.
Adapterinventeringen gav NVIDIA Quadro P620, drivrutin 32.0.15.8267, och
Intel UHD, drivrutin 31.0.101.2145. Den separata Unreal-processen för
ljudprovet loggade att D3D12 valde Quadro P620. Shipping-provet bad om
D3D12/SM6 och inventerade maskinens adaptrar.

Den isolerade spelkopian matchade SHA-256 för alla 23 spelfiler i det
signerade stabila manifestet, sammanlagt 617 316 141 byte. Alla 14
EXE- och DLL-filer hade giltig Authenticode. Varje körning använde en
egen syntetisk Unreal-sparfil och ett privat Win32-skrivbord utan
skrivbordsväxling. Inmatning och bilder var bundna till spelprocessens
fönster. Shipping kördes med `-NoSound`. Samtliga fem rutt- och mätprov stängde
normalt med processkod 0.

- **Entrén.** Enter öppnade spelet. E öppnade entrédörren. Efter W visade
  hela bilden hallen och sparfilen hade flyttats 202,45 cm från
  utsidan. K dolde minikartan och Escape öppnade pausmenyn.
- **Entréplanet.** En separat sparpunkt i hallen gav verklig förflyttning
  113,95 cm mot vardagsrummet.
- **Övervåningen.** En separat sparpunkt vid dörrarna på övre plan gav
  111,78 cm uppmätt förflyttning och en egen minikarta för övre plan.

Grafiknivå 2, minikarta, FPS-visning och huvudvolym 50 procent
förinställdes i de syntetiska sparfilerna. Fönsterbilderna är 1920 × 1080.
Spelets sparfil och `GameUserSettings.ini` angav 1280 × 720, med
kantlöst helskärmsläge och kvalitetsinställningen 87 procent för
upplösningsskalan. VSync var av. Den faktiska interna renderingsupplösningen återstår
att verifiera. [Rutt- och bildkvitton](windows-route.json).

## Bildtider

PresentMon 2.6.0 filtrerade på varje faktisk Shipping-process och
en enda DXGI-swapchain. CSV-filerna innehåller varje registrerat
CPU-startintervall från de 20 sekunder långa mätfönstren. Värden för
bildvisning på fysisk skärm hör till ett separat förgrundsprov.
[PresentMons dokumentation](https://github.com/GameTechDev/PresentMon/blob/v2.6.0/README-ConsoleApplication.md).

| Rutt | Intervall | Aggregerad FPS | Median FPS | p95 | p99 | Längsta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Entréplan | 350 | 17,57 | 19,19 | 53,51 ms | 430,03 ms | 460,71 ms |
| Övervåning | 361 | 18,07 | 20,55 | 50,76 ms | 434,86 ms | 471,42 ms |

Båda mätfönstren täckte kort gång och sedan stillastående spelvy. Inga
bilder togs under dessa två fönster. Fem respektive sju intervall över
100 ms återkom även här. De tidigare mätningarna under bildtagning gav medianer inom
0,13 FPS från de separata mätningarna, och båda uppvisade långa
avbrott. Detta visar styrbarhet tillsammans med en avgränsad
prestandarest. Filernas tidsstämplar validerades mot de loggade
intervallen. [Entréplan](downstairs-perf-frametimes.csv) ·
[Övervåning](upstairs-perf-frametimes.csv).

## Ljud

Projektets `Editor.Python.Lunden.test_audio_render` körde med Unreal 5.8.4
på OLW-B-W11. De autentiska ljudtillgångarna, parametrarna och provskriptet
matchar källan till Windows 0.2.8. Unreal loggade att
`au.LinearGainScalarForFinalOutut=0`; provet kontrollerade värdet före
inspelning och vid skapad spelare. Inspelningen tog signalen före
högtalarutgången. Automation passerade med processkod 0 och en
nätverksvarning om en separat anslutningskontroll.

De 45 stereoklippen innehöll mätbar signal i 48 kHz/16 bit. De täckte
nio fotstegsytor, vind, omgivningsmatta, regn och hagel inne och ute,
ljud vid öppet fönster samt åska nära och på avstånd. Projektets
ljudjämförelse mot webbens syntes passerade. Största avvikelsen bland
jämförda RMS-nivåer var 1,65 dB mot gränsen 2 dB.
Det fördröjda åskljudet startade efter 1,01 sekunder
vid begärda 1,0 sekunder.
[Automation och ljudnivåer](audio-mixer.json) ·
[Jämförelse mot webbsyntesen](audio-web-comparison.json).

## Publicerad webb

Chromium 145 med WebGL 2 i programvaruläge hämtade den publicerade
Pages-sidan. Datorprofilen 1100 × 700 visade startvalen **Mus &
tangentbord** och **Touch**, och iPhone 13-profilen 844 × 390
visade **Börja** med touch aktiv. Båda nådde startmenyn utan
okontrollerade sidfel. Provet använde `test=lazy` och grafiknivå 0,
samt webbens `lowmem` i mobilprofilen. Skrivande anrop från de
syntetiska profilerna spärrades före nätverket. Topplistesvaret
ersattes med en tom lista i provet. Startbilden på mobilen togs
efter en normal scroll till knappen.

Pages-artefakten från den lyckade körningen omfattar 811 webbfiler.
Granskningen hittade noll Unreal-paket, byggverktyg, installerare eller
Git LFS-pekare. Fem hämtade publicerade kärnfiler var byteidentiska
med artefakten enligt SHA-256. De tre provade adresserna för
Unreal-projektfil, Windows-arkiv och byggskript gav HTTP 404.
[Publicerad webb](https://solwation.github.io/lunden-3d-apartment/) ·
[Pages-jobbet](https://github.com/solwation/lunden-3d-apartment/actions/runs/46616943633) ·
[Webbläsarprov](pages-browser.json) · [Artefaktinventering](pages-artifact-inventory.json) ·
[Livekontroll](pages-live-inventory.json).

## Kvarvarande prov och åtgärder

De återkommande bildstoppen och den faktiska upplösningen följs i
[#2583](https://github.com/solwation/lunden-3d-apartment/issues/2583).
Ljudsignalen och volymresponsen i den signerade klienten följs i
[#2584](https://github.com/solwation/lunden-3d-apartment/issues/2584).
[Slutkommentar med samtliga tio bilder](https://github.com/solwation/lunden-3d-apartment/issues/2364#issuecomment-7307747364).
