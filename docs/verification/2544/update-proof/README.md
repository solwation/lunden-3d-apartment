# Actual installed Linux update and initial offline attempt (#2544)

Game source ea071ffcc6458f2d77b6500f7547918eb6075144; official launcher 0.3.3/DLL 0b28334e reused. Official test manifest a36ddda4 binds Linux 0.3.5/content 25. This evidence records the two actual installed starts and their separate outcomes.

## Candidate update: passed

The by-value clone of the previously actually confirmed 0.3.4 installation was prepared once. Baseline VerifyInstalled passed with no native/HTTP and was not repeated. The real production updater Apply downloaded only three new pak assets (483,198,571 bytes), verified all 13 mapped files (849,911,523 bytes) and preserved existing settings plus both actual SaveGames across Apply. No confirmation state was seeded. Production RunInstalled performed the actual native start and confirmed Active 0.3.5/content25, Previous 0.3.4, Pending=false. All native/capture/production/outer/tool exits were 0; outer 202.171 s, capture 46.4 s, real post-window liveness 30.58 s. [Raw candidate result](candidate-result.json), [outer](candidate-outer.json), [Root review](harness/root-candidate-aftercheck.json).

![Original actual installed candidate window](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2544/update-proof/candidate-capture/shipping-window.png)

## Initial offline attempt: incomplete and negative

The actual already-confirmed 0.3.5 installation started with pending=false. Native and capture completed successfully, game exit 0 and 30.618 s observed liveness. The outer verifier was cancelled after 79.626 s and returned 130; its dotnet child was cleaned with SIGTERM/-15. The production result remains completed=false/passed=false and the old HTTP count is **unknown**. A successful image/game exit does not accept this unfinished verifier. [Original offline result](offline-result.json), [outer130](offline-outer.json), [source-bound cancellation review](harness/offline-cancellation-read-review.json), [Root original review](harness/root-offline-original-aftercheck.json).

![Original actual offline window, with verifier still negative](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2544/update-proof/offline-capture/shipping-window.png)

The exact incoming signal and sender were not persisted. Source control-flow limits the incoming cancellation to SIGTERM/SIGINT; neither a sender nor equivalence to historical #2473 is claimed. Both attempts' raw artifacts and mtimes, state snapshots and hashes remain unchanged. No native retry or promotion has been performed. [Subsequent separate CPU-only completion](../offline-completion/README.md) passed actual production0/HTTP0 with exactly this historical native proof and zero new native starts. Root accepted the combined evidence separately; this original negative record is unchanged.

## Provenance and limits

Root viewed both complete original 640×360 PNGs and passed the unchanged strict reader's signature/chunk CRC/decode/IEND-at-EOF checks without changing inode, mtime or bytes. Both show the readable welcome menu over Lunden's winter/night scene. These are **unchanged whole original installed-window PNGs**, unlike the explicitly derived render-target streams in #2551. The capture reads only the exact child PID window on an authenticated private Xvfb; no visible user desktop is captured.

The frames use explicit software Vulkan/SM5, the preserved low stored profile and disabled sound. The 8 FPS display is not hardware performance evidence. No ordinary GPU/Windows/audio or broad scene-parity claim follows. Raw console retains `Project file not found: ../../../Lunden/Lunden.uproject`; the actual complete menu, liveness and game exit are the positive start evidence, not a warning-free log claim. The synthetic preserve.sav marker's unchanged bytes do not prove that it was loaded as a valid SaveGame; the real LundenSave.sav is separately hashed, and UI save/restart behavior remains covered by the source-bound UI acceptance.

All documented process identities and exact own slot/auth/invocation paths were independently absent after each attempt; source, 259 authored package bytes/exact read-only modes/nlink1, 5,334 world files and 27+3 harness inputs were unchanged. The actual installation state still matches the candidate confirmation snapshot and both actual SaveGames retain pre-Apply hashes. [Byte-exact public subset](publishable-files.json) and original [candidate13](harness/candidate-preserved-files.json)/[offline14](harness/offline-preserved-files.json) manifests distinguish private input paths from public copies. Executables/DLLs, private SaveGame bytes, authentication cookies and private-x.log are excluded. The preparatory 27-file manifest retains its original false/pending fields and records hashes for private DLLs; it does not claim that they are public.

This original-only Unreal release evidence has no applicable public-project port. The subsequent composite offline acceptance is recorded separately above. Full release promotion remains pending.
