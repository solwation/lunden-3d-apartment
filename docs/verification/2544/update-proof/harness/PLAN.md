# Private installed update preparation for #2544

Preparation only. No baseline copy, updater phase, payload HTTP, installed game,
X server or offline restart has been executed by this preparation. Root must
review the final hashes and give a separate go after rendered acceptance,
Shipping cook and official test signing. The active product source is unchanged.

## Sources and baseline

The game is pinned to `ea071ffcc6458f2d77b6500f7547918eb6075144`.
The separately preserved official Linux launcher remains 0.3.3, source
`331c3c1a205aa79bf058a657d550735e436ddc34`, DLL SHA-256
`0b28334e8ac323b77547ce9a657554c0a9b351d97426f93ba3a79ca6fa267feb`.
The official public key SHA-256 remains
`2d03f1dc6fb5c7365dab1a5ece1738dfca2a408d6cbbb5b82be22ae09b4271ba`.
Harness.csproj references only the local preserved DLL and net10.0. No launcher
source rebuild or protocol suite is involved.

The actual confirmed baseline is Linux 0.3.4/content 24 from #2534. Its completed
[offline receipt](https://github.com/solwation/lunden-3d-apartment/blob/f9641d4dc56a6c0346fecc45d8beea3b31140708/docs/verification/2534/update-proof/offline-result.json)
is copied byte-exact into source-reference, SHA-256
`e645eac23ef1ab0927b6430fb8580f7873f37b3958ee4a340ebf258b1b7d6532`.
The original live installation is
`/mnt/d/LundenLinux/release-2534-20261130/update-proof`.
After explicit go, copy-baseline.py uses copyfile (no hardlinks/reflinks), refuses
an existing destination, inventories every install/UserData file before/after,
checks destination link counts, and preserves the actual state.json unchanged.
It requires the original confirmed state and published settings/save hashes.
It writes a clone receipt, never Confirm or a fabricated pending/accepted state.
The original installation and UserData remain unchanged. Failed partial copies
are retained for review, never removed automatically. This copy has not run.

Baseline signed inputs are the existing 2534/signed-candidate test manifest and
signature. Candidate inputs will be 2544/signed-candidate test manifest/signature,
required to be official-key Linux 0.3.5/content 25. Those future files are not
invented or treated as signed now; Root must bind their actual SHA and payload
mapping before authorizing any apply. The private destination is
`/mnt/d/LundenLinux/release-2544-20261130/update-proof`.

## Future commands, in order, each subject to Root go

Working directory for every command:
`/home/devcontainers/.local/state/lunden-codex-20261130/2544/update-harness`

```
python3 copy-baseline.py --execute-after-root-go
python3 run-phase.py baseline
python3 run-phase.py candidate
python3 run-phase.py offline
```

Each phase invokes exactly:

```
dotnet /home/devcontainers/.local/state/lunden-codex-20261130/2544/update-harness/bin/Lunden.Launcher.Tests.dll /home/devcontainers/.local/state/lunden-codex-20261130/2544/update-harness/config.json PHASE
```

The native binary and WorkingDirectory/initial arguments come only from the
production GameProcess.StartInfo callback for the actual verified installation.
The callback must identify exact candidate 0.3.5/content 25 and manifest hash;
pending must be true for candidate and false for offline before Process.Start.
An unexpected fallback callback fails fatally before any game is started.
The appended native arguments remain:

```
-unattended -vulkan -sm5 -AllowCPUDevices -windowed -nohighdpi -ResX=640 -ResY=360 -nosplash -nosound -stdout -FullStdOutLogOutput -abslog=ACTUAL_PHASE_CAPTURE/game.log
```

Production Apply and VerifyInstalled must preserve existing settings and all
SaveGames bytes across Apply, record actual pending candidate/previous 0.3.4,
and production RunInstalled must actually confirm 0.3.5. Offline reuses that
confirmed installation and same profile; its production updater HTTP handler
must record zero requests. Named marker release-2527-preserve.sav remains
SHA-256 `4a69a7117a9248d754c9ba09f24662de38ef01e598f59d7dc2378f7f82f58677`.
This synthetic marker is not a valid loaded SaveGame claim. Real save/settings
UI acceptance remains separate; after-runtime hashes are preserved as observed.

## Ownership, fixed limits and cleanup

The private invocation.lock serializes these proof phases, without taking the
Linux Zen guard. There is no PC-slot acquisition during baseline inspection,
HTTP Apply or signing. Native capture alone takes one PC-wide slot and refuses
ANY other occupied slot. After the slot is acquired, actual Linux and Windows
native process lists must be empty, Windows free RAM at least 10 GiB, and the
unchanged memory_health.py (SHA 1084c23f...) must pass two >=10 s WSL samples:
18 GiB available, stable historical swap <=1 MiB, unchanged swap-out/stall totals
and zero PSI averages. Its second sample is fixed as the health baseline.
During window/liveness polling the unchanged Health policy is sampled every
10 seconds; raw samples/cancellation reasons are retained. Nothing changes OS
memory, swap, drivers, packages or services. A baseline of 524 KiB is permitted
only when it actually satisfies the same stability policy.

Capture uses an authenticated private Xvfb 640x360; it captures only the exact
started game's own PID drawable. The user desktop is never connected/captured.
The existing X11 protocol helper is byte-identical and hash-checked before import.
Native ownership includes real PID/startTicks/argv and private display receipts.
The game/X server each start their own new session. Cleanup signals only their
retained Popen children; adopted descendants are handled by the pinned runner's
single-invocation child/subreaper ownership, never a global process-name kill.

Each updater phase has a fixed outer child deadline of 1200 seconds. After that,
the separate supervisor cleanup is at most two 10-second child-cleanup windows
plus a finite 1-second reap. Capture's C# callback wait is 850 seconds. Its normal
native startup bound is 600 seconds, then >=30 seconds liveness, WM_DELETE and
at most 60 seconds clean-exit wait. Failed capture cleanup has separate finite
TERM/KILL/reap bounds: own game <=21 s, owned descendants <=21 s and own Xvfb
<=11 s. These bounds are not a claim that the complete multi-phase proof or
local filesystem writes take only 1200 seconds. Blocking X11 calls are covered
by the outer supervisor, not declared internally cancellable.

No capture/phase is retried in place. Signals record cancellation; cleanup ignores
further TERM/INT. If own native cleanup is uncertain, display/auth and PC-slot
are retained. If the X server cannot be reaped, auth and slot are retained.
If outer cleanup or the child cleanup receipt is uncertain, the separate proof
guard is retained. Exact lease device/inode/owner bytes must still match before
any release. There is no forced stale-slot removal. Killing/reaping descendants
at the outer level never silently authorizes deleting a child's retained lease.
A retained lease is a red outcome for Root's explicit inspection, not permission
to continue. Earlier evidence files and partial outcomes are kept.

## Completed preparation checks and limits

The private C# harness builds against the exact preserved official DLL; final
build has 0 warnings/errors. Three focused CPU contracts cover clean own-child
stop/reap and lease release; unavailable reap result retaining the lease (fault
injected with an actual own child, independently reaped afterward); and loss of
/proc child identity immediately after Popen still entering finite cleanup.
These checks start only short Python CPU children. Initial and final raw logs
are retained. Existing already-green launcher protocol tests are reused unchanged.

No update/native/HTTP acceptance follows from those preparation checks. Future
native original candidate/offline images still require Root full-frame review.
Software Vulkan/SM5, low stored graphics, 640x360 and -nosound establish neither
ordinary GPU/Windows performance nor audible sound/full gameplay. Offline means
zero production updater HTTP, not an OS-wide firewall. This invokes production
Apply/VerifyInstalled/RunInstalled, not the full Program.Main/PlayerBridge chain.
