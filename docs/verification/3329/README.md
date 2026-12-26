# #3329 verification: the launcher's web round-trip tests no longer hang under load

These checks ran on Linux (WSL2) with Linux `dotnet`, in an isolated worktree, while other workers kept the machine at
load 10–16 on 20 cores.

## Causes

1. **The wall clock steps backwards.** On WSL2, `time.time() - time.monotonic()` jumped by −1.59, −1.65 and −1.59 s
   in 90 s, which is about every 32 s. The rooms in `cloudflare/dev.mjs` measure gaps with `Date.now()`:
   - In `life.js`, `now - liAt < 300 ms` gives `slow`. Room logs from the hanging runs showed every refused batch with a
     negative gap (−809, −1185 and −1264 ms).
   - In `roomboule.js`, `now < action.at + ms` gives `busy`. A throw sent 2.1 s after a 1.6 s throw was refused because
     the room's clock had gone back 1.6 s.
2. **The launcher never resent a refused `li` batch.** `SharedLife` counted what it sent as the room's until the room
   answered. On a `slow` refusal it dropped the change, while the test's game loop had already stopped offering the
   report. The final wait for the web client then waited 90 s. `lifeshare.js` sends such a batch again, at most twice
   in a row.
3. **A race in `TheBoardAndBread…`.** It showed up once the first two causes were fixed. The test waited only for the
   web player's *local* slice before the game took the board. When the game took the board before the web's next batch
   (every 0.5 s), `reconcile` removed the board, and the not-yet-sent slice went with it through `cascade`. The slice
   was then lost for good, and the test failed 4 times in 30 runs.

`daaf2b335` (the third `fm` count, `machine` in parts) is not involved. The refused batches were ordinary sausage and
bun batches, and the rate depends only on whether a clock step falls between two batches.

## Fix

- `cloudflare/dev.mjs`: `Date.now()` follows the monotonic clock from the wall-clock time at start, so time never runs
  backwards, as on Cloudflare.
- `unreal/Launcher/SharedLife.cs`: a batch refused for any reason other than `held` goes once more, twice at most in a
  row, as `lifeshare.js` `tries` does. New unit test: `ABatchRefusedAsTooSoonGoesOnceMoreAsTheWebDoes`. It fails
  without the fix.
- `life-web-client.mjs` reports `synced` (nothing dirty or pending). The board test waits for it (`LifeWebPlayer.Told`):
  a state instead of a time.

## Checks

The stress set had these 6 round trips per run: Sausages, BunsAndHotDogs, Slices, FrozenMeals and TheBoardAndBread
`…ThroughTheLocalWorker`, plus `BouleIsSharedWithTheWebSpectatorsAndAReconnectingGame`. Each run was a separate
`dotnet test` process.

| Load | Before | After |
|---|---|---|
| Full set, 4 parallel × 2 | 8/8 runs failed (Boule `busy` every time) | – |
| Boule alone, serial | 3 of 5 failed | – |
| Sausage/bun/slice trio, 3 parallel × 10 | 1/30 hung (Buns, final web wait), 3 `slow` refusals, all with negative gaps | – |
| Full set, 3 parallel × 10, clock fix and launcher retry | – | 4/30 failed, all TheBoardAndBread (cause 3) |
| Full set, 3 parallel × 10, all three fixes | – | **30/30 green (180/180 tests)** |
