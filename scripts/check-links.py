#!/usr/bin/env python3
"""Check relative Markdown links and anchors (headings, `<a id>`, `<a name>`) in all tracked *.md files.

Standard library only. Run from anywhere inside the repository:

    python3 scripts/check-links.py

Exit status 0 when every relative link and anchor resolves, 1 otherwise.
Ignored: http(s)/mailto/other-scheme links, links in fenced code blocks and inline code
(also a code span that wraps onto the next line of its paragraph).
Link text may contain balanced brackets one level deep, so both targets of a linked
image `[![alt](img.png)](target.md)` are checked. A destination may be in angle brackets
with spaces, `[x](<my file.md>)`, or bare with parentheses balanced one level deep.
A link whose text wraps onto the next line of a paragraph is checked; its reported line
is the one where the link target starts. Paragraphs end at a blank line, heading, fence,
list item or blockquote boundary; fenced code blocks inside list items and blockquotes
are also ignored.
"""
import os
import re
import subprocess
import sys
from urllib.parse import unquote

FENCE = re.compile(r"^(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+(.*?)[ \t#]*$")
BQ = re.compile(r"^ {0,3}> ?")
INLINE_CODE = re.compile(r"(`+)(.+?)\1", re.DOTALL)
# link text may hold one level of balanced brackets, such as the image of a linked image
TEXT = r"(?:[^\[\]\\]|\\.|\[(?:[^\[\]\\]|\\.)*\])*"
# a destination is <...> (spaces allowed) or bare, with parentheses balanced one level deep
DEST = r"(?:<([^<>\n]*)>|((?:[^()\s\\]|\\.|\((?:[^()\s\\]|\\.)*\))+))"
LINK = re.compile(r"!?\[(" + TEXT + r")\]\(\s*" + DEST + r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?\s*\)")
REFDEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*" + DEST + r"(?:\s+.*)?$")
LIST_ITEM = re.compile(r"^( {0,3})((?:[-*+]|\d{1,9}[.)])([ \t]+|$))")
HTML_TAGS = re.compile(r"<[^>]+>")
# an explicit anchor, <a id="x"></a> or <a name="x"></a>; GitHub resolves links to both
HTML_ANCHOR = re.compile(r"<a\s(?:[^>]*\s)?(?:id|name)\s*=\s*[\"']?([^\s\"'>]+)", re.IGNORECASE)
EMPH_UNDERSCORE = re.compile(r"(?<![0-9A-Za-z_])(__?)(?=\S)(.+?)(?<=\S)\1(?![0-9A-Za-z_])")
ESCAPED_PUNCT = re.compile(r"\\([!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~])")


def slug(text):
    """GitHub heading slug: lowercase, drop punctuation except - and _, spaces to -."""
    codes = []

    def save_code(m):
        c = m.group(2)
        if len(c) >= 2 and c.startswith(" ") and c.endswith(" ") and c.strip(" "):
            c = c[1:-1]
        codes.append(c)
        return "\x00%d\x00" % (len(codes) - 1)

    text = INLINE_CODE.sub(save_code, text)
    for _ in range(2):
        text = LINK.sub(r"\1", text)
    text = HTML_TAGS.sub("", text)
    while True:
        nxt = EMPH_UNDERSCORE.sub(r"\2", text)
        if nxt == text:
            break
        text = nxt
    text = ESCAPED_PUNCT.sub(r"\1", text).replace("*", "").replace("`", "")
    text = re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text).lower()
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


def indent_cols(line):
    """Return (leading_whitespace_columns, rest_of_line) with 4-column tab stops."""
    col, i = 0, 0
    while i < len(line) and line[i] in " \t":
        col += 4 - (col % 4) if line[i] == "\t" else 1
        i += 1
    return col, line[i:]


def consume_indent(line, needed):
    """Consume at least `needed` columns of leading whitespace, or return None."""
    col, i = 0, 0
    while col < needed and i < len(line):
        if line[i] == " ":
            col += 1
        elif line[i] == "\t":
            col += 4 - (col % 4)
        else:
            return None
        i += 1
    if col < needed:
        return None
    return " " * (col - needed) + line[i:]


def match_fence(line, max_indent=3):
    """Return FENCE match when `line` opens/closes a fence within `max_indent` columns."""
    col, body = indent_cols(line)
    return FENCE.match(body) if col <= max_indent else None


def match_containers(rest, containers, keep_list_on_blank=False):
    """Consume active container prefixes from `rest`; return (matched_count, rest)."""
    matched = 0
    for kind, indent in containers:
        if kind == "bq":
            bm = BQ.match(rest)
            if not bm:
                break
            rest = rest[bm.end():]
        else:
            if keep_list_on_blank and not rest.strip():
                matched += 1
                continue
            after = consume_indent(rest, indent)
            if after is None:
                break
            rest = after
        matched += 1
    return matched, rest


def list_item_indent(lm):
    """Return content column indent for a matched LIST_ITEM prefix."""
    lead, marker_ws, ws = lm.groups()
    ws_cols, _ = indent_cols(ws)
    marker_cols = len(lead) + len(marker_ws) - len(ws)
    return marker_cols + (1 if ws_cols == 0 or ws_cols >= 5 else ws_cols)


def scan(path):
    """Return (anchors, links); links are (line number, target)."""
    anchors, links, seen = set(), [], {}
    containers, fence, para = [], None, []

    def flush():
        """Check links in the buffered paragraph; code spans are blanked, newlines kept."""
        text = "".join(t for _, t in para)
        text = INLINE_CODE.sub(lambda c: re.sub(r"[^\n]", " ", c.group(0)), text)
        for m in HTML_ANCHOR.finditer(text):
            anchors.add(m.group(1).lower())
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
            rest = line if line.endswith("\n") else line + "\n"
            matched_existing = False
            if fence:
                ch, length, req_len, max_indent = fence
                matched, rest = match_containers(rest, containers[:req_len])
                if matched == req_len:
                    m = match_fence(rest, max_indent)
                    if (m and m.group(1)[0] == ch
                            and len(m.group(1)) >= length
                            and not m.group(2).strip(" \t\r")):
                        fence = None
                    continue
                # Enclosing blockquote ended, so the fence inside it ends before this line.
                fence = None
                containers = containers[:matched]
                flush()
                matched_existing = True
            if not matched_existing:
                matched, rest = match_containers(rest, containers, keep_list_on_blank=True)
                if matched < len(containers):
                    popped = containers[matched:]
                    containers = containers[:matched]
                    if any(kind == "bq" for kind, _ in popped):
                        flush()
            while True:
                bm = BQ.match(rest)
                if bm:
                    flush()
                    containers.append(("bq", 0))
                    rest = rest[bm.end():]
                    continue
                lm = LIST_ITEM.match(rest)
                if lm:
                    flush()
                    containers.append(("list", list_item_indent(lm)))
                    rest = rest[lm.end():]
                    continue
                break
            m = match_fence(rest)
            if m or not rest.strip() or HEADING.match(rest):
                flush()
            if not rest.strip():
                continue
            if m and (m.group(1)[0] == "~" or "`" not in m.group(2)):
                req_len = max(
                    (i + 1 for i, (kind, _) in enumerate(containers) if kind == "bq"),
                    default=0,
                )
                max_indent = sum(indent for _, indent in containers[req_len:]) + 3
                fence = (m.group(1)[0], len(m.group(1)), req_len, max_indent)
                continue
            h = HEADING.match(rest)
            if h:
                base = slug(h.group(1))
                n = seen.get(base, 0)
                anchor = base if n == 0 else "%s-%d" % (base, n)
                while anchor in anchors:
                    n += 1
                    anchor = "%s-%d" % (base, n)
                seen[base] = n + 1
                anchors.add(anchor)
            para.append((no, rest))
            clean = INLINE_CODE.sub("", rest)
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
