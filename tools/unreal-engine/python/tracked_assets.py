"""#3059: committed (Git LFS) assets that a builder writes, rebuilt without a lock.

A builder of a committed asset (BP_LundenCoffee, BP_LundenHob, WBP_LundenBasketBadge) stamps it with the signature of the
scripts that build it and saves only when the stamp differs. In an ordinary clone such a file is read-only until its LFS
lock is taken, so a stamp that differs there (the committed asset was built from other scripts than the committed ones)
must not stop the import: `keep_committed` logs LUNDEN_STALE_TRACKED with both stamps and the builder goes on with the
committed asset, unchanged. The levels are built against it as before; whoever holds the lock rebuilds and commits it.
With the lock (the file writable) the builder rebuilds and saves as before.
"""
import os
import stat
import sys
from pathlib import Path

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))


def asset_file(path):
    """/Game/X/Y -> <project>/Content/X/Y.uasset"""
    return PROJECT / "Content" / (path.removeprefix("/Game/") + ".uasset")


def locked_out(path):
    """True when the committed asset's file exists and is read-only (no LFS lock taken in this clone)."""
    file = asset_file(path)
    return file.is_file() and not (file.stat().st_mode & stat.S_IWRITE) and not os.access(file, os.W_OK)


def keep_committed(path, have, want, what):
    """True when the committed asset at `path` (stamp `have`) is to be used unchanged: its stamp is the builder's
    signature `want` (unless the run has --force), or it differs but the file is read-only. The latter logs why, so a
    sync shows which asset still needs a locked rebuild.
    #3287: a matching stamp used to give False, so a builder without its own `have == want` test before this call
    (build_chicken_pieces.py, build_popcorn.py) rebuilt and re-saved its current committed class on every run, and a full
    sync, which makes every versioned package writable (#2991), left it changed in the worktree."""
    if have == want:
        return "--force" not in sys.argv
    if not locked_out(path):
        return False
    u.log_warning(f"LUNDEN_STALE_TRACKED {what}: {path} is stamped {str(have)[:16] or 'nothing'}, its builder gives "
                  f"{want[:16]}; kept unchanged (read-only without its LFS lock). Rebuild it with the lock and commit it.")
    return True
