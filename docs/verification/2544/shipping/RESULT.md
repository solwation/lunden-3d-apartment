# #2544 stock Linux Shipping evidence

Frozen source: `ea071ffcc6458f2d77b6500f7547918eb6075144`; game **0.3.5**, content **25**, Epic Linux **5.8.4**. Output: `/mnt/d/LundenBuilds/linux-0.3.5-2544/archive/Linux`. The archive contains **16 files / 851,161,420 bytes**. Its runtime SHA is `ae5b2fff8fabced405515b5f905532525e1ceecfa2176c37bb13877c7c530f38`, exactly the installed stock Shipping runtime.

| Observed layer | Actual outcome |
| --- | --- |
| Cook editor | Exit 0; 192.78 s |
| Stock BuildCookRun / UAT | Exit 0; BUILD SUCCESSFUL; BuildCookRun 274.91 s |
| Official release result | passed=true; logErrors=[]; source/import/build-info/runtime checks passed |
| Private wrapper | Normal exit 1 / raw wait 256 |
| Supervisor | Normal exit 1 / raw wait 256; 317.936 s; no cancel, signal, timeout or outstanding child |
| Recorder / actual tool | Intended exit 1; tool session 83452, completion 0c69f6, actual exit 1 |
| Separate approved read-only aggregate | Tool session 12652, completion e1faa1, exit 0; all five evidence gates passed; accepted=false pending Root |

The original negative private outcome remains unchanged. Its final core check read the whole UAT aggregate, which contains three later UnrealPak processes reporting 16 cores. The actual cook command included `-corelimit=4`; that exact cook editor's full abslog reports **4 logical cores and 3 shader workers**. `actual-cook-log-provenance.json` binds the full argv, editor PID 1872141/startTicks 3205305, frozen source, actual output run, raw SHA and original mtime. UAT normally copied/deleted the temporary abslog into a timestamp-renamed LocalBuildLogs file; exact SafeCopyFile/SafeDeleteFile events and the full UAT raw log are preserved. No new native or changed negative receipt was used to obtain this evidence.

The Root-reviewed read-only method is `offline-review/postflight_aggregate.py`, SHA `26dc52ea4c96f7a4c725f7c7e6682902ce393bfe589c679d9f0d083307920a10`. Its result SHA is `447a92ce8d7eb002254948052db25fab678431bc406eea57e5e2ce94243661e3`. It checks source/assets/world/27 inputs; both real status chains; exact cook-only log ownership/core/worker evidence and unrelated UnrealPak attribution; vendor/stage/archive/runtime/metadata/full archive hashes; and independent cleanup. It explicitly requires Root acceptance and leaves the private failure intact.

The exact Tessellation vendor file began at mode 555. After real Zen and PC-slot acquisition only, requested mode 755 read back as 777 on DrvFS; bytes and inode remained unchanged. Finally it returned to mode **555**. Vendor, stage and archive SHA are all `edc4f3b628a139c5e185bbaeca661c95c1f427368d3b92892c5cff36c56dd941`. No engine byte edit, dummy replacement, extra cook or automatic retry occurred.

Independent postflight passed all **259 authored bytes / exact Git-derived read-only modes / nlink1**, all **5334 Generated/Import files**, all **27 prepared inputs**, and clean frozen source. All **12 recorded own PID/startTicks identities** are absent, as are the exact own Zen lock, slot 1, Xvfb auth file and auth directory. The raw list and paths are in the aggregate and exit-summary. Root's independent receipt is separately preserved. No cleanup signal or OS setting change was used by the aggregate.

The three dynamic Root preflight baseline files were copied byte-for-byte with original mtimes into root-preflight-archive before startup; only their unpinned top-level names were freed. Actual startup measured and pinned a fresh stable baseline. This prevented a stale-baseline mismatch without changing any of the 27 reviewed inputs. Actual gates had WSL 27.779 GiB, Windows 21,397,172 KiB and stable historical 780 KiB swap; the during-run baseline and health history are retained. The job completed before its 600-second reassessment was due.

Shipping uses stock product graphics. The only process-local UAT addition is `-AdditionalCookerOptions=-corelimit=4`. Private authenticated Xvfb prevented a visible desktop window; no image/UI/native acceptance suite or baseline-copy verification was repeated. Packaging warnings remain in raw logs; no claim of warning-free rendering is made.

Root reviews and publishes evidence and owns later signing, candidate installation, actual accepted 0.3.4 update/save preservation, offline restart, fresh latest-channel carry and promotion. These subsequent release gates remain pending. No installer, sign or publish action was performed by this worker.
