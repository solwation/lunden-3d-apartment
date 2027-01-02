#!/usr/bin/env python3
"""Claude Code hook: save unfinished work without the agent having to remember it.

Commits and pushes, as scripts/checkpoint.sh does, in the claimed checkouts this Claude
session works in: after a
tool call when about 10 minutes have passed since the last commit or save, and always when
the turn or the session ends. Register it for PostToolUse, Stop, StopFailure (a usage limit
or another API error ended the turn) and SessionEnd; INSTALL.md has the settings.

A checkout counts as claimed when its git directory has an orchestra-claim marker. It
belongs to the Claude session that creates it or first works in it; another one takes it
over by editing a file there, when the marker changes, or after 4 quiet hours.

Saved are changes to tracked files and new files written with the file tools. A file whose
name is in SECRETS is always left out, also when it is tracked or staged, and nothing is
pushed while an unpushed commit holds one. Only names are checked, never contents. Left alone: main, a detached HEAD, a deliver-*
branch, a merge, squash or rebase in progress, and an issue branch deleted on origin.

ORCHESTRA_CHECKPOINT_MINUTES sets the interval; 0 turns the hook off. The hook always exits
0: a failure is reported, never a reason to stop the work.
"""
from fnmatch import fnmatch
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

OWNER_LIMIT = 4 * 3600
NEW_MARKER = 600
NAMED, INSIDE, EDITED = range(3)  # how an event concerns a checkout
SECRETS = (".env", ".env.*", "*.pem", "*.key", "*.pfx", "*.p12", "*.kdbx", "id_rsa*",
           "id_ed25519*", ".npmrc", ".netrc", "*.publishsettings", "local.settings.json",
           "*secret*", "*credential*")
TEMPLATES = ("*.example", "*.sample", "*.template")
IN_PROGRESS = ("MERGE_HEAD", "SQUASH_MSG", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG",
               "rebase-merge", "rebase-apply")


def run(root, *args, index=None, stdin=""):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    if index:
        env["GIT_INDEX_FILE"] = str(index)
    # Text mode would translate carriage returns inside NUL-delimited paths.
    done = subprocess.run(["git", "-C", str(root), *args], env=env, capture_output=True,
                          input=stdin.encode("utf-8", "surrogateescape"))
    done.stdout = done.stdout.decode("utf-8", "surrogateescape")
    done.stderr = done.stderr.decode("utf-8", "surrogateescape")
    return done


def git(root, *args, **kwargs):
    done = run(root, *args, **kwargs)
    return done.stdout.strip() if done.returncode == 0 else None


def must(root, *args, **kwargs):
    done = run(root, *args, **kwargs)
    if done.returncode:
        raise Failed(f"git {args[0]}: {(done.stderr or done.stdout).strip()[-600:]}")
    return done.stdout


class Failed(Exception):
    """A save that did not succeed, with the reason."""


def split(output):
    return [name for name in output.split("\0") if name]


def listing(names, limit=10):
    more = f" and {len(names) - limit} more" if len(names) > limit else ""
    shown = ", ".join(sorted(names)[:limit]) + more
    return shown.encode("utf-8", "replace").decode("utf-8")


def secret(name):
    name = name.rsplit("/", 1)[-1].lower()
    return any(fnmatch(name, p) for p in SECRETS) and not any(fnmatch(name, p) for p in TEMPLATES)


def checkout_of(path):
    """The checkout that holds path, or None."""
    path = Path(os.path.abspath(path))
    return next((p for p in (path, *path.parents) if (p / ".git").exists()), None)


def git_dir(root):
    dot = root / ".git"
    if dot.is_dir():
        return dot
    return (root / dot.read_text(encoding="utf-8").partition("gitdir:")[2].strip()).resolve()


class Checkout:
    def __init__(self, root):
        self.root, self.dir = root, git_dir(root)
        marker = self.dir / "orchestra-claim"
        self.claim = marker.read_text(encoding="utf-8") if marker.is_file() else ""
        fields = dict(line.split("=", 1) for line in self.claim.splitlines() if "=" in line)
        self.session = fields.get("session", "").strip()
        self.number = fields.get("issue", "").rpartition("#")[2].strip()
        self.branch = fields.get("branch", "").strip() or f"orkester/issue-{self.number}"
        self.state_file = self.dir / "orchestra-hook.json"
        self.files = self.dir / "orchestra-hook-files.jsonl"
        self.lock = self.dir / "orchestra-hook.lock"

    def load(self):
        try:
            state = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
        return state if state.get("claim") == self.claim else {"claim": self.claim}

    def store(self, state):
        new = self.state_file.with_suffix(f".{os.getpid()}")
        new.write_text(json.dumps(state), encoding="utf-8")
        os.replace(new, self.state_file)

    def acquire(self, wait):
        """One hook at a time per checkout: parallel tool calls each start one.

        The system releases the lock when the process ends, also when it is killed."""
        handle, deadline = open(self.lock, "a+b"), time.time() + wait
        while True:
            try:
                if fcntl:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                else:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                return handle
            except OSError:
                if time.time() >= deadline:
                    handle.close()
                    return None
                time.sleep(0.2)

    def written_files(self):
        """New files from the file tools that Git neither tracks nor ignores."""
        if not self.files.is_file():
            return []
        names = set()
        for line in self.files.read_text(encoding="utf-8").splitlines():
            claim, name = json.loads(line)
            if claim == self.claim:
                names.add(name)
        if not names:
            return []
        # Even literal Git pathspecs match children of a replacement directory.
        others = split(must(self.root, "ls-files", "-z", "--others", "--exclude-standard"))
        return [name for name in others if name in names]

    def prepare(self, index):
        """Put what to save in a copy of the index. Return the changed paths and those left out."""
        # Git rechecks same-size edits as new as the index. A fresh timestamp
        # on the copy would make those edits look older and safe to skip.
        shutil.copy2(self.dir / "index", index)
        paths = ("--pathspec-from-file=-", "--pathspec-file-nul")
        must(self.root, "add", "-u", ":/", index=index)
        new = [name for name in self.written_files() if not secret(name)]
        if new:
            must(self.root, "--literal-pathspecs", "add", *paths, index=index, stdin="\0".join(new))
        diff = ("diff", "--cached", "--name-only", "-z", "--no-renames")
        # a deletion publishes nothing
        left = [n for n in split(must(self.root, *diff, "--diff-filter=d", index=index)) if secret(n)]
        if left:
            must(self.root, "--literal-pathspecs", "reset", "-q", *paths, index=index,
                 stdin="\0".join(left))
        return split(must(self.root, *diff, index=index)), left

    def unpushed_secrets(self, commit):
        """Say which commits a push would publish too much with, or None."""
        # -c: of a merge, only what it adds itself; what it brings in is in other commits
        held = {n for n in split(must(
            self.root, "log", "-c", "--format=", "--name-only", "-z", "--no-renames",
            "--diff-filter=d", commit, "--not", "--remotes=origin")) if secret(n)}
        return held and (f"Not saved: unpushed commits contain {listing(held)}, and the names look "
                         "like secrets. Run checkpoint.sh if they are safe to publish; otherwise "
                         "take them out of those commits first.") or None

    def save(self, state):
        """Return (problem, text); text is None when there is nothing to tell."""
        index = self.dir / "orchestra-hook-index"
        try:
            return self.save_with(index, state)
        except Failed as error:
            return True, f"Automatic save failed: {error}"
        finally:
            index.unlink(missing_ok=True)

    def save_with(self, index, state):
        root, branch = self.root, self.branch
        current = git(root, "symbolic-ref", "-q", "--short", "HEAD")
        if (not current or current in ("main", "master") or current.startswith("deliver-")
                or any((self.dir / n).exists() for n in IN_PROGRESS)
                or must(root, "ls-files", "-u")):
            return False, None
        changed, left = self.prepare(index)
        remote = f"refs/remotes/origin/{branch}"
        known = git(root, "rev-parse", "-q", "--verify", remote)
        if not changed and any(
                git(root, "merge-base", "--is-ancestor", "HEAD", ref) is not None
                for ref in (remote, "refs/remotes/origin/HEAD", "refs/remotes/origin/main",
                            "refs/remotes/origin/master")):
            if left:
                return True, (f"Not saved: {listing(left)}, because the names look like secrets. "
                              "checkpoint.sh publishes them if that is safe.")
            return False, None
        held = self.unpushed_secrets("HEAD")
        if held:
            return True, held

        listed = git(root, "ls-remote", "--heads", "origin", f"refs/heads/{branch}")
        if listed is None:
            return True, f"Not saved to {branch}: origin does not answer. The changes are only here."
        if not listed and (known or state.get("pushed") == branch):
            return True, (f"Not saved: {branch} has been deleted on origin, probably because "
                          f"issue {self.number} is closed. If it is open, run checkpoint.sh yourself.")
        if listed:
            git(root, "fetch", "-q", "--no-write-fetch-head", "origin",
                f"+refs/heads/{branch}:{remote}")
            if git(root, "merge-base", "--is-ancestor", remote, "HEAD") is None:
                who = git(root, "log", "-1", "--format=%(trailers:key=Orchestra-Session,"
                          "valueonly,separator=%x2C)", remote)
                if who == self.session:
                    return True, (f"Not saved: {branch} has commits from this session that "
                                  f"{current} lacks. Merge them, or name a delivery branch "
                                  f"deliver-{self.number}.")
                return True, (f"STOP: {who or 'somebody else'} has continued on {branch}. Reread "
                              f"the claim on issue {self.number} before you change anything more. "
                              "If it is no longer yours, follow 'The returning owner' in "
                              "COORDINATION.md.")

        if changed:
            must(root, "commit", "-q", "-F", "-", index=index, stdin=(
                f"WIP #{self.number}: saved automatically, possibly in the middle of a step\n\n"
                f"Orchestra-Session: {self.session}\nOrchestra-Save: automatic\n"))
            # the agent's own index follows for these files only; the ones left out stay staged
            for wait in (0.1, 0.3, 1, 3, 0):  # another command can hold the index for a moment
                done = run(root, "--literal-pathspecs", "reset", "-q", "--pathspec-from-file=-",
                           "--pathspec-file-nul", stdin="\0".join(changed))
                if done.returncode == 0:
                    break
                time.sleep(wait)
            else:
                raise Failed("the commit is made, but the index is locked. Run: git reset -q")
        # exactly the commit that is checked, whatever a commit hook or another command did
        commit = must(root, "rev-parse", "HEAD").strip()
        held = self.unpushed_secrets(commit)
        if held:
            return True, held
        must(root, "push", "-q", "origin", f"{commit}:refs/heads/{branch}")
        state["pushed"] = branch
        left += split(must(root, "ls-files", "-z", "--others", "--exclude-standard"))
        text = (f"Saved automatically to {branch}. Say what is done and what comes next with "
                "checkpoint.sh -m at your next step.")
        if left:
            text += (f" NOT saved: {listing(left)}. They are new files or have names that look "
                     "like secrets. Save them with checkpoint.sh, which wants new files named, if "
                     "they belong to the work and are safe to publish.")
        return False, text


def relevant(event, project):
    """Map each checkout this event concerns to NAMED, INSIDE or EDITED."""
    cwd = Path(event.get("cwd") or project)
    tool = event.get("tool_input") or {}
    found, listed = {}, []
    for start in (project, cwd):
        for line in (git(start, "worktree", "list", "--porcelain") or "").splitlines():
            if line.startswith("worktree ") and Path(line[9:]) not in listed:
                listed.append(Path(line[9:]))
    if event.get("hook_event_name") != "PostToolUse":
        return {root: NAMED for root in listed if root.is_dir()}
    command = str(tool.get("command") or "")
    for root in listed:
        names = {str(root), root.as_posix()}
        for base in (project, cwd):
            if base in root.parents:
                names.add(root.relative_to(base).as_posix())
        # a whole path: workingtree/issue-5 is not in "cd workingtree/issue-57"
        if any(part.rstrip("/") == n or part.startswith(n + "/") for n in names
               for part in command.replace("=", " ").replace(";", " ").replace('"', " ")
               .replace("'", " ").replace(")", " ").split()):
            found[root] = NAMED
    here = checkout_of(cwd)
    if here:
        found[here] = INSIDE
    edited = tool.get("file_path") or tool.get("notebook_path")
    if edited and checkout_of(cwd / edited):
        found[checkout_of(cwd / edited)] = EDITED
    return found


def handle(event, minutes):
    now, name = time.time(), event.get("hook_event_name")
    me = event.get("session_id") or ""
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()
    tell, warn = [], []
    for root, how in relevant(event, project).items():
        try:
            box = Checkout(root)
        except OSError:
            continue
        if not box.number.isdigit() or not box.session:
            continue
        if how == EDITED and event.get("tool_name") == "Write":
            path = os.path.realpath(Path(event.get("cwd") or project, event["tool_input"]["file_path"]))
            with open(box.files, "a", encoding="utf-8", newline="\n") as out:
                relative = Path(path).relative_to(os.path.realpath(root)).as_posix()
                out.write(json.dumps([box.claim, relative]) + "\n")
        lock = box.acquire(0 if name == "PostToolUse" else 10)
        if not lock:
            continue
        with lock:
            state = box.load()
            if name == "PostToolUse":
                if state.get("owner") != me:
                    if state.get("owner") and how != EDITED and now - state["seen"] < OWNER_LIMIT:
                        continue
                    # a command that only names the checkout can be reading another agent's
                    # work, unless it has just created the marker
                    marked = (box.dir / "orchestra-claim").stat().st_mtime
                    if how == NAMED and now - marked > NEW_MARKER:
                        continue
                    state.update(owner=me, tried=now)
                state["seen"] = now
            elif state.get("owner") != me:
                continue
            text = state.pop("pending", None) if name == "PostToolUse" else None
            if text:
                tell.append(text)
            due = name != "PostToolUse"
            if not due and now - state["tried"] >= minutes * 60:
                made = git(root, "log", "-1", "--format=%ct")
                due = not made or now - int(made) >= minutes * 60
            if due:
                state["tried"] = now
                problem, text = box.save(state)
                if text:
                    text = f"[{root.name}] {text}"
                repeated = problem and text == state.get("problem")
                state["problem"] = text if problem else None
                if text and not repeated:
                    if name == "PostToolUse":
                        tell.append(text)
                    else:  # the agent hears it after its next tool call
                        state["pending"] = text
                        if problem:
                            warn.append(text)
            box.store(state)
    if tell:
        return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": "\n".join(tell)}}
    return {"systemMessage": "\n".join(warn)} if warn else None


def main():
    try:
        minutes = float(os.environ.get("ORCHESTRA_CHECKPOINT_MINUTES") or 10)
        event = json.loads(sys.stdin.buffer.read())
        answer = handle(event, minutes) if minutes > 0 else None
    except Exception as error:  # a broken hook must not disturb the work
        answer = {"systemMessage": f"checkpoint-hook.py failed: {type(error).__name__}: {error}"}
    if answer:
        print(json.dumps(answer))


if __name__ == "__main__":
    main()
