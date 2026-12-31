#!/usr/bin/env python3
"""List or prune committed issue images per the retention rules (#1879).

Rules (CLAUDE.md "Image retention", docs/development/verification.md "Image retention"):

* Long-term material is never touched here: `docs/peab/`, `docs/foton/`, `docs/references/`,
  `docs/ingame-reports/` (the report importer checks those paths on main), `textures/`, `icons/`,
  and any image referenced by name from a text file outside the issue directories
  (README.md, docs/development, src, tools, data...).
* Issue evidence under `docs/verification/<N>[-suffix]/` and `docs/validation/issue-N[-M]/`
  is kept while any named issue is open and for a grace period after it closes; afterwards the
  images are pruned and the text files (README, manifests, logs) stay.
* Loose `docs/<name>.<ext>` images are reference material or bug/before screenshots. The tool only
  reports loose images that nothing references (`--loose`); deciding which of them are product or
  site references worth keeping is a manual review, so they are never pruned automatically.

* Markdown links to a pruned image are pinned to the last pushed commit that has it (#3462), so the
  READMEs keep showing their images. `--fix-links` does the same for images that are already gone.

Usage:
  python3 tools/image_retention.py              # report counts/sizes and prunable candidates
  python3 tools/image_retention.py --loose      # also list unreferenced loose docs images
  python3 tools/image_retention.py --prune      # git rm the candidates (closed > --grace days)
  python3 tools/image_retention.py --fix-links  # pin links to images an earlier commit removed
  python3 tools/image_retention.py --grace 0    # treat every closed issue as expired

Issue states come from the REST API through `gh api`, which also works in cloud sessions (#3461).
An issue whose state is unknown counts as open, so nothing is pruned without evidence. Run from the
repository root of an ext4 checkout; commit the removal with the housekeeping issue reference.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote, unquote

IMAGE_EXT = ('.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.mp4', '.webm')
TEXT_EXT = ('.md', '.js', '.cjs', '.mjs', '.json', '.html', '.txt', '.yml', '.yaml', '.css', '.sh', '.py', '.csv')
LONG_TERM_PREFIXES = ('docs/peab/', 'docs/foton/', 'docs/references/', 'docs/ingame-reports/', 'textures/', 'icons/')
ISSUE_DIR = re.compile(r'^docs/(?:verification/|validation/issue-)([0-9][0-9-]*)(?:[^/]*)/')
NUMBER = re.compile(r'[0-9]+')
DEFAULT_GRACE_DAYS = 30
PAGE = 100
PARALLEL = 4
REPO = 'solwation/lunden-3d-apartment'
LINK_DEST = re.compile(r'\]\(\s*(?:<([^<>\n]+)>|((?:[^()\s<>]|\([^()\s]*\))+))')


def git_files(root):
    out = subprocess.run(['git', 'ls-files', '-z'], cwd=root, check=True, capture_output=True).stdout
    return [p for p in out.decode('utf-8', 'surrogateescape').split('\0') if p]


def issue_numbers(path):
    """Issue numbers an evidence path belongs to, or () for anything else.

    `docs/verification/1848-ui/x.png` -> (1848,); `docs/validation/issue-1500-1503/x.png` -> (1500, 1503).
    """
    m = ISSUE_DIR.match(path)
    if not m:
        return ()
    return tuple(int(n) for n in NUMBER.findall(m.group(1)))


def is_image(path):
    return path.lower().endswith(IMAGE_EXT)


def referenced_basenames(root, files):
    """Basenames mentioned in any tracked text file outside the issue evidence directories."""
    names = set()
    candidates = {os.path.basename(p) for p in files if is_image(p)}
    for p in files:
        if not p.lower().endswith(TEXT_EXT) or issue_numbers(p):
            continue
        try:
            text = Path(root, p).read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        lower = text.lower()
        if not any(ext in lower for ext in IMAGE_EXT):
            continue
        found = {name for name in candidates if name in text}
        names |= found
        candidates -= found
    return names


def closed_page(root, page):
    """One page of closed issues and pull requests as REST objects; raises when gh fails."""
    out = subprocess.run(
        ['gh', 'api', f'repos/{{owner}}/{{repo}}/issues?state=closed&sort=created&direction=asc&per_page={PAGE}&page={page}'],
        cwd=root, check=True, stdout=subprocess.PIPE, text=True).stdout
    return json.loads(out)


def closed_issues(root, fetch=closed_page):
    """{number: closed_at datetime} for every closed issue. Pages are numbered here: `--paginate` can stop early."""
    result, first = {}, 1
    with ThreadPoolExecutor(PARALLEL) as pool:
        while True:
            pages = list(pool.map(lambda n: fetch(root, n), range(first, first + PARALLEL)))
            for item in (i for page in pages for i in page):
                if item.get('closed_at') and 'pull_request' not in item:
                    result[int(item['number'])] = datetime.fromisoformat(item['closed_at'].replace('Z', '+00:00'))
            if len(pages[-1]) < PAGE:
                return result
            first += PARALLEL


def classify(files, referenced, closed, now, grace):
    """Split tracked image paths into kept long-term, kept (open/recent/referenced) and prunable."""
    prunable, kept_evidence, loose, long_term = [], [], [], []
    for p in files:
        if not is_image(p):
            continue
        if p.startswith(LONG_TERM_PREFIXES):
            long_term.append(p)
            continue
        numbers = issue_numbers(p)
        if not numbers:
            loose.append(p)
            continue
        if os.path.basename(p) in referenced:
            kept_evidence.append(p)
            continue
        expired = all(n in closed and closed[n] + grace <= now for n in numbers)
        (prunable if expired else kept_evidence).append(p)
    return long_term, kept_evidence, loose, prunable


def is_image_link(text, close):
    """Whether the link text ending at the bracket `close` starts with `![`."""
    depth = 0
    for i in range(close, -1, -1):
        depth += {']': 1, '[': -1}.get(text[i], 0)
        if depth == 0:
            return i > 0 and text[i - 1] == '!'
    return False


def pin_links(text, doc, present, revision):
    """(new text, pinned targets, unresolved targets) for the image links in `doc` whose file is gone.

    `present(path)` says whether a repository path still exists; `revision(path)` gives the commit
    that last had it, or None.
    """
    out, at, pinned, unresolved = [], 0, [], []
    for m in LINK_DEST.finditer(text):
        group = 1 if m.group(1) is not None else 2
        dest = unquote(re.split('[#?]', m.group(group))[0])
        if not dest or re.match(r'[a-zA-Z][a-zA-Z0-9+.-]*:|/', dest):
            continue
        path = os.path.normpath(os.path.join(os.path.dirname(doc), dest)).replace(os.sep, '/')
        if path.startswith('..') or present(path):
            continue
        sha = revision(path)
        if not sha:
            unresolved.append(path)
            continue
        if not is_image(path):
            base = f'https://github.com/{REPO}/tree'
        elif is_image_link(text, m.start()):
            base = f'https://raw.githubusercontent.com/{REPO}'
        else:
            base = f'https://github.com/{REPO}/blob'
        # an angle-bracket destination loses its brackets: the pinned URL has no spaces
        start, end = (m.start(1) - 1, m.end(1) + 1) if group == 1 else m.span(2)
        out += [text[at:start], f'{base}/{sha}/{quote(path)}']
        at = end
        pinned.append(path)
    return ''.join(out) + text[at:], pinned, unresolved


def pin_documents(root, files, revision):
    """Pin the links in every tracked Markdown file; `files` are the paths that remain."""
    remaining = set(files)
    for p in files:
        while (p := os.path.dirname(p)):
            remaining.add(p)
    pinned, unresolved = 0, []
    for doc in (p for p in files if p.lower().endswith('.md') and not p.startswith('.orchestra/shared/')):
        with open(Path(root, doc), encoding='utf-8', newline='') as f:
            text = f.read()
        # an untracked file or folder in the checkout still resolves for the reader
        new, done, missing = pin_links(text, doc, lambda p: p in remaining or Path(root, p).exists(), revision)
        unresolved += [(doc, p) for p in missing]
        if done:
            with open(Path(root, doc), 'w', encoding='utf-8', newline='') as f:
                f.write(new)
            subprocess.run(['git', 'add', '--', doc], cwd=root, check=True)
            pinned += len(done)
    return pinned, unresolved


def published_commit(root):
    """The newest commit of this checkout that is on origin/main, so its URLs load."""
    return subprocess.run(['git', 'merge-base', 'HEAD', 'origin/main'], cwd=root, check=True,
                          capture_output=True, text=True).stdout.strip()


def last_revisions(root):
    """{removed path or folder: parent of the published commit that removed it}, newest removal first."""
    log = subprocess.run(['git', '-c', 'core.quotepath=off', 'log', '--first-parent', '-m', '--no-renames',
                          '--diff-filter=D', '--name-only', '--format=%x00%P', published_commit(root), '--', 'docs'],
                         cwd=root, check=True, capture_output=True, text=True).stdout
    result = {}
    for entry in log.split('\0')[1:]:
        parents, *paths = entry.splitlines()
        for p in filter(None, paths):
            while p:
                result.setdefault(p, parents.split()[0])
                p = os.path.dirname(p)
    return result


def total_size(root, paths):
    size = 0
    for p in paths:
        try:
            size += Path(root, p).stat().st_size
        except OSError:
            pass
    return size


def mb(size):
    return f'{size / 1e6:.1f} MB'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', default='.', help='repository root (default: current directory)')
    ap.add_argument('--grace', type=int, default=DEFAULT_GRACE_DAYS, help='days after closing before pruning')
    ap.add_argument('--prune', action='store_true', help='git rm the prunable images')
    ap.add_argument('--loose', action='store_true', help='list unreferenced loose docs images for manual review')
    ap.add_argument('--fix-links', action='store_true', help='pin Markdown links to images removed earlier, then stop')
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    files = git_files(root)
    if args.fix_links:
        pinned, unresolved = pin_documents(root, files, last_revisions(root).get)
        print(f'pinned {pinned} links to removed files')
        for doc, p in unresolved:
            print('  not in the history:', doc, p)
        return 0
    referenced = referenced_basenames(root, files)
    closed = closed_issues(root)
    print(f'closed issues read: {len(closed)}')
    now = datetime.now(timezone.utc)
    long_term, kept, loose, prunable = classify(files, referenced, closed, now, timedelta(days=args.grace))
    print(f'long-term material: {len(long_term)} files, {mb(total_size(root, long_term))}')
    print(f'issue evidence kept (open, within {args.grace} days or referenced): {len(kept)} files, {mb(total_size(root, kept))}')
    print(f'loose docs images: {len(loose)} files, {mb(total_size(root, loose))}')
    print(f'prunable issue images: {len(prunable)} files, {mb(total_size(root, prunable))}')
    for p in prunable:
        print('  prune', p)
    if args.loose:
        unreferenced = [p for p in loose if os.path.basename(p) not in referenced]
        print(f'unreferenced loose docs images (manual review): {len(unreferenced)} files, {mb(total_size(root, unreferenced))}')
        for p in unreferenced:
            print('  review', p)
    if args.prune and prunable:
        sha = published_commit(root)
        had = set(subprocess.run(['git', 'ls-tree', '-r', '-z', '--name-only', sha, '--', 'docs'], cwd=root, check=True,
                                 capture_output=True).stdout.decode('utf-8', 'surrogateescape').split('\0'))
        prunable = [p for p in prunable if p in had]  # an unpublished image has no URL to pin
        subprocess.run(['git', 'rm', '-q', '--'] + prunable, cwd=root, check=True)
        gone = set(prunable) | {os.path.dirname(p) for p in prunable}
        pinned, _ = pin_documents(root, git_files(root), lambda p: sha if p in gone else None)
        print(f'removed {len(prunable)} files from the index and pinned {pinned} links to {sha[:9]}; review `git status` and commit with the issue reference')
    return 0


if __name__ == '__main__':
    sys.exit(main())
