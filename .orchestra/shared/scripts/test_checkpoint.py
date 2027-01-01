"""Regression checks for scripts/checkpoint.sh in disposable repositories."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_check_release import ENV

SCRIPT = Path(__file__).with_name("checkpoint.sh")
BRANCH = "orkester/issue-57"


@unittest.skipUnless(shutil.which("sh") and shutil.which("git"), "needs sh and git")
class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.git("init", "-q", "--bare", "-b", "main", "origin.git", cwd=self.tmp)
        self.git("clone", "-q", "origin.git", "main", cwd=self.tmp)
        self.main = self.tmp / "main"
        (self.main / "file.txt").write_text("base\n")
        (self.main / "sub").mkdir()
        (self.main / "sub" / "other.txt").write_text("base\n")
        self.git("add", "-A", cwd=self.main)
        self.git("commit", "-q", "-m", "init", cwd=self.main)
        self.git("push", "-q", "origin", "main", cwd=self.main)
        self.work = self.worktree("work", "first")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.work, env=ENV, check=True,
                              capture_output=True, text=True).stdout.strip()

    def worktree(self, name, session, start="origin/main", issue="owner/repo#57"):
        path = self.tmp / name
        self.git("worktree", "add", "-q", "-b", name, str(path), start, cwd=self.main)
        gitdir = Path(self.git("rev-parse", "--absolute-git-dir", cwd=path))
        (gitdir / "orchestra-claim").write_text(f"issue={issue}\nsession={session}\n")
        return path

    def run_script(self, *args, cwd=None):
        return subprocess.run(["sh", str(SCRIPT), *args], cwd=cwd or self.work, env=ENV,
                              capture_output=True, text=True)

    def remote(self, *args):
        return self.git("--git-dir", str(self.tmp / "origin.git"), *args, cwd=self.tmp)

    def test_saves_tracked_and_named_files_and_lists_the_rest(self):
        (self.work / "file.txt").write_text("edited\n")
        (self.work / "sub" / "other.txt").unlink()
        (self.work / "new.txt").write_text("new\n")
        (self.work / "secret.txt").write_text("token\n")
        # from a subdirectory, with the path relative to it
        (self.work / "sub").mkdir(exist_ok=True)
        result = self.run_script("-m", "parser done; next: tests", "../new.txt",
                                 cwd=self.work / "sub")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not included, name it to add it: secret.txt", result.stdout)
        self.assertEqual(self.remote("ls-tree", "-r", "--name-only", BRANCH),
                         "file.txt\nnew.txt")
        self.assertEqual(self.remote("show", f"{BRANCH}:file.txt"), "edited")
        self.assertEqual(self.remote("log", "-1", "--format=%B", BRANCH),
                         "WIP #57: parser done; next: tests\n\nOrchestra-Session: first")

    def test_nothing_new_makes_no_branch_and_no_commit(self):
        for _ in range(2):
            result = self.run_script()
            self.assertEqual((result.returncode, result.stdout), (0, "Nothing new to push\n"))
        self.assertEqual(self.remote("branch", "--list", BRANCH), "")
        (self.work / "file.txt").write_text("edited\n")
        self.assertEqual(self.run_script().returncode, 0)
        tip = self.remote("rev-parse", BRANCH)
        self.assertIn("Nothing new", self.run_script().stdout)
        self.assertEqual(self.remote("rev-parse", BRANCH), tip)

    def test_pushes_a_commit_made_by_hand(self):
        (self.work / "file.txt").write_text("edited\n")
        self.git("commit", "-qam", "A real commit")
        self.assertEqual(self.run_script().returncode, 0)
        self.assertEqual(self.remote("log", "-1", "--format=%s", BRANCH), "A real commit")

    def test_successor_continues_and_the_old_session_is_stopped(self):
        (self.work / "file.txt").write_text("first\n")
        self.assertEqual(self.run_script().returncode, 0)
        successor = self.worktree("successor", "second", start=f"origin/{BRANCH}")
        (successor / "file.txt").write_text("second\n")
        self.assertEqual(self.run_script(cwd=successor).returncode, 0)
        tip = self.remote("rev-parse", BRANCH)
        (self.work / "sub" / "other.txt").write_text("late\n")
        result = self.run_script()
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn("Orchestra-Session: second", result.stderr)
        self.assertEqual(self.remote("rev-parse", BRANCH), tip)
        self.assertEqual(self.git("status", "--porcelain"), "")  # kept as a local commit
        # the old session keeps its version on a branch of its own
        own = "orkester/first/issue-57"
        self.assertEqual(self.run_script("--branch", own).returncode, 0)
        self.assertEqual(self.remote("show", f"{own}:sub/other.txt"), "late")

    def test_commits_on_another_remote_branch_still_reach_the_issue_branch(self):
        """A platform's own branch may hold the work already; the successor looks in the issue's (#131)."""
        def commit(text):
            (self.work / "file.txt").write_text(text)
            self.git("commit", "-q", "-am", text)
            self.git("push", "-q", "origin", "HEAD:refs/heads/platform-session")
            return self.git("rev-parse", "HEAD")

        first = commit("first\n")
        result = self.run_script()  # no issue branch yet
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PUSHED", result.stdout)
        self.assertEqual(self.remote("rev-parse", BRANCH), first)

        second = commit("second\n")
        self.assertIn("PUSHED", self.run_script().stdout)  # the issue branch was one commit behind
        self.assertEqual(self.remote("rev-parse", BRANCH), second)
        self.assertIn("Nothing new", self.run_script().stdout)

        self.assertIn("PUSHED", self.run_script("--branch", "other/name").stdout)
        self.assertEqual(self.remote("rev-parse", "other/name"), second)

    def test_diverged_issue_branch_is_refused_although_head_is_on_another_branch(self):
        other = self.worktree("other", "second")
        (other / "file.txt").write_text("theirs\n")
        self.assertEqual(self.run_script(cwd=other).returncode, 0)
        theirs = self.remote("rev-parse", BRANCH)
        (self.work / "file.txt").write_text("mine\n")
        self.git("commit", "-q", "-am", "mine")
        self.git("push", "-q", "origin", "HEAD:refs/heads/platform-session")
        result = self.run_script()
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertEqual(self.remote("rev-parse", BRANCH), theirs)

    def test_unreachable_origin_keeps_the_commit(self):
        (self.work / "file.txt").write_text("edited\n")
        (self.tmp / "origin.git").rename(self.tmp / "gone.git")
        self.assertEqual(self.run_script().returncode, 1)
        self.assertEqual(self.git("log", "-1", "--format=%s"), "WIP #57: work in progress")
        (self.tmp / "gone.git").rename(self.tmp / "origin.git")
        self.assertIn("PUSHED", self.run_script().stdout)

    def test_refusals_change_nothing(self):
        (self.work / "file.txt").write_text("edited\n")
        (self.main / "file.txt").write_text("edited\n")
        (self.main / ".git" / "orchestra-claim").write_text("issue=#57\nsession=first\n")
        unclaimed = self.worktree("unclaimed", "first", issue="")
        (unclaimed / "file.txt").write_text("edited\n")
        for cwd, args in ((self.main, ()), (self.work, ("--branch", "main")),
                          (self.work, ("--brnch", "x")), (self.work, ("-m",)),
                          (unclaimed, ())):
            with self.subTest(cwd=cwd.name, args=args):
                result = self.run_script(*args, cwd=cwd)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertEqual(self.git("status", "--porcelain", cwd=cwd), "M file.txt")
        self.assertEqual(self.remote("branch", "--format=%(refname:short)"), "main")


if __name__ == "__main__":
    unittest.main()
