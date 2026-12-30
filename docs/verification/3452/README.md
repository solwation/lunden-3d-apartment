# Loft med skrivbord i Windows · #3452

Windowsproven använder Unreal Editor 5.8.4, den sammansatta Lunden-kartan och tillfälliga sparprofiler. De läser och skriver möbel- och materialpaket över en lokal filbrygga. Ingen möbel i det gemensamma hemmet ändrades. [Webbprovet](../3451/README.md) är referensen för modell, placering och kameror.

Samtliga 20 kontroller av sängarna och 34 av skrivbordet gick igenom. Rumsprovet och det sista skrivbordsprovet kördes i separata editorprocesser. Utbytet med andra klienter prövades med lokala svar i bryggans format. Ingen installerad utgåva eller extern server ingick.

## Jämför samma rum

| Läge | Webb | Windows |
| --- | --- | --- |
| Våningssäng på ursprungsplatsen | [Webb](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/eac021eaac6d63a6c179d352ce7692aef99db423/docs/verification/3451/before/desktop-bunk.png) | [Windows](original.png) |
| Loftsäng med tom bordsskiva | [Webb](../3451/desktop-empty.png) | [Windows](empty.png) |
| Stationär dator, lampa, böcker och hörlurar | [Webb](../3451/desktop-room.png) | [Windows](room.png) |
| Skrivbord på nära håll | [Webb](../3451/desktop-desk.png) | [Windows](desk.png) |

[En bärbar dator](laptop.png) · [Obäddat loft](rumpled.png) · [Bäddat loft](made.png) · [Tillbaka till våningssäng](restored.png)

## Kontrollera modellen och placeringen

```sh
node tools/unreal-engine/loft-bed.mjs --check
node --test tools/unreal-engine/tests/loft-bed.test.mjs cloudflare/layout.test.mjs cloudflare/materialcatalog.test.mjs
```

Modellprovet jämför de 24 loftvarianterna med Foundrys geometri, färger, texturer, liggplats, täcke och bordets fria ytor. Samma 39 delar, 21 material och sex texturer används i båda rummen. Den första sängen står från början på (70, 152, 325) cm och den andra på (505, 1110, 325) cm, vriden 180°.

För Windowsproven behövs en importerad värld med aktuell möbelgraf och aktuella hand- och bäddningskomponenter. Vid kontrollen användes den tidigare importerade kartan med ombyggda komponenter och nya bindningar på de befintliga möbelmottagarna. De berörda måtten och tygytorna i CI-exporten efter #3451 överensstämmer med den kartan.

```powershell
tools/unreal-engine/run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_furniture_loft -ExtraArgs "-ResX=1280 -ResY=800"
```

## Två oberoende möbelval

[Resultat från rum och bäddning](result.json)

Båda ursprungsplatserna är för trånga. Det första försöket med `/möblera säng tom` stoppades. Efter att byrån flyttats från y = 283 till 380 cm var läslampan fortfarande i vägen. Först när sängen stod på (80, 220, 325) cm gick det att prova alla tre bordsvarianterna.

I det första rummet avbröts förhandsvisningarna av det tomma bordet och den bärbara datorn. E bekräftade `/möblera säng stationär 7`. Windows skickade första möbelns id, ytan `variant`, värdet `loft-desktop-7` och ursprungsversionen 0. Bryggan svarade med det valet och en annan variant i andra rummet. En äldre uppdatering lämnade den nyare versionen orörd. Det andra rummets inkommande val används här för att prova mottagaren oberoende av den lokala placeringskontrollen.

Varje loft hade ett aktivt bäddnummer och en tillgänglig sovplats. Siktespunkten och ögonpositionen sammanföll. Täcket visades i ett av två lägen, med samma grundform och en enda deformation från webbmodellen. Bäddningen på det första loftet ändrade räknaren en gång. Ett inkommande byte av bäddningen på det andra loftet lämnade det första orört. Vid återgång till originalen fick båda sängarna tillbaka sina respektive två sovplatser. Första sängens obäddade underslaf och bäddade överslaf behöll sina tillstånd.

## Kopp på det fria bordet

[Placering](cup/placed.png) · [Efter omstart](cup/restored.png) · [Upplockad](cup/picked.png) · [Mätningar](cup/result.json)

Tangentbordet och en punkt för nära bordskanten nekades. Vid (−23, 42) cm på bordet fick själva koppen plats men handtaget gick utanför den fria ytan vid −90°. Efter fyra registrerade steg med R, till +90°, godtogs exakt samma punkt. I det första försöket registrerade spelet bara tre av fyra korta tryck. Slutprovet väntar längre mellan trycken och räknar verkliga vridningar.

Koppen ställdes sedan vid (−23, 46) cm. Den blockerade både en andra kopp på samma punkt och byte till våningssäng. Bäddningen påverkade inte koppen. Sängen flyttades från (80, 220, 325) till (180, 290, 325) cm och vreds 180°. Därmed flyttades koppen från (57, 266) till (203, 244) cm på samma höjd av 398,1 cm i världen och vreds från +90° till −90°. Efter omstart utan anslutning var loftet obäddat som före avslut och koppens läge och vinkel oförändrade. Siktet hittade koppen, föremål 118 kom till handen och spärren mot byte till våningssäng släppte.

Bilderna följer bordet. Jämför därför koppens läge mot datorn och böckerna även efter att rummet bakom har ändrats. Upptagningen kontrolleras också via föremålsnumret i handen. Kameran är fristående från spelarens ögon.

Webbreferensen visar en kopp på höger sida vid musmattan. I Windows provas i stället den smala ytan mellan datorlådan och tangentbordet, där handtagets riktning avgör om koppen får plats. Den högra placeringen ingår också i modellprovet. Bilderna av rummets olika möbelval tas innan någon kopp ställts dit.

## Byggkontroller

34 prov av modell, placering och material samt elva Pythonprov av import och sparisolering gick igenom. Startprogrammets 15 möbelprov omfattade samtliga 25 val för vardera sängen. Möblernas byggstämpel var `2c5ba60547f6`. Under ombyggnaden rapporterade den gemensamma rumskomponenten tillfälligt saknade funktioner. Omkontrollen i en ny editorprocess gav noll fel och noll varningar. Handkontrollen rapporterade elva äldre fall där inventariet använder handikonen som ersättning.

## Bildskillnader

Rums- och skrivbordsbilderna använder samma lokala kameravinklar som på webben. I Windows är skärmbilden mörkare, fläktbladen tydligare och ljuset på väggar och golv varmare. Jämför också lampan, byråns beslag och detaljerna på fönsterbrädan. Ljus och material följs i [#3095](https://github.com/solwation/lunden-3d-apartment/issues/3095) och [#3096](https://github.com/solwation/lunden-3d-apartment/issues/3096). Spelarens hand i webbilden tillhör förstapersonsvyn. I Windows används en separat kamera för att visa hela möbeln.
