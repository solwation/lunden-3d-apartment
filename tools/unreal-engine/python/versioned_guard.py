"""#3273: stop a builder before it rebuilds a versioned (Git LFS, read-only until locked) Blueprint it cannot save.

A builder that stamps its class with a hash of its sources rebuilds the class whenever one of those sources changed.
When that change was committed without the rebuilt class, a clean checkout still holds the old class read-only: the
builder used to rebuild the graph in memory and only fail at the save ("Could not save ..."), after the editor had
compiled every caller against the half-built class. require_writable() says so up front instead, as
build_interaction.py's LUNDEN_INTERACTION_STALE does (#3272).

Not part of any builder's hash on purpose: changing this helper does not make the committed classes stale."""
import os
from pathlib import Path

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))


def require_writable(path, builder, committed=None, wanted=None):
    """Raise when /Game/<path> is about to be rebuilt but its .uasset is read-only. committed and wanted are the
    stamp the class carries and the one this builder computes (shown shortened in the message)."""
    file = PROJECT / "Content" / (path[len("/Game/"):] + ".uasset")
    if not file.is_file() or os.access(file, os.W_OK):
        return
    stamps = f" (spec {(committed or 'none')[:12]}, script {wanted[:12]})" if wanted else ""
    raise RuntimeError(f"LUNDEN_STALE_VERSIONED {path}{stamps} must be rebuilt by {builder} but its file is read-only: "
                       "the committed class was not rebuilt after its sources changed. Nothing was changed. Take git lfs "
                       f"lock on {file.relative_to(PROJECT.parents[1]).as_posix()}, clear the read-only attribute, run "
                       f"{builder} again and commit the class with the script.")
