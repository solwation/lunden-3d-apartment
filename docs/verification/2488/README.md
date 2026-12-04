# Kvällsreflex i L1007:s verandadörr

[#2488](https://github.com/solwation/lunden-3d-apartment/issues/2488) är öppet. Mätningen avgränsar skillnaden till glaspanelen i den nedre verandadörren och provar en privat Unreal-prototyp. Bilderna kommer från huvudgrenen vid `05e5d74a313586703b96ee685bda014ffe3df9eb` och den revisionens privata verifieringsmiljö.

## Samma glas i webb och Unreal

Kameran står kvar i vardagsrummet nära soffan. Bilderna är 640 × 360 i båda motorerna, kl. 14 och 22 den 21 juni i klarväder. Windows körde UE 5.8.4 med D3D12, Hög och VSM, dolt och tyst med syntetisk lokal profil. Webben använde sin ordinarie renderloop och blev färdig med rummets samtliga sex kubytor i varje fas. A/B/A visar först ordinarie glas, sedan dolt glas och slutligen ordinarie glas återställt. Endast `door_l0_x95_z1270__1` ändrades i jämförelsen.

| Renderer | Dag | Kväll |
| --- | --- | --- |
| Webb | [Ordinarie](stock-web/day-stock.png), [dolt glas](stock-web/day-hidden.png), [återställt](stock-web/day-restored.png) | [Ordinarie](stock-web/evening-stock.png), [dolt glas](stock-web/evening-hidden.png), [återställt](stock-web/evening-restored.png) |
| Unreal | [Ordinarie](stock-unreal/day-stock.png), [dolt glas](stock-unreal/day-hidden.png), [återställt](stock-unreal/day-restored.png) | [Ordinarie](stock-unreal/evening-stock.png), [dolt glas](stock-unreal/evening-hidden.png), [återställt](stock-unreal/evening-restored.png) |

| Kvällens mottagare | Webb med glas Y | Webb dolt Y | Unreal med glas Y | Unreal dolt Y | Skillnad i glasets nettobidrag Y |
| --- | ---: | ---: | ---: | ---: | ---: |
| Uteplatsplattor | .186936 | .077506 | .090251 | .098784 | +.117963 |
| Gårdens gräs | .063070 | .013912 | .021161 | .022433 | +.050430 |
| Fasadtegel | .048996 | .007106 | .009966 | .009701 | +.041625 |

Y är linjär luminans från bildens sRGB. Glaseffekten är skillnaden mellan bilder med och utan panelen, vilket fångar både absorption och reflex. När panelen döljs är alla tre Windowsytorna ljusare i kameran. Skillnaden i panelens nettobidrag förklarar kvällsskillnaden i de tre rutorna. Webbens glas höjde samtidigt alpha från .10 på dagen till .317351 på kvällen och gav gain 2.811262. I webbbilderna blev ordinarie och återställd bild byteidentiska. Unreals tio låsta kontrollrutor låg inom .00181 Y efter återställning.

## Lokal rumskub som prov

Den privata kandidaten använde en 64-px HDR-kub på källans rumsposition, `[289.9602, 1002.0002, 130.0]` cm i Unreal. En avläsning av sex kända färgriktningar bekräftade kubens orientering. Den undersökta rutan uteslöts ur fångsten. I spelprovet byttes bara dess material tillfälligt. De övriga sju glasytorna, Silvia-lampan, världens exponering och ljusväg kontrollerades. Kvällsvarianten använde originalets tidskurva och samma lampors faktiska tända eller släckta läge. Kubens mipkedja approximerar webbens PMREM.

| Kvällens mottagare | Ordinarie Unreal Y vid kandidatpasset | Kandidat Y | Återstående gap mot webb Y |
| --- | ---: | ---: | ---: |
| Uteplatsplattor | .090454 | .092672 | .094264 |
| Gårdens gräs | .021156 | .027025 | .036045 |
| Fasadtegel | .010014 | .021987 | .027010 |

Gräsets gröna andel gick från .789 till .618, med .507 i webbreferensen. Kvällens två inomhuskontroller, utifrån-in-bilden och frånvaron av en färdig kub passerade sina avvikelsetrösklar. Resultatet visar en riktad ändring, med huvuddelen av kvällens luminansgap kvar. [Ordinarie kväll](candidate/evening-stock.png), [kandidat](candidate/evening-candidate.png), [återställd kväll](candidate/evening-restored.png).

## Dagsavvikelse och faktisk GPU-avläsning

Första kandidatpassets förregistrerade dagskontroll på .012 Y föll. Plattor, gräs och tegel ökade .03271, .02513 respektive .01519 Y under B, medan återställd bild höll sig inom .00149 Y från A i de fem rutorna. [Första ordinarie dagen](candidate/day-stock.png), [första dagskandidaten](candidate/day-candidate.png), [första dagens återställning](candidate/day-restored.png).

I ett separat osparat prov läste GPU:n samma anslutna materialnoder som glaset använder. Dagsljus, ström och kurvans uträknade styrka stämde i alla sex fall med och utan en färdig kub. GPU:n läste styrkan 0 på dagen, .905273 när kvällsrummet var tänt och .271484 när samma rum var släckt. De beräknade kvällsvärdena var .905631 och .271689. Med kuben avstängd blev styrkan 0 i alla faser.

Samma bakade kandidat höll den nya normala dagens A/B/A inom .00117 Y med kub och .00099 Y utan kub. Återställningen avvek högst .00151 Y. Den första dagsavvikelsen återkom inte i omprovet och orsaken är ännu okänd. [Ny ordinarie dagsbild](readback/day-ready-stock.png), [samma kandidat](readback/day-ready-candidate.png), [återställt](readback/day-ready-restored.png).

Samtliga ordinarie 295 authored och 6 644 genererade filer behöll sina kontrollerade SHA-värden. Fem privata genererade diagnospaket tillkom i förberedelsen. GPU-omprovet lämnade även dessa byteidentiska. [Råvärden, fasta bildrutor och filkontroll](measurements.json).

En levererbar ändring behöver källbunden rumstillhörighet i normal export och en styrenhet för rätt panel. Den behöver behålla det ordinarie glaset när rummet eller en färdig kub saknas, återanvända en cache och uppdatera den vid relevanta tids-, lamp- och strömövergångar. Prestanda och stabil bild behöver verifieras i ordinarie gång in och ut ur rummet, inklusive dagsljus, kvalitetsfallback och omstart. Kvällens tre mottagarvärden och den första dagsavvikelsen förblir öppna kontrollpunkter. Relaterade glasfrågor har separat scope. [Glas utifrån in](https://github.com/solwation/lunden-3d-apartment/issues/2388), [allmän transparens](https://github.com/solwation/lunden-3d-apartment/issues/2459).
