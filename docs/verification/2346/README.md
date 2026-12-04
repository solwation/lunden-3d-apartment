# Vägen in i hästhagen i Unreal

I den ordinarie huvudkartan går det att följa parkstigarna över träbron, gå uppför stättan och kliva ner på insidan. Hagens stängsel, stängda grind, vattenkar och skjul använder samma placering och geometri som i webbversionen.

De fyra bilderna är oförändrade 1280 × 720-fångster från det godkända dolda D3D12-provet i Unreal 5.8.4. Provet använde en isolerad spelprofil, huvudkartans sparade nivålista, klart väder och klockan 14. Efter en placering på norra parkstigen höll provet spelets ordinarie W-input för varje del av den cirka 55 meter långa gångvägen.

1. [Träbron från den norra rampen](01-bridge.png)
2. [Stängd grind, stätta och skjul från parkstigen](02-gate-and-stile.png)
3. [Stättans trappsteg på nära håll](03-stile-approach.png)
4. [Hagen och skjulet sedda från insidan](04-inside-and-shelter.png)

Den verifierade huvudkartan laddade 19 delnivåer. Provet passerade 10 gångpunkter och mätte alla 173 kollisionsboxar. På stättans topp låg spelarens fötter på −201,40 cm, jämfört med exportens −203,55 cm. Vid den stängda grinden stannade spelarens centrum 28,54 cm innanför grindens mittlinje. Spelarens kapsel hade en radie på 22 cm. [Native mätprotokoll](paddock-result.json)

Den avgränsade canonical-exporten användes för första importprovet. Hagens GLB hade SHA-256 `dae27651c4d2c0ab8777a586e34509e9d830d22a34f7e4f11b44898a26861be2`. Den befintliga åmiljöns GLB var byteidentisk med den officiella exporten från `a5980d93`. Ny kallimport och en separat importkontroll gick igenom efter att renderaktörens kollisionsflagga sparats på den färdiga nivån. En separat `compose_world.py --check` validerade alla nivåer efter att huvudkartan sparats. Bara `L_Lunden.umap` ändrades av 286 kontrollerade Git LFS-paket.

Ponnyernas utseende och rörelser, klappning och utfodring, väder och årstider samt eventuell synkronisering vid återanslutning återstår i #2346. Denna del kan spelas med befintliga Unreal-kontroller.
