# Beteskartan i hagen

Node 24, Three.js r170 och Chromium med mjukvarurendering. Den lokala servern visar spelets rot. En separat Node-process kör spelrummet med minne som lagring.

```sh
node --test tools/pasture.test.mjs tools/foundry-only.test.mjs cloudflare/paddock.test.mjs
LUNDEN_DEV_LOOPBACK=1 node cloudflare/dev.mjs 8564
python3 -m http.server 8563 --bind 127.0.0.1
node tools/paddockpeertest.cjs http://127.0.0.1:8563 http://127.0.0.1:8564 /tmp/hagen
```

[Spelare A](hagen-spelare-a.png) och [spelare B](hagen-spelare-b.png) har separata webbläsarkontexter, lokal lagring och anslutningar till samma rum. Båda använder spelets hage på plan mark med samma kamera. Klienterna stoppades före bildtagningen. Ögonblicken i ponnyns steg kan skilja sig eftersom B följer A med fördröjning.

12 kontroller godkända. Den genomsnittliga skillnaden i gräslängd på skalan 0–1 var 0,086 före första synkningen och 0,0003 efteråt. En ny avbetad fläck hos A nådde B. Tuvorna som läser längderna står på samma ställen. B kunde klappa ponnyn och ta över simuleringen när A gick. En tredje klient fungerade utan anslutning.

Sparproven kontrollerade alla 256 bytevärden i det äldre formatet, alla 64 nivåerna i spelrummets paket och att ogiltiga paket inte ändrade några rutor. Många korta besök räknades samman till återväxt. Provet omfattade också 72 timmar utan besök och ett nytt bett efter lång frånvaro.
