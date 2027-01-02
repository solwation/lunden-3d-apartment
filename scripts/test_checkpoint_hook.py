"""Regression checks for scripts/checkpoint-hook.py in disposable repositories."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import unittest

from test_check_release import ENV
import test_checkpoint

HOOK = Path(__file__).with_name("checkpoint-hook.py")
CHECKPOINT = Path(__file__).with_name("checkpoint.sh")
BRANCH = test_checkpoint.BRANCH
DATED = dict(ENV, GIT_COMMITTER_DATE="2020-01-01T00:00:00Z")


@unittest.skipUnless(shutil.which("sh") and shutil.which("git"), "needs sh and git")
class HookTests(unittest.TestCase):
    setUp = test_checkpoint.CheckpointTests.setUp
    git = test_checkpoint.CheckpointTests.git
    worktree = test_checkpoint.CheckpointTests.worktree
    remote = test_checkpoint.CheckpointTests.remote

    def hook(self, name="PostToolUse", tool="Bash", session="claude-1", cwd=None, minutes="10",
             **tool_input):
        event = {"hook_event_name": name, "session_id": session, "cwd": str(cwd or self.work)}
        if name == "PostToolUse":
            event.update(tool_name=tool, tool_input=tool_input)
        done = subprocess.run(
            [sys.executable, "-B", str(HOOK)], input=json.dumps(event), capture_output=True,
            text=True, cwd=self.tmp, env=dict(ENV, CLAUDE_PROJECT_DIR=str(self.main),
                                             ORCHESTRA_CHECKPOINT_MINUTES=minutes))
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        answer = json.loads(done.stdout) if done.stdout else {}
        self.assertNotIn("checkpoint-hook.py failed", answer.get("systemMessage", ""))
        return answer.get("systemMessage") or answer.get(
            "hookSpecificOutput", {}).get("additionalContext", "")

    def write(self, name, text="new\n", **kwargs):
        path = (kwargs.get("cwd") or self.work) / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        return self.hook(tool="Write", file_path=str(path), **kwargs)

    def state(self, cwd=None, **changes):
        path = Path(self.git("rev-parse", "--absolute-git-dir", cwd=cwd)) / "orchestra-hook.json"
        state = json.loads(path.read_text())
        state.update(changes)
        path.write_text(json.dumps(state))
        return state

    def tip(self, branch=BRANCH):
        return self.remote("for-each-ref", "--format=%(objectname)", f"refs/heads/{branch}")

    def test_saves_when_the_interval_has_passed(self):
        self.assertEqual(self.write("new.txt"), "")
        self.assertEqual(self.tip(), "")  # not due yet
        self.state(tried=0)
        self.assertEqual(self.hook(), "")
        self.assertEqual(self.tip(), "")  # the base commit is only seconds old
        self.git("commit", "-q", "--allow-empty", "-m", "x")
        self.git("reset", "-q", "--soft", "HEAD~1")
        subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "old"], cwd=self.work,
                       env=DATED, check=True)
        self.state(tried=0)
        (self.work / "made-by-command.txt").write_text("x\n")
        text = self.hook()
        self.assertIn(f"Saved automatically to {BRANCH}", text)
        self.assertIn("NOT saved: made-by-command.txt", text)
        self.assertIn("new.txt", self.remote("ls-tree", "--name-only", BRANCH).split())
        self.assertIn("Orchestra-Session: first\nOrchestra-Save: automatic",
                      self.remote("log", "-1", "--format=%B", BRANCH))

    def test_same_size_edit_with_the_index_timestamp(self):
        # Simulate a filesystem where the index and successive edits share a tick.
        self.git("config", "core.trustctime", "false")
        path = self.work / "file.txt"
        index = Path(self.git("rev-parse", "--absolute-git-dir")) / "index"
        tick = int(time.time()) - 10
        path.write_text("first\n")
        os.utime(path, (tick, tick))
        self.git("add", "file.txt")
        self.git("commit", "-qm", "first")
        self.hook()
        for version in ("other", "third"):
            os.utime(index, (tick, tick))
            path.write_text(version + "\n")
            os.utime(path, (tick, tick))
            self.hook("Stop")
            self.assertEqual(self.remote("show", f"{BRANCH}:file.txt"), version)

    def test_every_end_of_a_turn_saves_and_the_agent_hears_it_later(self):
        for number, name in enumerate(("Stop", "StopFailure", "SessionEnd")):
            with self.subTest(name):
                self.hook(tool="Edit", file_path=str(self.work / "file.txt"))
                (self.work / "file.txt").write_text(f"edit {number}\n")
                # the turn ends in the main checkout, not in the issue's own
                self.assertEqual(self.hook(name, cwd=self.main), "")
                self.assertEqual(self.remote("show", f"{BRANCH}:file.txt"), f"edit {number}")
                self.assertIn("Saved automatically", self.hook())
                self.assertEqual(self.hook(), "")
        tip = self.tip()
        self.hook("Stop")
        self.assertEqual(self.tip(), tip)

    def test_a_later_description_reaches_the_branch(self):
        self.hook()
        (self.work / "file.txt").write_text("edited\n")
        self.hook("Stop")
        for _ in range(2):  # the second time there is nothing left to describe
            subprocess.run(["sh", str(CHECKPOINT), "-m", "parser done; next: tests"],
                           cwd=self.work, env=ENV, check=True, capture_output=True)
        self.assertEqual(self.remote("log", "-2", "--format=%s", BRANCH).splitlines(), [
            "WIP #57: parser done; next: tests",
            "WIP #57: saved automatically, possibly in the middle of a step"])

    def test_written_path_is_not_a_directory_pattern(self):
        self.write("notes")
        notes = self.work / "notes"
        notes.unlink()
        notes.mkdir()
        (notes / "local.txt").write_text("unrelated")
        self.write("ok.txt")
        self.hook("Stop")
        self.assertEqual(self.remote("ls-tree", "--name-only", BRANCH, "notes", "ok.txt"), "ok.txt")

    def test_written_paths_belong_to_one_claim(self):
        self.write("previous.txt")
        marker = Path(self.git("rev-parse", "--absolute-git-dir")) / "orchestra-claim"
        marker.write_text("issue=owner/repo#58\nsession=second\n")
        self.write("current.txt", session="claude-2")
        self.hook("Stop", session="claude-2")
        self.assertEqual(self.remote("ls-tree", "--name-only", "orkester/issue-58",
                                     "previous.txt", "current.txt"), "current.txt")

    @unittest.skipIf(os.name == "nt", "Windows forbids newlines in filenames")
    def test_multiline_name_is_one_path(self):
        (self.work / "local.txt").write_text("unrelated")
        self.write("notes\r\nlocal.txt")
        self.hook("Stop")
        self.assertEqual(self.remote("show", f"{BRANCH}:notes\r\nlocal.txt"), "new")
        self.assertEqual(self.remote("ls-tree", "--name-only", BRANCH, "local.txt"), "")

    def test_secrets_and_ignored_files_are_never_saved(self):
        (self.work / ".gitignore").write_text("*.log\n")
        for name in (".gitignore", ".env", "sub/local.settings.json", "run.log", ".env.example"):
            self.write(name, (self.work / name).read_text() if name == ".gitignore" else "x\n")
        self.hook("Stop")
        self.assertEqual(self.remote("ls-tree", "-r", "--name-only", BRANCH).splitlines(),
                         [".env.example", ".gitignore", "file.txt", "sub/other.txt"])
        self.assertIn("NOT saved: .env, sub/local.settings.json", self.hook())
        tip = self.tip()
        self.git("add", ".env")
        self.assertIn("Not saved: .env", self.hook("Stop"))
        self.assertEqual((self.tip(), self.git("diff", "--cached", "--name-only")), (tip, ".env"))

    def tracked_secrets(self, *names):
        """Commit harmless placeholders under excluded names on main, and start from there."""
        for name in names:
            (self.main / name).write_text("placeholder\n")
        self.git("add", "-f", *names, cwd=self.main)
        self.git("commit", "-q", "-m", "placeholders", cwd=self.main)
        self.git("push", "-q", "origin", "main", cwd=self.main)
        self.git("reset", "-q", "--hard", "origin/main")

    def test_changes_to_tracked_secrets_are_left_out_and_the_rest_is_saved(self):
        self.tracked_secrets(".env", "app.pem", ".env.example")
        self.hook()
        (self.work / ".env").write_text("unstaged\n")
        (self.work / "app.pem").write_text("staged\n")
        self.git("add", "app.pem")
        self.git("mv", "sub/other.txt", "secret-å.txt")  # an ordinary file gets such a name
        (self.work / "new.key").write_text("staged\n")
        self.git("add", "new.key")
        (self.work / "file.txt").write_text("edited\n")
        (self.work / ".env.example").write_text("edited\n")
        self.hook("Stop")
        self.assertEqual(self.remote("diff", "--name-status", "main", BRANCH).splitlines(),
                         ["M\t.env.example", "M\tfile.txt", "D\tsub/other.txt"])
        self.assertIn("NOT saved: .env, app.pem, new.key, secret-å.txt", self.hook())
        # the local work is as it was: changed or staged, nothing lost
        self.assertEqual(self.git("-c", "core.quotePath=false", "status", "--porcelain").split("\n"),
                         ["M .env", "M  app.pem", "A  new.key", "A  secret-å.txt"])
        self.assertEqual((self.work / ".env").read_text(), "unstaged\n")
        tip = self.tip()
        self.assertIn("Not saved: .env", self.hook("Stop"))  # nothing else is left to save
        self.assertEqual(self.hook("Stop"), "")  # said once
        self.assertEqual(self.tip(), tip)

    def test_unpushed_commits_with_secrets_stop_the_push(self):
        self.hook()
        (self.work / "app.pem").write_text("placeholder\n")
        self.git("add", "app.pem")
        self.git("commit", "-q", "-m", "By hand")
        self.git("rm", "-q", "app.pem")
        self.git("commit", "-q", "-m", "Removed again, but still in the history")
        (self.work / "file.txt").write_text("edited\n")
        head = self.git("rev-parse", "HEAD")
        self.assertIn("unpushed commits contain app.pem", self.hook("Stop"))
        self.assertEqual((self.tip(), self.git("rev-parse", "HEAD")), ("", head))
        self.assertEqual(self.git("status", "--porcelain"), "M file.txt")
        # a deliberate checkpoint publishes it, and the automatic saves go on from there
        subprocess.run(["sh", str(CHECKPOINT)], cwd=self.work, env=ENV, check=True,
                       capture_output=True)
        (self.work / "file.txt").write_text("again\n")
        self.assertEqual(self.hook("Stop"), "")
        self.assertEqual(self.remote("show", f"{BRANCH}:file.txt"), "again")

    def test_merges(self):
        self.tracked_secrets(".env")
        self.hook()
        (self.work / "file.txt").write_text("edited\n")
        self.git("commit", "-q", "-am", "Work")
        # main changes the placeholder; merging that publishes nothing new
        (self.main / ".env").write_text("changed on main\n")
        self.git("commit", "-q", "-am", "On main", cwd=self.main)
        self.git("push", "-q", "origin", "main", cwd=self.main)
        self.git("merge", "-q", "--no-edit", "origin/main")
        self.assertEqual(self.hook("Stop"), "")
        tip = self.tip()
        self.assertEqual(tip, self.git("rev-parse", "HEAD"))
        # a merge that itself adds such a file does
        self.git("switch", "-q", "-c", "side", "HEAD~1")
        self.git("commit", "-q", "--allow-empty", "-m", "Side")
        self.git("switch", "-q", "work")
        self.git("merge", "-q", "--no-ff", "--no-commit", "side")
        (self.work / "app.pem").write_text("placeholder\n")
        self.git("add", "app.pem")
        self.git("commit", "-q", "-m", "Merge with more")
        self.assertIn("unpushed commits contain app.pem", self.hook("Stop"))
        self.assertEqual(self.tip(), tip)

    def test_a_commit_hook_cannot_add_a_secret_to_the_push(self):
        self.hook()
        (self.work / "file.txt").write_text("edited\n")
        add = self.main / ".git" / "hooks" / "pre-commit"
        add.parent.mkdir(exist_ok=True)
        add.write_text("#!/bin/sh\necho placeholder > app.pem; git add app.pem\n")
        add.chmod(0o755)
        self.assertIn("unpushed commits contain app.pem", self.hook("Stop"))
        self.assertEqual(self.tip(), "")

    def test_a_refused_commit_leaves_the_index_alone(self):
        self.hook()
        (self.work / "file.txt").write_text("edited\n")
        refuse = self.main / ".git" / "hooks" / "pre-commit"
        refuse.parent.mkdir(exist_ok=True)
        refuse.write_text("#!/bin/sh\necho lint failed >&2; exit 1\n")
        refuse.chmod(0o755)
        self.assertIn("lint failed", self.hook("Stop"))
        self.assertEqual(self.git("diff", "--name-only"), "file.txt")
        self.assertEqual(self.tip(), "")

    def test_other_sessions_and_unclaimed_checkouts_are_left_alone(self):
        other = self.worktree("other", "second", issue="owner/repo#58")
        unclaimed = self.worktree("unclaimed", "")
        for cwd in (other, unclaimed):
            (cwd / "file.txt").write_text("edited\n")
        self.hook(session="claude-2", cwd=other)
        self.hook(cwd=other, command="git diff")  # looks at the other session's work
        self.hook(cwd=unclaimed)
        self.hook("Stop")
        self.assertEqual(self.remote("branch", "--format=%(refname:short)"), "main")
        # ownership moves with an edit, and when the marker gets a new session
        self.hook(tool="Edit", file_path=str(other / "file.txt"))
        self.hook("Stop")
        self.assertNotEqual(self.tip("orkester/issue-58"), "")
        self.assertEqual(self.state(other)["owner"], "claude-1")
        marker = Path(self.git("rev-parse", "--absolute-git-dir", cwd=other)) / "orchestra-claim"
        marker.write_text("issue=owner/repo#58\nsession=third\n")
        self.hook(session="claude-3", cwd=other)
        self.assertEqual(self.state(other)["owner"], "claude-3")

    def test_a_command_that_names_a_checkout(self):
        state = Path(self.git("rev-parse", "--absolute-git-dir")) / "orchestra-hook.json"
        marker = state.with_name("orchestra-claim")
        command = f"git -C '{self.work}' status"
        old = time.time() - 3600
        os.utime(marker, (old, old))
        self.hook(cwd=self.main, command=command)
        self.assertFalse(state.exists() and json.loads(state.read_text()).get("owner"))
        os.utime(marker)
        self.hook(cwd=self.main, command=f"ls {self.work}-2")  # another path
        self.assertFalse(state.exists() and json.loads(state.read_text()).get("owner"))
        self.hook(cwd=self.main, command=command)  # just created
        self.assertEqual(json.loads(state.read_text())["owner"], "claude-1")

    def test_deliveries_and_unfinished_git_operations_are_left_alone(self):
        self.hook()
        (self.work / "file.txt").write_text("edited\n")
        self.hook("Stop")
        tip = self.tip()
        self.git("switch", "-q", "-c", "deliver-57", "origin/main")
        self.git("merge", "-q", "--squash", "work")
        head = self.git("rev-parse", "HEAD")
        self.assertEqual(self.hook("Stop"), "")
        self.git("branch", "-m", "odd-name")  # the squash in progress is enough
        self.assertEqual(self.hook("Stop"), "")
        self.assertEqual((self.tip(), self.git("rev-parse", "HEAD")), (tip, head))
        self.git("commit", "-q", "-m", "Delivery")
        self.assertIn("name a delivery branch deliver-57", self.hook("Stop"))
        self.assertEqual(self.hook("Stop"), "")  # said once
        self.assertEqual(self.tip(), tip)

    def test_stops_when_somebody_else_has_continued(self):
        self.hook()
        (self.work / "file.txt").write_text("first\n")
        self.hook("Stop")
        self.hook()
        successor = self.worktree("successor", "second", start=f"origin/{BRANCH}")
        (successor / "file.txt").write_text("second\n")
        self.hook(session="claude-2", cwd=successor)
        self.hook("Stop", session="claude-2", cwd=successor)
        tip, head = self.tip(), self.git("rev-parse", "HEAD")
        (self.work / "file.txt").write_text("late\n")
        self.assertIn(f"STOP: second has continued on {BRANCH}", self.hook("Stop"))
        self.assertIn("STOP: second", self.hook())
        self.assertEqual((self.tip(), self.git("rev-parse", "HEAD")), (tip, head))

    def test_a_deleted_issue_branch_is_not_recreated(self):
        self.hook()
        (self.work / "file.txt").write_text("edited\n")
        self.hook("Stop")
        self.remote("branch", "-D", BRANCH)
        self.assertEqual(self.hook("Stop"), "")  # everything was saved
        self.git("fetch", "-q", "--prune", "origin")
        self.assertIn("has been deleted on origin", self.hook("Stop"))
        self.assertEqual(self.tip(), "")

    def test_branch_in_the_marker_and_switched_off(self):
        with open(Path(self.git("rev-parse", "--absolute-git-dir")) / "orchestra-claim", "a") as f:
            f.write("branch=orkester/parser/issue-57\n")
        self.hook()
        (self.work / "file.txt").write_text("edited\n")
        self.hook("Stop", minutes="0")
        self.assertEqual(self.tip("orkester/parser/issue-57"), "")
        self.hook("Stop")
        self.assertNotEqual(self.tip("orkester/parser/issue-57"), "")
        self.assertEqual(self.tip(), "")

    def test_a_killed_hook_does_not_block_the_next(self):
        self.hook()
        (self.work / "file.txt").write_text("edited\n")
        # a pre-push hook that hangs, so that the save is killed in the middle
        slow = self.main / ".git" / "hooks" / "pre-push"
        slow.parent.mkdir(exist_ok=True)
        slow.write_text("#!/bin/sh\nexec sleep 30\n")
        slow.chmod(0o755)
        event = {"hook_event_name": "StopFailure", "session_id": "claude-1", "cwd": str(self.work)}
        killed = subprocess.Popen(
            [sys.executable, "-B", str(HOOK)], stdin=subprocess.PIPE, text=True,
            start_new_session=True, env=dict(ENV, CLAUDE_PROJECT_DIR=str(self.main)))
        killed.stdin.write(json.dumps(event))
        killed.stdin.close()
        for _ in range(100):
            if self.git("log", "-1", "--format=%s").startswith("WIP"):
                break
            time.sleep(0.05)
        os.killpg(killed.pid, signal.SIGKILL)
        killed.wait()
        slow.unlink()
        self.assertEqual(self.tip(), "")
        self.assertEqual(self.hook("SessionEnd"), "")
        self.assertEqual(self.tip(), self.git("rev-parse", "HEAD"))

    def test_failures_are_reported_and_never_stop_the_work(self):
        self.hook()
        (self.work / "file.txt").write_text("edited\n")
        (self.tmp / "origin.git").rename(self.tmp / "gone.git")
        self.assertIn("origin does not answer", self.hook("Stop"))
        (self.tmp / "gone.git").rename(self.tmp / "origin.git")
        self.assertEqual(self.hook("Stop"), "")
        self.assertNotEqual(self.tip(), "")
        done = subprocess.run([sys.executable, "-B", str(HOOK)], input="not json", env=ENV,
                              capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(done.returncode, 0)
        self.assertIn("checkpoint-hook.py failed", json.loads(done.stdout)["systemMessage"])


if __name__ == "__main__":
    unittest.main()
