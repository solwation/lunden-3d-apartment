# #2659: petting and feeding the paddock ponies in Unreal

Unreal 5.8.4, PIE on `L_Lunden` at a fixed summer noon (2026-06-15 13:00), the export of this commit's sources.

| Picture | What it shows |
| --- | --- |
| `unreal-klapp-hjartan.png` | Just after E on Zoey: the pink hearts rise from above her head (src/pingping.js `Hearts` at the pony scale) while she stops. |
| `unreal-klapp-vander-sig.png` | Later in the same pat: she has turned her body to the visitor and plays the pet clip (muzzle lowered). |
| `unreal-ho-under-taket.png` | Her sampled walk to her own hay box under the shelter roof: graze clip at the box, the hay lower than in Princess's full box (bottom left). |

Checks (`tools/unreal-engine/tests/test_paddock_petting.py`, real E presses, `unreal-petting-result.json`):

- `pat-starts`: a fresh pat counts once (`Pets` 1), sets `Discovered` (`pony:Zoey`), plays the pet clip, shows all ten hearts.
- `patrol-waits`: the sampled day waits during the pat (cursor unchanged, moved 2 cm).
- `second-pat-renews`: a second E during the pat renews it without counting again.
- `turned-to-visitor`: her nose points to the visitor (dot 1.0) at the web's 80°/s.
- `walks-on`: after the pat she turns back and walks her day on (walk clip).
- `hay-in-place`: the imported hay actor `paddock-hay-0` stands where the export's slot is (within 2 cm).
- `eats-at-its-box`: 0.09 a second eaten (PADDOCK.feed.rate), graze clip, facing the box (dot 0.999), the hay's height scale = the amount.
- `pat-pauses-eating`: a pat at the hay holds the amount; she eats on after it.
- `eats-on-and-runs-empty` / `refilled`: run empty the box is refilled 120 s later (refillSeconds; the wait is fast-forwarded).

`tools/unreal-engine/tests/test_paddock_ponies.py` (#2658) stays green with the hay in the sample and the pick box.

## Network interruption

**Web** (`node tools/paddockdropouttest.cjs GAME WORKER OUT` against `node cloudflare/dev.mjs`, `web-natavbrott.json`): A leads
the shared paddock (#1644), B follows. B's connection drops (code 1006) and its reconnects fail: 2.8 s later its ponies
run on B's own local simulation (the leader's snapshot is then over 3.5 s old), a pat at B shows and scores at B only, A
keeps leading alone and the two players' ponies drift apart (5.7 m after a while). When the network is back, the ghosts'
own retry reconnects B after 12 s, B follows A again (gap 0.85 m) and takes A's hay amounts.

**Unreal**: the ponies are not shared between players yet (#2660). Each client plays the same baked day and its own pats
and hay; nothing about them goes over the network, so an interruption changes nothing for them (the PIE test ran without
any room connection). The difference from the web is that two Unreal players can see the ponies at different places
already while connected, which is #2660's work.

Not shown: the web pair of the pat (the web's hearts are the same `Hearts`); the sound (the whinny is baked from
`sfx.whinny`, `pony_audio.py`; PIE ran with `-nosound`).
