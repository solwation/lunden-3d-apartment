#!/usr/bin/env python3
"""Check relative Markdown links and heading anchors in all tracked *.md files.

Standard library only. Run from anywhere inside the repository:

    python3 scripts/check-links.py

Exit status 0 when every relative link and anchor resolves, 1 otherwise.
Ignored: http(s)/mailto/other-scheme links, links in fenced code blocks and inline code
(also a code span that wraps onto the next line of its paragraph).
Link text may contain balanced brackets one level deep, so both targets of a linked
image `[![alt](img.png)](target.md)` are checked. A destination may be in angle brackets
with spaces, `[x](<my file.md>)`, or bare with parentheses balanced one level deep.
A link whose text wraps onto the next line of a paragraph is checked; its reported line
is the one where the link target starts. Paragraphs end at a blank line, heading, fence
or list item.
"""
import os
import re
import subprocess
import sys
from urllib.parse import unquote

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^\s{0,3}#{1,6}[ \t]+(.*?)[ \t#]*$")
INLINE_CODE = re.compile(r"(`+)(.+?)\1", re.DOTALL)
# link text may hold one level of balanced brackets, such as the image of a linked image
TEXT = r"(?:[^\[\]\\]|\\.|\[(?:[^\[\]\\]|\\.)*\])*"
# a destination is <...> (spaces allowed) or bare, with parentheses balanced one level deep
DEST = r"(?:<([^<>\n]*)>|((?:[^()\s\\]|\\.|\((?:[^()\s\\]|\\.)*\))+))"
LINK = re.compile(r"!?\[(" + TEXT + r")\]\(\s*" + DEST + r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?\s*\)")
REFDEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*" + DEST + r"(?:\s+.*)?$")
LIST_ITEM = re.compile(r"^\s{0,3}(?:[-*+]|\d{1,9}[.)])[ \t]")
HTML_TAGS = re.compile(r"<[^>]+>")


def slug(text):
    """GitHub heading slug: lowercase, drop punctuation except - and _, spaces to -."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = HTML_TAGS.sub("", text).replace("`", "").replace("*", "").lower()
    out = []
    for ch in text:
        if ch.isalnum() or ch in "-_":
            out.append(ch)
        elif ch in " \t":
            out.append("-")
    return "".join(out)


def destination(m, group):
    """(start, text) of the destination in DEST's groups from `group` on (angle or bare)."""
    g = group if m.group(group) is not None else group + 1
    return m.start(g), m.group(g)


def scan(path):
    """Return (anchors, links); links are (line number, target)."""
    anchors, links, seen = set(), [], {}
    fence, para = None, []

    def flush():
        """Check links in the buffered paragraph; code spans are blanked, newlines kept."""
        text = "".join(t for _, t in para)
        text = INLINE_CODE.sub(lambda c: re.sub(r"[^\n]", " ", c.group(0)), text)
        starts = [0]
        for _, t in para:
            starts.append(starts[-1] + len(t))
        found = []
        for m in LINK.finditer(text):
            found.append(destination(m, 2))
            # a link inside the text, such as [![alt](img.png)](target.md)
            found += [destination(n, 2) for n in LINK.finditer(text, m.start(1), m.end(1))]
        for pos, target in sorted(found):
            idx = max(i for i in range(len(para)) if starts[i] <= pos)
            links.append((para[idx][0], target))
        para.clear()

    with open(path, encoding="utf-8") as fh:
        for no, line in enumerate(fh, 1):
            m = FENCE.match(line)
            if fence or m or not line.strip() or HEADING.match(line) or LIST_ITEM.match(line):
                flush()
            if fence:
                if (m and m.group(1)[0] == fence[0]
                        and len(m.group(1)) >= fence[1]
                        and not m.group(2).strip(" \t\r")):
                    fence = None
                continue
            if m and (m.group(1)[0] == "~" or "`" not in m.group(2)):
                fence = (m.group(1)[0], len(m.group(1)))
                continue
            h = HEADING.match(line)
            if h:
                base = slug(h.group(1))
                n = seen.get(base, 0)
                anchor = base if n == 0 else "%s-%d" % (base, n)
                while anchor in anchors:
                    n += 1
                    anchor = "%s-%d" % (base, n)
                seen[base] = n + 1
                anchors.add(anchor)
            para.append((no, line if line.endswith("\n") else line + "\n"))
            clean = INLINE_CODE.sub("", line)
            r = REFDEF.match(clean)
            if r:
                links.append((no, destination(r, 1)[1]))
        flush()
    return anchors, links


def main():
    root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()
    os.chdir(root)
    out = subprocess.check_output(["git", "ls-files", "*.md"], text=True)
    files = [f for f in out.split("\n") if f]
    data = {f: scan(f) for f in files}
    problems, count = [], 0
    for f in files:
        for no, target in data[f][1]:
            if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target) or target.startswith("//"):
                continue
            count += 1
            dest, _, frag = target.partition("#")
            frag = unquote(frag).lower()
            if dest:
                path = os.path.normpath(os.path.join(os.path.dirname(f), unquote(dest)))
            else:
                path = f
            if not os.path.exists(path):
                problems.append("%s:%d: missing file: %s" % (f, no, target))
                continue
            if frag and path.endswith(".md"):
                if path not in data:
                    data[path] = scan(path)
                if frag not in data[path][0]:
                    problems.append("%s:%d: missing anchor: %s" % (f, no, target))
    if problems:
        print("\n".join(problems))
        print("FAIL: %d broken link(s) in %d Markdown files" % (len(problems), len(files)))
        return 1
    print("OK: %d relative links checked in %d Markdown files" % (count, len(files)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
