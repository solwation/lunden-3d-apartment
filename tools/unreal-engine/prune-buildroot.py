#!/usr/bin/env python3
"""Prune old build folders under the LundenBuilds roots (#3337).

Dry run by default; `--apply` deletes. Runs from WSL, plain Linux or Windows Python.
Finds its roots itself: LUNDEN_BUILD_ROOTS (os.pathsep- or comma-separated) overrides;
otherwise every existing one of /mnt/c/LundenBuilds, /mnt/d/LundenBuilds, ~/LundenBuilds
(and C:\\LundenBuilds, D:\\LundenBuilds on Windows). `--root` overrides both.

Deleted: top-level folders and loose log/script/capture files whose newest entry
anywhere inside is older than `--days` (default 5). Inside `exports`, the same rule
applies per child; `exports` itself stays.

Always protected:
  - git checkouts: a `.git` file or folder anywhere inside the folder, dirty or not;
  - folders holding an `.orchestra-claim`/`orchestra-claim` for an open issue
    (any claim counts as open when `gh` cannot tell);
  - release output roots: `release`, `release-<digit>...`, LUNDEN_RELEASE_ROOT paths;
  - `exports` itself, and its children newer than `--days`;
  - names matching a glob in the root's `_keep.txt` or `--protect`;
  - root-level names starting with `_` (the keep list and the prune logs);
  - other loose root files (patches, bundles, keys, assets): maybe unpublished work.
Symlinks and junctions are never followed: they are measured and removed as links.

`--if-below GB` prunes a root only when its drive has less than GB free, so the check
is cheap enough to run before every heavy build, sync or export.
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

GB = 1024 ** 3
DEFAULT_DAYS = 5
DEFAULT_ROOTS = ["/mnt/c/LundenBuilds", "/mnt/d/LundenBuilds", "~/LundenBuilds",
                 r"C:\LundenBuilds", r"D:\LundenBuilds"]
CLAIM_NAMES = {".orchestra-claim", "orchestra-claim"}
CONTAINERS = {"exports"}
# Loose root files that are only build/test logs, run scripts or captures. Anything else
# (patches, bundles, keys, assets) may be the only copy of unpublished work and stays.
LOOSE_RE = re.compile(r"\.(log(\.\d+)?|ps1|cmd|bat|py|txt|json|csv|jpg|jpeg|png)$", re.IGNORECASE)
RELEASE_RE = re.compile(r"^release(-\d.*)?$", re.IGNORECASE)
ISSUE_RE = re.compile(r"^\s*issue\s*=\s*([\w.-]+/[\w.-]+)#(\d+)", re.MULTILINE)
LOG_NAME = "_prune-log.txt"


@dataclass
class Scan:
    size: int = 0
    newest: float = 0.0
    has_git: bool = False
    claims: list = field(default_factory=list)  # (repo, number)
    links: int = 0


def scan(path: Path, cutoff: float | None = None) -> Scan:
    """Walk without following links; collect size, newest mtime, git and claims.

    With a cutoff, stop early once the folder is known to be kept (git or a recent
    entry); size is then partial, which is fine because only deletions report it.
    """
    result = Scan()
    try:
        st = os.lstat(path)
    except OSError:
        return result
    result.size, result.newest = st.st_size, st.st_mtime
    if os.path.islink(path) or not os.path.isdir(path):
        if os.path.islink(path):
            result.links += 1
        return result
    stack = [str(path)]
    while stack:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            continue
        for entry in entries:
            try:
                st = entry.stat(follow_symlinks=False)
            except OSError:
                continue
            result.size += st.st_size
            result.newest = max(result.newest, st.st_mtime)
            if entry.name == ".git":
                result.has_git = True
            if cutoff is not None and (result.has_git or result.newest >= cutoff):
                return result
            if entry.is_symlink() or getattr(entry, "is_junction", lambda: False)():
                result.links += 1
                continue
            if entry.name in CLAIM_NAMES and entry.is_file(follow_symlinks=False):
                result.claims.extend(read_claim(entry.path))
            if entry.is_dir(follow_symlinks=False):
                stack.append(entry.path)
    return result


def read_claim(path: str):
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [("?", 0)]
    found = [(m.group(1), int(m.group(2))) for m in ISSUE_RE.finditer(text)]
    return found or [("?", 0)]


_issue_cache: dict = {}


def issue_open(repo: str, number: int) -> bool:
    """True unless gh says the issue is closed; unknown counts as open."""
    if repo == "?" or not number:
        return True
    key = (repo, number)
    if key not in _issue_cache:
        try:
            out = subprocess.run(["gh", "issue", "view", str(number), "-R", repo, "--json", "state",
                                  "--jq", ".state"], capture_output=True, text=True, timeout=60)
            _issue_cache[key] = not (out.returncode == 0 and out.stdout.strip().upper() == "CLOSED")
        except (OSError, subprocess.SubprocessError):
            _issue_cache[key] = True
    return _issue_cache[key]


def discover_roots(explicit) -> list[Path]:
    if explicit:
        raw = explicit
    elif os.environ.get("LUNDEN_BUILD_ROOTS"):
        raw = [p for p in re.split(r"[,%s]" % re.escape(os.pathsep), os.environ["LUNDEN_BUILD_ROOTS"]) if p.strip()]
    else:
        raw = DEFAULT_ROOTS
    roots, seen = [], set()
    for item in raw:
        path = Path(os.path.expanduser(item.strip()))
        if os.name != "nt" and re.match(r"^[A-Za-z]:\\", item):
            continue
        if not path.is_dir() or path.is_symlink():
            continue
        key = os.path.realpath(path)
        if key not in seen:
            seen.add(key)
            roots.append(path)
    return roots


def keep_patterns(root: Path, extra) -> list[str]:
    patterns = list(extra or [])
    keep = root / "_keep.txt"
    if keep.is_file():
        for line in keep.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip().replace("\\", "/").strip("/")
            if line and not line.startswith("#"):
                patterns.append(line)
    for env in filter(None, os.environ.get("LUNDEN_RELEASE_ROOT", "").split(os.pathsep)):
        patterns.append(env)
    return patterns


def matches_keep(root: Path, rel: str, patterns) -> bool:
    full = os.path.normcase(os.path.normpath(str(root / rel)))
    for pattern in patterns:
        p = pattern.replace("\\", "/").strip("/")
        if fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel.split("/")[-1], p):
            return True
        if os.path.isabs(pattern) and os.path.normcase(os.path.normpath(pattern)) == full:
            return True
    return False


def classify(root: Path, rel: str, cutoff: float, patterns, top: bool):
    """Return (action, reason, scan) where action is 'delete' or 'keep'."""
    path = root / rel
    name = rel.split("/")[-1]
    if top and name.startswith("_"):
        return "keep", "meta file", None
    is_dir = path.is_dir() and not path.is_symlink()
    if top and is_dir and RELEASE_RE.match(name):
        return "keep", "release output root", None
    if matches_keep(root, rel, patterns):
        return "keep", "keep list", None
    if top and not is_dir and not path.is_symlink() and not LOOSE_RE.search(name):
        return "keep", "possible work file", None
    if (path / ".git").exists() and not path.is_symlink():
        return "keep", "git checkout", None
    info = scan(path, cutoff)
    if info.has_git:
        return "keep", "git checkout", info
    if info.newest >= cutoff:
        return "keep", "recent", info
    open_claims = [c for c in info.claims if issue_open(*c)]
    if open_claims:
        repo, number = open_claims[0]
        return "keep", f"claim {repo}#{number}", info
    return "delete", "old", info


def plan_root(root: Path, days: float, extra_protect, now: float):
    cutoff = now - days * 86400
    patterns = keep_patterns(root, extra_protect)
    rows = []
    for entry in sorted(os.listdir(root)):
        if entry in CONTAINERS and (root / entry).is_dir() and not (root / entry).is_symlink():
            rows.append((entry, "keep", "container", None))
            for child in sorted(os.listdir(root / entry)):
                rel = f"{entry}/{child}"
                action, reason, info = classify(root, rel, cutoff, patterns, top=False)
                rows.append((rel, action, reason, info))
            continue
        action, reason, info = classify(root, entry, cutoff, patterns, top=True)
        rows.append((entry, action, reason, info))
    return rows


def still_deletable(path: Path, cutoff: float) -> bool:
    """Cheap re-check right before deletion (a worker may have started meanwhile)."""
    try:
        if os.lstat(path).st_mtime >= cutoff:
            return False
    except OSError:
        return False
    if os.path.islink(path) or not path.is_dir():
        return True
    if (path / ".git").exists():
        return False
    for name in CLAIM_NAMES:
        if (path / name).is_file() and any(issue_open(*c) for c in read_claim(str(path / name))):
            return False
    return True


def remove(path: Path) -> None:
    if os.path.islink(path) or not path.is_dir():
        os.unlink(path)
        return
    posix = str(path)
    if re.match(r"^/mnt/[a-z]/", posix) and shutil.which("cmd.exe"):
        try:
            win = subprocess.run(["wslpath", "-w", posix], capture_output=True, text=True, check=True).stdout.strip()
            subprocess.run(["cmd.exe", "/c", "rmdir", "/s", "/q", win], cwd="/mnt/c",
                           capture_output=True, timeout=3600)
        except (OSError, subprocess.SubprocessError):
            pass
        if not os.path.lexists(path):
            return
    shutil.rmtree(path)


def fmt_gb(n: int) -> str:
    return f"{n / GB:.2f} GB"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="delete (default: dry run)")
    ap.add_argument("--days", type=float, default=DEFAULT_DAYS, help="age limit in days (default 5)")
    ap.add_argument("--if-below", "--min-free-gb", dest="if_below", type=float,
                    help="only prune a root whose drive has less than this many GB free")
    ap.add_argument("--protect", action="append", default=[], help="extra glob or path to keep (repeatable)")
    ap.add_argument("--root", action="append", default=[], help="build root (overrides discovery)")
    ap.add_argument("--verbose", "-v", action="store_true", help="also list kept entries")
    args = ap.parse_args(argv)

    roots = discover_roots(args.root)
    if not roots:
        print("prune-buildroot: no build roots on this machine; nothing to do")
        return 0
    now = time.time()
    total_freed = 0
    for root in roots:
        free = shutil.disk_usage(root).free
        print(f"{root}: {fmt_gb(free)} free")
        if args.if_below is not None and free >= args.if_below * GB:
            print(f"  free space >= {args.if_below:g} GB: nothing to do")
            continue
        rows = plan_root(root, args.days, args.protect, now)
        doomed = [(rel, info) for rel, action, _, info in rows if action == "delete"]
        kept = [(rel, reason, info) for rel, action, reason, info in rows if action == "keep"]
        size = sum(info.size for _, info in doomed)
        verb = "deleting" if args.apply else "would delete"
        print(f"  {verb} {len(doomed)} entries, {fmt_gb(size)}; keeping {len(kept)}")
        for rel, info in doomed:
            age = (now - info.newest) / 86400
            print(f"    - {rel}  {fmt_gb(info.size)}  {age:.1f} d")
        if args.verbose:
            for rel, reason, info in kept:
                print(f"    = {rel}  [{reason}]" + (f"  {fmt_gb(info.size)}" if info else ""))
        else:
            notable = [(r, why) for r, why, _ in kept if why not in ("recent", "meta file")]
            for rel, reason in notable:
                print(f"    = {rel}  [{reason}]")
        if not args.apply or not doomed:
            continue
        cutoff = now - args.days * 86400
        freed = 0
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
        with open(root / LOG_NAME, "a", encoding="utf-8") as log:
            for rel, info in doomed:
                path = root / rel
                if not still_deletable(path, cutoff):
                    log.write(f"{stamp} skipped {rel} (changed since scan)\n")
                    continue
                try:
                    remove(path)
                except OSError as err:
                    log.write(f"{stamp} failed {rel}: {err}\n")
                    print(f"    ! {rel}: {err}", file=sys.stderr)
                    continue
                freed += info.size
                log.write(f"{stamp} deleted {rel} {info.size / GB:.3f} GB\n")
            log.write(f"{stamp} freed {freed / GB:.2f} GB; free now {shutil.disk_usage(root).free / GB:.1f} GB\n")
        total_freed += freed
        print(f"  freed {fmt_gb(freed)}; now {fmt_gb(shutil.disk_usage(root).free)} free (log: {root / LOG_NAME})")
    if args.apply:
        print(f"total freed {fmt_gb(total_freed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
