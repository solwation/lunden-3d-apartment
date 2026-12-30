"""#3456: track the three imported levels copied by build_interaction.

The versioned classes hash build_interaction.py itself. Keep this map-only
contract outside it. Both run-python.ps1 and run_checks.py use this entry.
"""
import hashlib
import json
from pathlib import Path
import sys


def inputs(builder):
    levels = {"l1007": (builder.SOURCE, builder.TARGET), **builder.ENTRANCE_LEVELS}
    root = builder.PROJECT / "Content"

    def package(name):
        return root / (name.removeprefix("/Game/") + ".umap")

    return {zone: (package(source), package(target)) for zone, (source, target) in levels.items()}


def snapshot(levels):
    # Later builders edit the *targets* in place. Only the sources are immutable.
    return {zone: hashlib.sha256(source.read_bytes()).hexdigest() for zone, (source, _) in levels.items()}


def verify(levels, expected):
    actual = snapshot(levels)
    if actual != expected:
        changed = [z for z in actual if not isinstance(expected, dict) or actual[z] != expected.get(z)]
        raise RuntimeError("Interaction source changed: " + ", ".join(changed or actual))
    for _, target in levels.values():
        if target.stat().st_size == 0:
            raise RuntimeError(f"Empty interaction map: {target}")


def run(builder, args):
    levels = inputs(builder)
    generated = builder.PROJECT / "Content/Lunden/Generated"
    stamp = generated / "interaction-sources.json"
    pending = stamp.with_suffix(".pending")
    if "--check" in args:
        if not stamp.is_file():
            raise RuntimeError("Interaction sources unverified or later builders incomplete: run sync-import.ps1")
        verify(levels, json.loads(stamp.read_text(encoding="utf-8")))
        builder.main(args)
        return

    before = snapshot(levels)
    # A standalone build also removes later actors (including the world clock).
    # Invalidate the release gate and both generations before touching any map.
    (generated / "sync-stamp.json").unlink(missing_ok=True)
    stamp.unlink(missing_ok=True)
    pending.unlink(missing_ok=True)
    builder.main(args)
    verify(levels, before)
    # Never publish here. Invoke-Builders promotes this file atomically only
    # after this editor exits successfully AND the entire tail has succeeded.
    pending.write_text(json.dumps(before, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_interaction
    run(build_interaction, sys.argv[1:])
