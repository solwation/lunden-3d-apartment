"""#3334: builder signatures that hash only the parts of a shared module an asset's own scripts use.

A builder of a committed asset used to hash the whole of every shared module it imports (player_parts.py,
build_network.py, say_hud.py …), so any change to such a module made the committed asset stale although its graph was
unchanged. `signature(own, shared)` hashes the builder's own files whole and, of each shared module, only the top-level
definitions the hashed text names (`import m as a` + `a.name`, `from m import name`), closed over the module's own
top-level names. A shared module whose module object is used other than as `a.name` (passed on, `getattr`, `import *`)
is hashed whole, so an unrecognised use never makes the signature narrower than before.

The definitions of a shared module that a hashed part names become hashed text too, so a used function in one shared
module that calls another shared module brings the used part of that one in (when it is listed in `shared`).

`matches(path, have, want)` also accepts a committed stamp recorded in stamp-aliases.json: a stamp made by the old
whole-module formula from exactly the committed scripts, so switching a builder to this signature does not make its
committed asset stale. The entry pairs the asset's committed stamp with the new signature; it stops matching (and can be
removed) as soon as the asset's scripts or used parts change. Pure Python (no `unreal`) so it is tested offline, and it
is in no builder's signature itself.
"""
import ast
import hashlib
import json
from pathlib import Path

ALIASES = Path(__file__).with_name("stamp-aliases.json")


def _text(path):
    return Path(path).read_bytes().replace(b"\r\n", b"\n").decode("utf-8")


def _bound(node):
    """Names a top-level statement binds (defs, classes, assignments, imports; inside if/try/with/for too)."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {node.name}
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return {(a.asname or a.name).split(".")[0] for a in node.names}
    names = set()
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
            continue
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            names |= {(a.asname or a.name).split(".")[0] for a in n.names}
            continue
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names.add(n.id)
        stack.extend(ast.iter_child_nodes(n))
    return names


def _referenced(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def used_names(text, module):
    """Names of `module` that the source `text` uses, or None when it uses the module object as a whole."""
    tree = ast.parse(text)
    aliases, names = set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            aliases |= {a.asname or a.name for a in n.names if a.name == module}
        elif isinstance(n, ast.ImportFrom) and n.module == module and not n.level:
            for a in n.names:
                if a.name == "*":
                    return None
                names.add(a.name)
    if not aliases:
        return names
    attribute_values = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in aliases:
            names.add(n.attr)
            attribute_values.add(id(n.value))
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and n.id in aliases and id(n) not in attribute_values and isinstance(n.ctx, ast.Load):
            return None  # the module object itself is passed on: hash it whole
    return names


def parts(path, names):
    """The source of the top-level statements of `path` that define `names`, closed over the module's own names, in file
    order (None names = the whole file)."""
    text = _text(path)
    if names is None:
        return text
    statements = ast.parse(text).body
    bound = [_bound(s) for s in statements]
    wanted, chosen = set(names), set()
    while True:
        new = {i for i, b in enumerate(bound) if i not in chosen and b & wanted}
        if not new:
            break
        chosen |= new
        for i in new:
            wanted |= _referenced(statements[i])
    return "\n".join(ast.get_source_segment(text, statements[i]) for i in sorted(chosen))


def signature(own, shared=(), extra=b""):
    """sha256 of the builder's own files (whole), the used parts of each shared module and `extra` (bytes)."""
    texts = [_text(p) for p in own]
    for path in shared:  # in order; a later module also sees the parts taken from the earlier ones
        module = Path(path).stem
        names, whole = set(), False
        for text in texts:
            used = used_names(text, module)
            if used is None:
                whole = True
                break
            names |= used
        texts.append(f"# {module}\n" + parts(path, None if whole else names))
    return hashlib.sha256("\n".join(texts).encode("utf-8") + extra).hexdigest()


def function_signature(path, names, shared=(), extra=b""):
    """sha256 of only the named top-level definitions of the builder `path` (closed over its own names), the parts of
    `shared` they use and `extra`: for an asset made by a few functions of a larger builder (the saber's sounds)."""
    text = f"# {Path(path).stem}\n" + parts(path, set(names))
    texts = [text]
    for p in shared:
        used = used_names(text, Path(p).stem)
        texts.append(f"# {Path(p).stem}\n" + parts(p, used))
        text = "\n".join(texts)
    return hashlib.sha256("\n".join(texts).encode("utf-8") + extra).hexdigest()


def aliases():
    return json.loads(ALIASES.read_text(encoding="utf-8")) if ALIASES.is_file() else {}


def matches(path, have, want):
    """True when the asset at `path` stamped `have` is current for the signature `want`: the same, or a recorded alias
    (the stamp the old whole-module formula gave the same committed scripts)."""
    if have == want:
        return True
    entry = aliases().get(path)
    return bool(have) and entry == {"stamp": have, "signature": want}
