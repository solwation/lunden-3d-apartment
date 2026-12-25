# Disktrasans torkning delas från Windows (#2900)

Prov 2026-12-25.

**Launchern** (`SharedMessTests`, Linux `dotnet test` på en kopia: 6 av 6 godkända). Det nya provet
`TheClothWipesConfirmedTopSpotsInReachAndTheRoomHearsThemTaken` täcker följande:
- `shared lw token nivå x z y radie` tar rummets bekräftade bänk- och bordsfläckar på nivån, inom radien och 30 cm i höjd.
  De försvinner ur vyn direkt.
- En osänd tillväxt av en torkad fläck följer med bort.
- Rummet får fläckarnas hela mängd som negativa `lm`-rader utan begärannummer, som webbens `MessShare`.
- Ett osäkert utskick skickas aldrig igen, och en ny anslutning glömmer osänd torkning.
- Golvdammet under bänken ligger kvar, liksom bordet 35 cm lägre och bordet på övervåningen.

**Rundtur webb ↔ Worker ↔ Windows** (`wipe-roundtrip.mjs`, utdata i `wipe-roundtrip.txt`). Provet använder den riktiga
rumskoden `cloudflare/life.js` och webbens `MessShare`:
- Windows meddelande godtas. Webben får mängd 0 och tar bort smulorna.
- Webbens egen torkning når Windows som just den rad som `SharedMessTests` matar in.

**Unreal** (`test_cloth`, PIE med D3D12 utan fönster, 18 kontroller; `unreal-cloth-result.json`). Steg 7 ger
Launcherns paket till `ApplySharedMess`. Ett vanligt klick med trasan räknar torkningen (`Wipes` 2, `Wiped` +0,4) och
skickar `shared lw test2900 0 525.0 160.0 93.0 35.0`. De sparade solofläckarna lämnas orörda. Launcherns nästa vy utan
smulan ritar bort den. Detta är Launcherns svar enligt testet ovan, inte en levande Launcher.

| Före torkning (rummets smula på bänken) | Efter, med Launcherns nästa vy |
|---|---|
| ![före](windows-delad-fore.png) | ![efter](windows-delad-efter.png) |

**Inte provat:** en levande Launcher och Worker med webbläsaren i samma rum.

**Smetfläckar:** webben ritar och sparar `smear`, men ingen kod på webben skapar någon. `fromEvent` hanterar
`from: 'spread'`, men inget skickar den händelsen. Smörkniven skickar bara `prepared`. Det finns alltså inget att
porta, och Launchern bortser från sorten.
