#!/usr/bin/env python3
"""#3467: check changed Unreal builder scripts on a computer without Unreal.

    python3 tools/unreal-engine/check-without-editor.py [--base origin/main] [--type Name=float3 ...] [file.py|file.hlsl ...]

Without files it takes the .py and .hlsl files under tools/unreal-engine that differ from --base. Per file:
  - Python: the syntax, and every engine name (u.X, unreal.X, enum members, "Class:Function" calls, set_editor_property keys,
    set_/get_ methods)
    that no builder at --base uses. Such a name may be right, but no build has proved it: look it up in Epic's Python
    API and name it on the follow-up line. A typo shows up here instead of in a Windows build.
  - HLSL (changed Custom node strings in module constants, what a module's *hlsl() functions without arguments return,
    and .hlsl files): compiled by glslangValidator when it is
    installed (apt-get install glslang-tools). A Custom node's inputs are found from the undeclared names and their
    types guessed from the swizzles; give --type when the guess is wrong. Nodes that use Unreal's own functions, and
    texts that need a struct from another constant, are skipped.
Exit 1 on a syntax error or HLSL that no input types compile; unproved names are listed, not failed.
It does not replace a build: graph wiring, pin names and the picture still need Windows.
"""
import argparse
import ast
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AREA = "tools/unreal-engine"
CALL = re.compile(r"^[A-Z]\w+:[A-Za-z]\w+$")
# a local of a struct that another constant declares (`WebClouds clouds;`): this text is only a part of its node
PART = re.compile(r"^\s*(?!return\b)[A-Z]\w+ \w+;", re.M)
ENGINE = re.compile(r"\b(View|Parameters|ResolvedView|Material\w+|Texture2DSample\w*|\w+Sampler|SceneTextureLookup|GetPrimitiveData|LWC\w+|DERIV_\w+|SvPosition\w*)\b")


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout


def engine_names(tree):
    """(line, name) of everything a script asks the engine for by name."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            parts, at = [], node
            while isinstance(at, ast.Attribute):
                parts.append(at.attr)
                at = at.value
            if isinstance(at, ast.Name) and at.id in ("u", "unreal"):
                yield node.lineno, ".".join(reversed(parts))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and CALL.match(node.value):
            yield node.lineno, node.value
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "set_editor_property" and node.args \
                and isinstance(node.args[0], ast.Constant):
            yield node.lineno, f"property {node.args[0].value}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr.startswith(("set_", "get_")):
            yield node.lineno, f"method .{node.func.attr}()"  # #3466: a setter marked BlueprintSetter exists only as a property


def names_at(base):
    known = set()
    listing = git("grep", "-l", "-E", r"import unreal|\bu\.", base, "--", f"{AREA}/*.py").split()
    blobs = subprocess.run(["git", "-C", str(ROOT), "cat-file", "--batch"], input="\n".join(listing) + "\n", capture_output=True, text=True, check=True)
    data, at = blobs.stdout.encode(), 0
    while at < len(data):
        end = data.index(b"\n", at)
        size = int(data[at:end].split()[-1])
        try:
            known.update(name for _, name in engine_names(ast.parse(data[end + 1:end + 1 + size])))
        except SyntaxError:
            pass
        at = end + 1 + size + 1
    return known


def text_of(node, known):
    """A string constant's text, following %, + and names of earlier constants where they can be worked out."""
    try:
        return eval(compile(ast.Expression(node), "constant", "eval"), {"__builtins__": {}}, dict(known))
    except Exception:
        return None


def snippets(tree):
    known = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            value = text_of(node.value, known)
            if value is not None:
                known[node.targets[0].id] = value
                if isinstance(value, str) and "return" in value and ";" in value and "=>" not in value and "\nimport " not in value:  # (=>: a test's JavaScript)
                    yield node.lineno, node.targets[0].id, value


BUILT = '''
import importlib, inspect, json, sys
from unittest.mock import MagicMock
sys.path.insert(0, sys.argv[1]); sys.modules["unreal"] = MagicMock()
module, found = importlib.import_module(sys.argv[2]), []
for name, make in inspect.getmembers(module, inspect.isfunction):
    if name.endswith("hlsl") and make.__module__ == sys.argv[2] and not inspect.signature(make).parameters:
        text = make()
        if isinstance(text, str) and "return" in text:
            found.append((make.__code__.co_firstlineno, name, text))
print("\\n" + json.dumps(found))
'''


def built(file, tree):
    """(line, name, code) of the node code that functions put together, with a stand-in for the engine; or why not."""
    if not any(isinstance(n, ast.FunctionDef) and n.name.endswith("hlsl") and not n.args.args for n in tree.body):
        return [], None
    run = subprocess.run([sys.executable, "-c", BUILT, str(file.parent), file.stem], capture_output=True, text=True)
    if run.returncode:
        return [], (run.stderr.strip().splitlines() or ["no reason given"])[-1]
    return [tuple(c) for c in json.loads(run.stdout.splitlines()[-1])], None


def compiles(tool, source):
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "node.hlsl"
        file.write_text(source, encoding="utf-8")
        run = subprocess.run([tool, "-D", "-S", "frag", "-e", "main", "-V", "-o", str(Path(folder) / "out.spv"), str(file)], capture_output=True, text=True)
    return run.returncode == 0, run.stdout


def check_hlsl(tool, code, given):
    """'ok', 'skipped' or the compiler's message."""
    if ENGINE.search(code) or PART.search(code) or "struct " in code or "#include" in code:
        return "skipped"
    inputs = {}

    def direction(name):
        return re.search(rf"\b(normalize|cross|reflect)\((dd[xy]\()?{name}\b(?!\.)", code)

    def attempt(types, result):
        head = "".join(f"static {t} {n};\n" for n, t in types.items())
        return compiles(tool, f"{head}{result} node() {{\n{code}\n}}\nfloat4 main() : SV_Target {{ node(); return 0; }}\n")

    for _ in range(40):  # name the inputs: a type error would hide the next unknown name, so take types that fit nearly anything
        for result in ("float4", "float3", "float2", "float"):  # an early return of another width hides them too
            message = attempt({**inputs, **given}, result)[1]
            name = re.search(r"'(\w+)' : unknown variable", message)
            if name:
                break
        if not name or name[1] in inputs:
            break
        inputs[name[1]] = "float3" if direction(name[1]) else "float4" if re.search(rf"\b{name[1]}\.", code) else "float"
    free = [n for n in inputs if n not in given]
    guesses = []
    for n in free:  # the swizzles used tell the width; a bare name is most often a scalar or a colour
        used = "".join(re.findall(rf"\b{n}\.([xyzwrgba]+)\b", code))
        guesses.append(("float3",) if direction(n) else ("float4",) if set(used) & set("wa") else ("float3",) if set(used) & set("zb") else ("float2", "float3") if used else ("float", "float3", "float2"))
    results = ("float3", "float", "float4", "float2")
    tries = [(c, r) for c in itertools.islice(itertools.product(*guesses), 128) for r in results]
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for i in range(0, len(tries), 32):
            if any(ok for ok, _ in pool.map(lambda t: attempt({**dict(zip(free, t[0])), **given}, t[1]), tries[i:i + 32])):
                return "ok"
    return attempt({**dict(zip(free, (g[0] for g in guesses))), **given}, "float3")[1] or message


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("files", nargs="*")
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--type", action="append", default=[], metavar="NAME=TYPE")
    parser.add_argument("--all", action="store_true", help="compile the unchanged Custom nodes too")
    opt = parser.parse_args()
    files = [Path(f).resolve() for f in opt.files]
    if not files:
        changed = git("diff", "--name-only", "--diff-filter=d", opt.base, "--", AREA) + git("ls-files", "-o", "--exclude-standard", "--", AREA)
        files = [ROOT / f for f in sorted(set(changed.split("\n"))) if f.endswith((".py", ".hlsl"))]
    given = dict(t.split("=", 1) for t in opt.type)
    tool = shutil.which("glslangValidator") or shutil.which("glslang")
    known = names_at(opt.base) if any(f.suffix == ".py" for f in files) else set()
    failed = False
    for file in files:
        text = file.read_text(encoding="utf-8")
        notes, codes = [], [(1, file.name, text)] if file.suffix == ".hlsl" else []
        if file.suffix == ".py":
            try:
                tree = ast.parse(text)
            except SyntaxError as e:
                print(f"FAIL {file.name}:{e.lineno} {e.msg}")
                failed = True
                continue
            old = set()
            if file.is_relative_to(ROOT) and not opt.all:
                before = subprocess.run(["git", "-C", str(ROOT), "show", f"{opt.base}:{file.relative_to(ROOT).as_posix()}"], capture_output=True, text=True)
                old = {code for _, _, code in snippets(ast.parse(before.stdout))} if before.returncode == 0 else set()
            codes = [c for c in snippets(tree) if c[2] not in old]
            made, why = built(file, tree)
            codes += made
            if why:
                notes.append(f"  the *hlsl() functions did not run here: {why}")
            seen = set()
            for line, name in sorted(engine_names(tree)):
                if name not in known and name not in seen:
                    seen.add(name)
                    notes.append(f"  unproved engine name, line {line}: {name}")
        counts = {"ok": 0, "skipped": 0}
        for line, name, code in codes:
            result = check_hlsl(tool, code, given) if tool else "skipped"
            if result in counts:
                counts[result] += 1
            else:
                failed = True
                notes.append(f"  HLSL {name}, line {line}: " + " | ".join(m for m in result.splitlines() if "ERROR" in m)[:400] + " (wrong input types? use --type)")
        print(f"{file.relative_to(ROOT) if file.is_relative_to(ROOT) else file}: HLSL {counts['ok']} ok, {counts['skipped']} skipped" + ("" if tool else " (no glslangValidator)"))
        print("\n".join(notes), end="\n" if notes else "")
    print("FAIL" if failed else f"OK: {len(files)} files; nothing here has been built in Unreal")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
