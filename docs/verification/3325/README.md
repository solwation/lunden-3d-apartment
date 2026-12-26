# #3325 verification: hot dogs and egg sandwiches in a shared room

The fix lets a part (a topping on bread) carry its own flat `machine` (at most 4 keys, the same value rules as a
record's machine fields) in `src/lifesync.js` `cleanLifeRecord`, which both the clients and the Worker (`cloudflare/life.js`
imports it) use. Everything deeper than that, or any other object in a part, is still refused.

No meaningful picture: the change is on the wire, and both checks below fail without the fix.

1. `node --test src/lifeshare.test.mjs`: 25 pass, 0 fail (without the fix: 2 fail, the wire test and the new
   "a hot dog and an egg sandwich reach the other player" round trip through the real `RoomLife`).
2. `node docs/verification/3325/hotdog-roundtrip.mjs`: two web clients (`tools/unreal-engine/tests/life-web-client.mjs`,
   the web's `Items` + `LifeShare`) in the local Worker (`cloudflare/dev.mjs`). With the fix:

   ```
   B sees hot dog: {"id":"hotdogBun#987648001","type":"hotdogBun","place":{"at":"world","pos":[0,1,0],"yaw":0},"prep":"assembled","parts":[{"type":"sausage","amount":1,"machine":{"cook":1,"cooked":true}}]}
   B sees egg sandwich: {"id":"breadSlice#987648002","type":"breadSlice","place":{"at":"world","pos":[1,1,0],"yaw":0},"prep":"assembled","parts":[{"type":"butter","amount":5},{"type":"friedEgg","amount":1,"machine":{"cook":1,"cooked":true}}]}
   PASS: both reached B with cooked toppings
   ```

   Without the fix: `B sees hot dog: null`, `B sees egg sandwich: null`, FAIL.
3. `node tools/changelogtest.cjs`: ALL PASS 22.
