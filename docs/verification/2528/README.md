# #2528: serialize Linux Zen clients before editor launch

The development runner and Linux Shipping cook now take the same atomic
`/tmp/lunden-unreal-zen-8558.lock` directory before their PC editor slot or memory
gate. Separate checkouts, data directories and user homes in this Linux
filesystem share that guard. The second invocation fails before editor launch;
no Zen process is stopped, no port/configuration is changed and no waiting editor
slot is reserved. `check` and release `--plan` do not take the guard.

A normal completion, timeout or handled cancellation releases only its own guard
when native cleanup completed. An uncatchable kill leaves the directory in
place. A cleanup failure also retains it. Recovery is intentionally manual after
checking the owning editor, descendants and services; a dead wrapper PID alone
never authorizes removal. Instance inode and exact owner bytes are checked before
removal. Manual/older runners, other Linux filesystems and WSL distributions do
not participate retroactively. Protected assets are unchanged.

## Completed process checks

[Original runner output](runner-tests.log): 27 tests passed in 3.007 seconds.
Actual short OS processes prove exclusion between different data directories,
continued first-editor activity, later successful acquisition, and a retained
guard after a killed supervisor. The competing process cannot take another PC
slot or remove the owner's marker. Existing TERM/INT cancellation, timeout,
subreaper, resistant-worker, shared-daemon and shader/screenshot-result checks
remain green. A simulated cleanup failure keeps cleanup unconfirmed.

[Original release output](release-tests.log): four tests passed, including the
actual occupied-guard boundary before PC slot/UAT launch with the holder's marker
unchanged. Existing release prerequisite gates remain green.

[Process/source receipt](process-checks.json) binds these exact logs and candidate
source files. [Original plan](PLAN.md) is preserved, with its initial proposed
native check still pending. The Shipping caller is included because its UAT child
can also launch an editor using Zen; it uses the same guard without adding any
development quality flag to the product.

## Remaining acceptance

**No Unreal editor was started for these process checks.** This is a useful code
checkpoint, not completed native acceptance. Confirm the real engine's port/data
path and the blocked second runner during the next independently required native
run, keeping both result records. No extra editor is needed for a contention
failure that must occur before launch. #2528 remains open until that check.

This original-only process/cache tool change has no meaningful product image,
player changelog, public web transfer or application release of its own. It
preserves Windows slot/memory gating, actual failures and owned descendant cleanup.
