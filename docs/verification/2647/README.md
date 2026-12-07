# Väggmöbler och en möbelgrupp i Unreals möbleringsläge (#2647)

Unreals möbleringsläge flyttar nu, utöver garderobsblomman från #2339, vinstället, stringhyllan, vardagsrumstavlan,
ananasspegeln och TV-bänken med TV:n på. Vilka möbler som hänger på vägg, får byta våning eller står på en annan möbel
läses ur webbens egen källa (`src/furniture.js` `picture`, `src/rearrange.js` `crossesLevels`, `usesSupport`, `NAMES`).
Resten av webbens flyttbara möbler, där något annars skulle bli kvar på exportplatsen, är #2845.

Unreal 5.8.4 (D3D12, dold editor med `-RenderOffScreen`), kartan `L_Lunden` kl. 14 utan väder, export från `6caaac2e`.
Webben togs med `tools/rearrange2647browser.cjs` från samma kameror och med samma sparade poser
(`?test=lazy&shot&month=6&day=15&freeze&weather=clear&time=14`).

## Tavlan på väggen

| Vy | Webb | Unreal |
| --- | --- | --- |
| Före | ![](web-painting-before.jpg) | ![](unreal-painting-before.jpg) |
| Förhandsvisning, vriden 45° med `/möblera vrid` | | ![](unreal-painting-preview.jpg) |
| Efter, samma kamera | ![](web-painting-after-same.jpg) | ![](unreal-painting-after-same.jpg) |
| Efter, kameran mot tavlan | ![](web-painting-after.jpg) | ![](unreal-painting-after.jpg) |

## TV-bänken med TV:n som grupp

| Vy | Webb | Unreal |
| --- | --- | --- |
| Före | ![](web-bench-before.jpg) | ![](unreal-bench-before.jpg) |
| Förhandsvisning, bänken vriden 45° och TV:n följer med | | ![](unreal-bench-preview.jpg) |
| Efter, samma kamera | ![](web-bench-after-same.jpg) | ![](unreal-bench-after-same.jpg) |
| Efter, kameran mot bänken | ![](web-bench-after.jpg) | ![](unreal-bench-after.jpg) |

## Prov

- `tools/unreal-engine/tests/test_furniture_rearrange.py` (PIE med riktiga E-tryck och chattkommandon, isolerad
  filbrygga): 32 av 32 kontroller. E väljer tavlan, som avvisas på golvet och på soffan, vänds ut från väggen, vrids som
  på webben, avbryts utan att något skickas och sparas ensam från basrevision 0. TV:n väljs inte ensam utan följer med
  bänken. Ett E väljer bänken utan att placera den, bänken avvisas på vägg, vrids 45°, och bänk och TV sparas i en
  operation. En äldre layout skriver inte över de nya poserna, poserna kommer tillbaka efter en ny spelstart, en
  konflikt visar den nyare layouten och `/möblera återställ` skickar bänken och TV:n tillbaka till exportplatsen.
  [Mätningar](unreal-result.json) · [webbens poser](web-poses.json)
- `dotnet test unreal/Launcher.Tests`: 110 godkända, 5 hoppade (signerings- och Linuxprov). Nytt:
  `GroupMoveIsAtomicAndAStaleWriteCannotOverwriteItInTheLocalWorker` skickar bänken och TV:n genom två launcherbryggor
  till en privat lokal Worker (`cloudflare/dev.mjs` på loopback, aldrig produktionens KV). Gruppen blir en revision, en
  gammal gruppskrivning får konflikt och lämnar de nya poserna, och från den nya revisionen går skrivningen igenom.
- `build_interaction.py` byggde `BP_LundenFurnitureLayout` och L1007:s interaktionsnivå utan fel.

## Kvar och avvikelser

- Ett E-tryck når möbleringen i upp till tre bildrutor i följd. `UseFurniture` ignorerar därför ett nytt tryck inom
  0,25 s (*gissning*). Grundorsaken utreds i #2917 (ett E når handen två gånger).
- Valet använder samma komplexa siktstråle som garderobsblomman. Om den inte träffar växtdelar i Shipping (#2884) kan
  samma sak gälla de nya möblerna; det är inte provat i en paketerad build.
- En flyttad TV-bänk behåller handens gamla avställningsyta, och kontaktskuggor och bakad AO stannar vid exportplatsen
  (#2845).
- Synliga skillnader mellan webb och Unreal i bilderna som inte gäller flytten: gardinens mönster är mörkgrått i Unreal
  och grönt på webben (#2560), väggarna är varmare i Unreal, TV-bänkens luckor har gröna kanter i Unreal och
  taklampans blad är bruna i Unreal men laxrosa på webben. Unrealbilderna är 1014×550 och webbens 1280×720.
