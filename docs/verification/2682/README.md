# #2682: the clubhouse billiard table shared between Unreal and the web

The room owns the game, as on the web (#1355). `cloudflare/players.js` (`poolMsg`) runs every stroke with
`src/billiardsync.js` `simulateStroke` and sends everybody at the table the stroke and its end snapshot.

The Windows game reaches the room through the launcher's existing `/players` connection:

- **Launcher** (`unreal/Launcher/SharedRoom.cs`):
  - Sends the game's `shared\tpool\tk\tq[\tdx\tdz\tw]` requests as `{ t: 'pool', k, q, d, w }`.
  - Drops a second request for the same table state unless the room refused the first.
  - Writes the room's last table message as a `pool` row and its last refusal of ours as a `poolno` row. A new
    connection or a newer message gives a new stamp.
- **Unreal** (`tools/unreal-engine/python/billiard_shared.py` in `BP_LundenBilliards`): follows `src/billiards.js` `onNet`.
  - It adopts a table.
  - It plays the next stroke with the same fixed-step physics, then adopts the room's end snapshot.
  - While a room table is present, E strikes and the board's buttons ask the room instead of playing locally.

## Checks

| Check | Result |
|---|---|
| `dotnet test --filter "FullyQualifiedName~Pool\|FullyQualifiedName~BilliardMatch"` (unreal/Launcher.Tests/SharedBilliardsTests.cs) | 3/3 pass |
| `node tools/unreal-engine/billiard-contract.mjs --check`, `node --test tools/unreal-engine/tests/billiard-contract.test.mjs` | pass |
| `test_billiards_shared.py` PIE with `-WithRhi` (UE 5.8.4) | `LUNDEN_BILLIARDS_SHARED_OK`, see `unreal-result.json` |
| `test_billiards.py` (#2679 local play, regression) | see the delivery report |

### Launcher test: a whole match over the local Worker

`TheGameAndWebPlayersShareAWholeBilliardMatchThroughTheLocalWorker` starts `cloudflare/dev.mjs`, the launcher's
`PlayerBridge` (the game's side) and web players from `tools/unreal-engine/tests/billiard-web-client.mjs`. The web
players use the web's own `BilliardPhysics`, `BilliardRules`, `billiardScore` and `billiardsync`.

The match runs like this:

1. The game switches the board to 8-ball.
2. The game sinks a ball, its groups are chosen and it keeps its turn.
3. The game fouls and the turn passes.
4. The web player sinks a ball.
5. A late joiner gets the current table and is refused (`turn`) when it tries to play.
6. The game drops out, gets no frames for `MissingGameMs`, and the launcher's socket closes. The web player sinks
   another ball meanwhile. The game comes back on a new connection and gets the current table and score. The room
   recognises it by its away token, so it keeps its id and seat.
7. Passes until the game sinks the 8 too early, and the web player wins.
8. A stroke on the finished table is refused (`over`).
9. The game's "new round" racks a fresh table for all three players.

After every stroke, the game's `pool` row equals the web player's adopted snapshot field by field (sequence, mode,
turn, groups, end, winner, balls left, balls on the table, positions, message). The web player's own fixed-step
playback missed the room's millimetre snapshot by less than 1 mm (column `drift`). The game sent each stroke request
twice, and the room still produced exactly one `S` per stroke. Two runs gave the identical match:
`launcher-match.json`.

`PoolRowsMatchTheBilliardContractTheGameReads` ties the launcher's rows to `billiard-contract.json` `shared`. Those
are the exact rows the Unreal test feeds the game.

### Unreal PIE test: the real receiver

`test_billiards_shared.py` plays on the ordinary L_Lunden. It enters through the playhouse, walks to the cue rack and
takes a cue with E. It then sets the bridge directory and writes the launcher's peers table, which the production
`BPC_LundenNetwork.ReadPeers` imports.

1. **The room's 8-ball table is adopted:** `Shared`, `Seq` 5, the room's balls exactly.
2. **Our charged E-E stroke goes out once:** `shared\tpool\ts\t5\t1.0\t0.0\t0.85`. It is not played locally. A third E
   while it waits shows "Vänta tills bollarna ligger still". The room's `turn` refusal shows "Det är inte din tur".
3. **A stroke by another player (`S`, q 6) through the receiver is played here:**
   - The rolling picture is taken 0.5 s in.
   - It ends on the room's snapshot, with the message "Spelare 2: din tur" and the turn and seats from the room.
   - **Drift 0.588738 mm, the same as the web's own run of that stroke** (`billiard-contract.json`
     `shared.driftMm`, from `billiards.js` playStroke).
   - The same row again plays nothing.
4. **A reconnect:**
   - Rows without a table make the table local.
   - The next connection's table (stamp 2.1, seats self/peer-1) is adopted, and the board says "Du är Spelare 1".
   - The board's mode button sends `shared\tpool\tm\t6` and leaves the mode to the room.

## Pictures (web: `billiards.js` onNet with the same room messages)

| Moment | Web | Unreal |
|---|---|---|
| Another player's stroke, 0.5 s in | ![](web-peer-stroke-rolling.png) | ![](unreal-peer-stroke-rolling.png) |
| The same stroke at rest | ![](web-peer-stroke-settled.png) | ![](unreal-peer-stroke-settled.png) |
| The board after a reconnect, seated as player 1 | ![](web-shared-board.png) | ![](unreal-shared-board.png) |

## Known differences

- **Seat names:** the web board names a seated player ("peer-1 (Spelare 2)"). Unreal says "Spelare 2".
- **Other players' cues** while they aim or charge (`t: 'cue'`, #1637) are not shown in Unreal.
- **No toast:** the web's `onEvent` toast for a received table is absent, because Unreal has no badge or toast. The
  board shows the message.
- **Light, materials, ball numbers and stripes** differ, as in #2679: #2988/#2989 and #3000.
