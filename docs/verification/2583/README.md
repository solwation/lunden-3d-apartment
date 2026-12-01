# Upplösningsval och bildtider i installerade Unreal L1007

Proven kördes den 1 december 2026 på OLW-B-W11, Windows 11 Pro bygge
26300 och Core i7-10850H. Windows processräknare knöt Shipping-processens
aktiva 3D-motor till Quadro P620 med samma LUID som i DXGI-inventeringen.
Klienten valde grafik-API själv. Signerad 0.2.8/innehåll 10 har
D3D12/SM6 som Windows-standard.

## Felbild

I signerad 0.2.8 från `e3570246` sparades valet 1280 × 720 samtidigt
som det kantlösa fönstrets klientyta var 1920 × 1080. Två 20-sekunders
tester av samma klient med ett verkligt fönster på 1280 × 720 gav
högre bildfrekvens och korta bildintervall med samma grafiknivå 2.

| 0.2.8 | Klientyta | Median-FPS | p95 | p99 | Intervall över 100 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Entréplan, kantlöst | 1920 × 1080 | 19,43 | 53,8 ms | 440,07 ms | 6 |
| Övervåning, kantlöst | 1920 × 1080 | 20,42 | 51,77 ms | 449,24 ms | 10 |
| Entréplan, fönster | 1280 × 720 | 37,48 | 27,83 ms | 28,99 ms | 0 |
| Övervåning, fönster | 1280 × 720 | 40,18 | 26,24 ms | 27,01 ms | 0 |

Fönsterkontrollen bytte bara den syntetiska profilens fönsterläge.
Grafiknivå 0 var en ytterligare kontroll i 1920 × 1080 och gav
72,31 median-FPS utan intervall över 100 ms. Med grafiknivå 2 och
filövervakning fortsatte det ordinarie autosparandet ungefär varannan
sekund. Två av fyra långa bildintervall saknade en närliggande
sparskrivning. Den lägre profilen sparade lika ofta utan motsvarande
stopp. Kommandoradsförsök med begärd skala 58 och 67 procent i det
kantlösa Shipping-fönstret tog inte bort stoppen. En separat Unreal-
kontroll visade dessutom att en egen skala gör grafiknivån anpassad.

## Ändring

När en spelare har sparat en upplösning som får plats på Windows-
skrivbordet öppnas ett vanligt fönster för mindre storlekar. Valet av
hela skrivbordsstorleken öppnas kantlöst. Den befintliga menyn och
sparfilen används. Det jämförda alternativet behåller samma valda
grafiknivå. [Källändring](https://github.com/solwation/lunden-3d-apartment/commit/17ebd98644493433aa2310e6814a0baa1c019045).

Unreal 5.8.4 byggde om fyra låsta Blueprint-tillgångar. En ny process körde
builderns `--check` med spec `39ce35f3ad60c427`. Det faktiska
PIE-provet körde det befintliga menyflödet, kontrollerade tre
fönsterlägesfall och läste tillbaka grafiknivå 1 och 1024 × 768 sedan
testet först valt en annan upplösning. Automatiken gav noll fel och
noll varningar. [Exportkontroll](https://github.com/solwation/lunden-3d-apartment/actions/runs/46628112420) ·
[Pages](https://github.com/solwation/lunden-3d-apartment/actions/runs/46628112413).

## Samma rutt i det nya Shipping-paketet

Det nya lokala Shipping-paketet 0.2.9/innehåll 11 från `17ebd986` kördes utan fönsterflaggor så att klienten själv läste inställningarna ur sparfilen och menyn. Samtliga 14 körbara filer i arkivet hade giltiga Authenticode-signaturer, och varje prov gick med grafiknivå 2 (`sg.ResolutionQuality=87`), `-NoSound` och faktiskt rörelseavstånd över 108 cm.

| 0.2.9 (`17ebd986`) | Sparad upplösning | Klientyta (läge) | Median-FPS | p95 | p99 | Max | Intervall över 100 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Entréplan, sparad 720p | `1280x720` | 1280 × 720 (fönster) | 37,49 | 28,06 ms | 29,24 ms | 34,02 ms | 0 |
| Övervåning, sparad 720p | `1280x720` | 1280 × 720 (fönster) | 40,26 | 25,99 ms | 27,29 ms | 32,06 ms | 0 |
| Entréplan, menyval `1280x720` → `1280x768` | `1280x768` | 1280 × 768 (fönster) | 34,82 | 29,65 ms | 30,43 ms | 31,76 ms | 0 |
| Entréplan, omstart efter menyval | `1280x768` | 1280 × 768 (fönster) | 35,79 | 29,13 ms | 30,16 ms | 447,29 ms | 1 |
| Entréplan, utan sparad upplösning | *(ingen)* | 1920 × 1080 (kantlöst) | 18,89 | 430,00 ms | 443,57 ms | 448,65 ms | 16 |

Menyprovet öppnade i 1280 × 720 (`settings-before.png`), valde `1280x768` direkt i den riktiga inställningsmenyn (`settings-selected.png`, yttre fönster 1296 × 807) och sparade både `LundenSave.sav` (`graphics.resolution=1280x768`) och `GameUserSettings.ini` (`FullscreenMode=2`, `1280 × 768`). Omstartsprovet startade från exakt samma sparfil (`82e170d1...`) och återställde klientytan 1280 × 768 och spelarens sparade position (`restart-windowed.png`), med 35,79 median-FPS och ett enstaka intervall över 100 ms (447,29 ms vid 7,09 s av 699 intervall; p99 låg på 30,16 ms). Kontrollen utan sparad upplösning visar att skrivbordets fulla storlek (1920 × 1080) fortsatt öppnas kantlöst och att Quadro P620 med grafiknivå 2 i full 1080p fortfarande slår i återkommande bildtidsstopp.

Den smala svarta kanten runt de fönsterbundna bilderna kommer från Windows 11:s osynliga fönsterram som `PrintWindow` fångar i det yttre fönstret (1296 × 759 för 1280 × 720 respektive 1296 × 807 för 1280 × 768). Övriga synliga avvikelser i bilderna spåras redan i öppna ärenden (bland annat fönsterikonen i #2417, Silvia-skärmens ton i #2482 och glas/gardiner i #2461, #2549 och #2560).

Mätningen använder [PresentMon 2.6.0](https://github.com/GameTechDev/PresentMon/blob/v2.6.0/README-ConsoleApplication.md)
för CPU-startintervallen hos den egna Shipping-processens enda
DXGI-swapchain. Bildtagningen låg utanför samtliga mätfönster. De
syntetiska profilerna använde samma sparpunkter, samma inmatning och
ett privat skrivbord utan skrivbordsväxling. Spelfönstrets klientyta,
hela fönsterbilden och det sparade upplösningsvärdet redovisas
separat från den körningens interna renderingsskala.
