# #3590 — spaden i sandlådan

`tools/sandspadebrowser.cjs` on solwation-w11 (Chromium, desktop 900×600 and phone 844×390 landscape): a room saved
without sandbox toys (`cloudflare/life.js` run in the page) is joined, the spade is taken, a worm is dug up, the spade
is put back, and a spade another player keeps is replaced. All checks pass on both.

- [Before](https://github.com/solwation/lunden-3d-apartment/blob/b0cb7ba38a76f148d01ed24c28952127c49c7772/docs/verification/3590/desktop-before.jpg) (pinned): the old behaviour, the sandbox has no toys after joining an old room.
- `desktop-sandbox.jpg`: the same view after the fix, with the red spade, rake, bucket and mould.
- `phone-sandbox.jpg`: the same on the phone.
- `phone-put-back.jpg`: phone, the taken spade in the hand by the red playhouse and the button that puts it back.

Not tested: a physical phone and the live room's saved data.
