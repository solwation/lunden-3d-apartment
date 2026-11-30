# Rendered-3 offline reuse validator preparation

Preparation only, without Root native go. This directory is the only write scope.
The old validator, old receipts, source and update harness are untouched.

`validate_postexit.py CONTRACT --output NEW_RESULT` is a read-only after-exit
reader. It writes one new result using exclusive creation. The template's
`runDirectory` must be replaced with the actual rendered-3 run path after start;
`testStartReceipt` must be the durable actual new source/testStartNs receipt.
Root must bind the final config/validator/contract hashes before execution.
The current template config SHA is from the actual linux_release rendered-3
configuration; a later legitimate config change requires explicit rebinding.

```
python3 /home/devcontainers/.local/state/lunden-codex-20261130/2544/rendered-3/postexit-prep/validate_postexit.py ACTUAL_CONTRACT.json --output NEW_POSTEXIT_RESULT.json
```

The new invocation has exactly one Automation entry:
`Editor.Python.Lunden.test_zz_release_capture`, Success, and zero
Failed/NotRun/InProcess, with succeeded+succeededWithWarnings equal to one.
It does not claim that water/UI ran again.

The exact two historical named Success records are
`Editor.Python.Lunden.test_release_water` and `Editor.Python.Lunden.test_ui`,
from rendered-2/successful-prerequisites.json and its original raw Automation
index. Source is fixed to ea071ffcc6458f2d77b6500f7547918eb6075144 and world
manifest SHA to e513a39d182c741fbbeed6a1ad8ceff1935dba1eecf05561e9261e232511350c.
All nine historical bound files must match SHA and original mtime exactly.
Their paths must remain under the historical origin attempt. The original
result/log timestamps must be fresh against their own actual testStartNs and
strictly older than the new start; the start/config/world inputs themselves
are not mislabeled as new output. All 263 original prepared source/helper
input hashes are checked as well. That old manifest has SHA values, not
original per-input mtimes; no unavailable timestamp assertion is invented.
The separate historical postflight's guards and cleanup must remain successful.
These checks validate prior source-bound receipts, not a new world scan.

The actual Saved UI file must still match its original SHA and original mtime.
It is historical: no requirement to be newer than the new start, no retouch,
no replacement result and no copied file presented as a fresh UI execution.
The native fixture's prerequisites must name the same bound historical path,
SHA and actual historical UI path, plus gameWorldAbsent=true. Old `freshUiResult`
or `waterPassed` keys are rejected so history cannot be relabeled as fresh.

The historical mixed outcome remains explicit and required: native exit 255,
whole attempt passed=false, old ZZ state Fail, with the original capture error
and water warnings retained in the output. The old attempt's total exit is
not required to be zero. No capture/Pilot acceptance is inherited from it.
`historicalExit` binds the original exit-summary.json SHA and original mtime.

New Pilot, fixture, capture metadata, observer, editor log, Automation report
and three PNG files must each be fresh against the new actual testStartNs.
Pilot additionally binds the corrected normal generator scene and inputs;
its two actual preset values must equal the bound day/evening scene entries,
with finite numeric sunPitch/sunYaw and strict bool lampsOn.
The existing positive component ownership/counts and actual own-map discard
checks are retained. The capture metadata and after-exit helper still enforce
shot → discard → success order. The observer still requires positive enter,
three complete actual render/spawn groups and exact-callable restoration.
Exactly patio-winter.png, patio-summer.png and patio-winter-return.png are
required. The existing PNG inspect function checks signature, CRC, IEND,
decoding and 640×360. Only that AST-selected function is executed; the old
four-image analyzer entrypoint is never imported or run. No new pixel tolerance,
image comparison, image generation or appearance acceptance is introduced.
`unchanged-gates.json` proves byte-identical complete function bodies for the
previous capture-log, observer, PNG and safe helper-extraction gates.

New native/outer statuses, new source/authored/world guards and new process,
slot, Zen and auth cleanup are separate mandatory final gates. Passing this
reader's `offlineChecksPassed` does not replace them. `fullAcceptance` remains
false and wholeFrameReview remains pending Root until all three actual complete
original images have been reviewed. The reader never starts an editor, imports
Unreal, signals a process, edits an asset or changes a live game world.

Only two new CPU contract groups were executed (cpu-reuse.log, 1.591 seconds):

- exact historical water/UI + one new synthetic ZZ success, retaining historical
  native 255/ZZ Fail and checking all original prepared input hashes;
- rejection of source/world/hash/UI drift, historical named failure, mtime
  retouch, a historical result relabeled fresh, an invalid original start and
  failed/NotRun/duplicate/wrong-name new Automation entries.

All synthetic documents exist only in temporary test directories under this
owned directory and were deleted afterward. os.utime is used only on those
synthetic copies to model preserved/faulty timestamps; original receipts are
never retouched. No previous suite, PNG check, native/update or protocol run was
repeated. `cpu-contract-scope.json` records the tested reuse function bodies,
which remained identical after adding the separate Pilot-scene read bindings.
The final complete validator has not run against a nonexistent new native
result; its template is not an acceptance receipt.
