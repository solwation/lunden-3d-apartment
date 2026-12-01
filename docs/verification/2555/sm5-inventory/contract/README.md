# Windowskontrakt för #2555

Läst mot ren `fdaa81cccc347e4ceff4ba555ba6712db97c6792`, rapporterad grön CI `46540155287`. Ingen produkt-, Git- eller issueändring, native, build, cook, testsvit eller ny systemkravspolicy har gjorts. Inventeringen gäller konfiguration, startvägar och befintligt dokumenterat bevis; Roots separata shaderanalys dupliceras inte.

**Slutsats:** Windows väljer DX12/SM6 som standard men behåller en verklig konfigurerad D3D11/SM5-reservväg. Att bevara den kräver inget nytt användarbeslut. Standardvalet ger inget stöd för att höja minimikraven till SM6 eller ta bort SM5 för att undvika cookfelet.

| Del | Faktiskt källkontrakt | Avgränsning |
| --- | --- | --- |
| Projektstandard | `DefaultEngine.ini:17–20` väljer DX12 och ersätter endast D3D12-listans SM5 med SM6. Desktop/Maximum är ett standardval. | Projektet rensar inte D3D11-listan. |
| Ärvt Windowsformat | Installerad UE 5.8.4 `BaseEngine.ini:3411–3414` innehåller D3D11-target SM5. Projektets Config-träd har ingen motsvarande borttagning/överstyrning. | Motorfilerna här kommer från den lokala Linuxdistributionen, inte en fjärrinventering av Windowsägarens installation. Det faktiska rapporterade Windowscookfelet för PCD3D_SM5 är separat bevis för att SM5 kokas där. |
| Automatisk reservväg | Exakt 5.8.4 Windows-RHI-källa i installerarzippen har D3D12→konfigurerad D3D11-fallback när DX12 inte uttryckligen tvingats; den kontrollerar sedan verkligt plattformsstöd. | Konfigurerad väg är inte ett nytt lyckat Windows-SM5-start- eller bildbevis. |
| Vanlig launcher | `GameProcess.cs:8–20` lägger bara projektargument och UserDir. `Program.cs:127–140` kan lägga till bridgeargument, men tvingar inte RHI eller feature level. | En vanlig launcherstart kan därför nå motorns reservväg. |
| Launcher-CLI | `Program.cs:238–255` har manifest/channel/dry-run/offline och avvisar okända argument. Setupgenvägen har endast kanalargument (`Setup.cs:16`). | Inget RHI-val eller fri vidarebefordran av `-dx11`/`-sm5` erbjuds genom denna launcher-CLI. |
| Direkt spel-CLI | Windows-RHI-källan hanterar direkta `-d3d11`/`-dx11` och `-sm5`. I cooked data måste uttryckligt vald RHI/feature level finnas bland konfigurerade targets. | Detta är en motorkapacitet för direkt körning, inte ett testat launchergränssnitt. Explicit DX12+SM5 är inte samma sak som konfigurerad D3D11+SM5. |
| Lokal pilot | `Starta Lunden.cmd:4` väljer fönster/upplösning men ingen RHI. | Guiden ger inga nya GPU-/SM-minimikrav. |
| Hårdvarukontroll | `ReleasePlatform.cs:7–10` kontrollerar x86_64 och Windows/Linux. Releaseformatet har plattform/ABI/minLauncher, inga GPU-/SM-kravfält. Avgränsad sökning i launcherns CS/csproj/manifest gav inga DirectX/GPU/VRAM/feature-level-kontroller. | Detta ersätter inte motorns egen stödkontroll och är inte ett löfte om stöd för alla datorer. |
| Produkttext | README:s Windowsdel säger beta och Windows 64 bitar; den anger inget GPU-/SM-minimum. `unreal.md:180–195` gäller uttryckligen editor/packaging-arbetsstationens verktyg och rekommendationer. | Opreciserad DX12-text och utvecklingsdatorns RTX 3080 får inte omtolkas till ett nytt spelarminimum. Externa releasesidor har inte inventerats här. |

Exakta egna källrader, Gitblobbar och SHA finns i `project-source-lines.json`. `scoped-search-receipts.json` anger verkligt avgränsade sökningar och deras träffar; frånvaro påstås endast inom dessa scopes.

De granskade positiva Windowsbevisen är D3D12: #2246:s fem editorvyer och separata tidiga Shippingprocess, #2364:s två dolda starter på P620 samt #2546:s installerade uppdatering och bekräftade omstart på RTX 3080. #2546:s JSON registrerar pending/tid men inte verklig shader feature level. D3D12 får därför inte ensamt beskrivas som uppmätt SM6 eller som SM6-minimikrav. Inget positivt Windows Unreal D3D11/FXC-SM5-tonemappbevis hittades i de granskade README/summary/acceptance- och namngivna nativebevisen. Browser-ANGLE/D3D11 och Linux-Vulkan/SM5 styrker inte den vägen.

Det rapporterade nya fyndet är PCD3D_SM5/FXC X4600, 5688 indexable literals mot 4096 och DefaultMaterial för M_LundenNeutralTonemap. Det kommer från Windowsägaren/Root; denna inventering har varken granskat om cookloggen, återkompilerat eller förklarat literalantalet. Roots separata shaderdataantal är inte automatiskt identiskt med FXC:s räknare.

**Minsta praktiska nästa steg:** behåll befintliga targets och reservväg. Root kan nu bedöma en liten ändring av hur literaldata representeras, med avsikt att bevara befintlig tonkurva/matematik. En sådan kandidat behöver sedan verifieras i avgränsad riktig Windows FXC/PCD3D_SM5-kompilering/cook utan materialfallback, tillsammans med oförändrad DX12/SM6-väg och ett faktiskt SM5-reservstart-/tonemappbevis på lämplig host. Detta kräver separat plan/go och samordning med den aktiva Windowsägaren på #2554; ingen plats eller körning reserveras här.

Om en matematisk likvärdig kompatibilitetsfix inte räcker är en medvetet förenklad SM5-tonkurva en separat möjlig produktväg som kräver dokumenterad produktacceptans för de faktiska visuella skillnaderna. Ett borttaget reservläge eller nytt SM6-minimikrav kan inte antas. R1-gränsen i `unreal-inventory.md:73–79` gäller fortfarande; inventeringen flyttar inget R1-krav till senare och skapar inget lokalt kravundantag. Den exakta återstående luckan är verifierad aktuell Windows-SM5-kompatibilitet, inte tillstånd att bevara det redan konfigurerade läget.

Publiceringsgräns: `engine-provenance.json` innehåller små Epic-källutdrag och stannar privat. `engine-provenance-public.json` har enbart ZIP/member/SHA/radnummer och egna parafraser, ingen kopierad Epic-kod. `public-files.json` listar endast säkra rapportfiler och projektets egna källrader. Inga fulla Epic-källor eller binärer ingår.
