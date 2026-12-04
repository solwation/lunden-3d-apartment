# Rumsliga steg från andra spelare i Unreal

Ljudrevision `df34ef000deea44145d6c1ba946f8dfaa83cb3c6` och scenexport från
`1441c8b43a11a5cb1ef8d56ac6d91dc42f64e43d`. Windows 11 och Epic Unreal Engine 5.8.4 (CL 58902052).
Det sammansatta `L_Lunden` kördes i PIE med
`au.LinearGainScalarForFinalOutut=0`. Ljudet spelades in från mixern före enhetsutgången. Webbens riktiga
`sfx.playAt` kördes i Chromium `OfflineAudioContext` med samma fotstegsprofil, lyssnarposition och källa.
Windowsvärdena är medianen av tre inspelningar per fall. Riktningsprovet jämför energin i vänster
och höger grupp av kanaler i den åttakanaliga Windowsmixen. Källan placerades exakt vid sidan av
lyssnaren i de två fall som visas här.

![Jämförelse av fotstegens nivå, riktning och rumsklang](peer-audio.png)

[Mätdata och koordinater](comparison.json)

Det riktiga dörrbladet i L1007 (`door_l0_x85_z305`) blockerade bara ljudvägen när dörren var stängd.
Webben använder 2 200 Hz vid stängd dörr och 9 000 Hz vid öppen dörr. Windows använder 2 200 Hz för
blockerad sikt och en fri ljudväg genom den öppna dörren. Efterklangen i båda fallen mäts 300–650 ms
efter stegets början. Den befintliga Windowsprofilen för rummet gav en starkare efterklang än webbens
impulssvar.

PIE skickade lokala provpaket till spelets ordinarie mottagare och kontrollerade hur en fjärrfigur ger
gångsteg över flera paket även med korta pauser. Testet täckte åtta samtidiga röster, stopptid, den egna
återsända raden, hukning, vila, frånvaro, teleportliknande rörelse och borttagna fjärrfigurer. Ett prov
med två självständiga klienter och porteringen av webbens lätta filter för öppna dörrar och de skilda
profilerna för väggar, bjälklag och fasader återstår.
