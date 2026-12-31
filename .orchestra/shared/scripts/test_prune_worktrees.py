"""Regression checks for scripts/prune-worktrees.sh in disposable repositories."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest


SCRIPT = Path(__file__).with_name("prune-worktrees.sh")
ENV = dict(
    os.environ,
    GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.invalid",
    GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.invalid",
    GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
)


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, check=True,
                          capture_output=True, text=True).stdout.strip()


@unittest.skipUnless(shutil.which("bash") and shutil.which("git"), "needs bash and git")
class PruneWorktreesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        git("init", "-q", "--bare", "-b", "main", "origin.git", cwd=self.tmp)
        git("clone", "-q", "origin.git", "main", cwd=self.tmp)
        self.main = self.tmp / "main"
        git("commit", "-q", "--allow-empty", "-m", "init", cwd=self.main)
        git("push", "-q", "origin", "main", cwd=self.main)
        self.root = self.tmp / "root"
        self.root.mkdir()

    def run_script(self, *args, cwd=None, issues=False, env=ENV):
        result = subprocess.run(
            ["bash", str(SCRIPT), *(() if issues else ("--no-issues",)), *args, str(self.root)],
            cwd=cwd or self.main, env=env, capture_output=True, text=True, check=True)
        rows = {}
        for line in result.stdout.splitlines()[1:]:
            fields = line.split()
            if fields and fields[0] in ("integrated", "active", "unproven", "protected"):
                rows[Path(fields[2].replace("~", str(Path.home()), 1)).name] = (fields[0], line)
        return rows, result.stdout

    def worktree(self, name, age_hours=0, claim=None):
        path = self.root / name
        git("worktree", "add", "-q", "--detach", str(path), "origin/main", cwd=self.main)
        gitdir = Path(git("rev-parse", "--absolute-git-dir", cwd=path))
        if claim:
            (gitdir / "orchestra-claim").write_text(f"issue={claim}\nsession=test\n")
        if age_hours:
            then = time.time() - age_hours * 3600
            for f in (gitdir / "HEAD", gitdir / "logs" / "HEAD"):
                os.utime(f, (then, then))
        return path

    def test_empty_root_reports_no_checkout_from_inside_a_clone(self):
        (self.root / "evidence").mkdir()  # a non-git folder only
        for args in ((), ("--apply",)):
            with self.subTest(args=args):
                rows, out = self.run_script(*args)
                self.assertEqual(rows, {})
                self.assertIn("checkouts: 0 ", out)
        self.assertTrue((self.main / ".git").is_dir())

    def test_fresh_and_claimed_checkouts_are_active(self):
        self.worktree("claimed", age_hours=3, claim="#57")
        self.worktree("fresh")
        self.worktree("old", age_hours=3)
        rows, _ = self.run_script()
        self.assertEqual(rows["claimed"][0], "active")
        self.assertEqual(rows["fresh"][0], "active")
        self.assertEqual(rows["old"][0], "integrated")
        rows, _ = self.run_script("--min-age", "0")
        self.assertEqual(rows["fresh"][0], "integrated")

    def test_apply_removes_only_integrated(self):
        claimed = self.worktree("claimed", age_hours=3, claim="#57")
        (claimed / "edit.txt").write_text("work in progress\n")
        fresh = self.worktree("fresh")
        old = self.worktree("old", age_hours=3)
        self.run_script("--apply", "--archive", str(self.tmp / "archive"))
        self.assertTrue(claimed.exists())
        self.assertTrue(fresh.exists())
        self.assertFalse(old.exists())
        self.assertFalse((self.tmp / "archive").exists())

    def test_open_issue_in_branch_name_is_active(self):
        bindir = self.tmp / "bin"
        bindir.mkdir()
        gh = bindir / "gh"  # stands in for GitHub: issues 7 and 57 are open
        gh.write_text('#!/bin/sh\ncase "$2" in */issues/7|*/issues/57) echo open ;;'
                      ' *) echo closed ;; esac\n')
        gh.chmod(0o755)
        env = dict(ENV, PATH=f"{bindir}{os.pathsep}{ENV['PATH']}")
        git("remote", "set-url", "origin", "https://github.com/example/demo.git", cwd=self.main)
        paths = {}
        for name in ("issue-7", "issue-57", "issue-8"):
            paths[name] = self.root / name
            git("worktree", "add", "-q", "-b", name, str(paths[name]), "origin/main",
                cwd=self.main)
            (paths[name] / "edit.txt").write_text("work in progress\n")
        args = ("--no-fetch", "--min-age", "0")
        rows, _ = self.run_script(*args, issues=True, env=env)
        self.assertEqual(rows["issue-7"][0], "active")
        self.assertEqual(rows["issue-57"][0], "active")
        self.assertEqual(rows["issue-8"][0], "unproven")
        archive = self.tmp / "archive"
        self.run_script(*args, "--apply", "--archive", str(archive), issues=True, env=env)
        self.assertTrue(paths["issue-7"].exists())
        self.assertTrue(paths["issue-57"].exists())
        self.assertFalse(paths["issue-8"].exists())
        self.assertTrue((archive / "root__issue-8.patch").exists())

    def test_github_remote_forms_protect_an_open_issue(self):
        bindir = self.tmp / "bin"
        bindir.mkdir()
        gh = bindir / "gh"  # issue 7 of example/demo is open, nothing else exists
        gh.write_text('#!/bin/sh\n[ "$2" = repos/example/demo/issues/7 ] || exit 1\necho open\n')
        gh.chmod(0o755)
        env = dict(ENV, PATH=f"{bindir}{os.pathsep}{ENV['PATH']}")
        for name in [n for n in env if n.startswith("GIT_CONFIG_") and n not in
                     ("GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL")]:
            del env[name]  # no url.<base>.insteadOf from the surrounding environment
        git("worktree", "add", "-q", "-b", "issue-7", str(self.root / "issue-7"), "origin/main",
            cwd=self.main)
        forms = {
            "git@github.com:example/demo.git": "active",
            "https://github.com/example/demo": "active",
            "https://user:token@github.com/example/demo.git/": "active",
            "ssh://git@github.com/example/demo.git": "active",
            "ssh://git@github.com:22/example/demo.git": "active",
            "ssh://git@ssh.github.com:443/example/demo.git": "active",
            "ssh://git@example.invalid/example/demo.git": "integrated",
        }
        for url, expected in forms.items():
            with self.subTest(url=url):
                git("remote", "set-url", "origin", url, cwd=self.main)
                rows, _ = self.run_script("--no-fetch", "--min-age", "0", issues=True, env=env)
                self.assertEqual(rows["issue-7"][0], expected)

    def test_clone_with_open_issue_on_non_head_branch_is_active(self):
        bindir = self.tmp / "bin"
        bindir.mkdir()
        gh = bindir / "gh"  # issues 57 (branch name) and 58 (commit subject) are open
        gh.write_text('#!/bin/sh\ncase "$2" in */issues/57|*/issues/58) echo open ;;'
                      ' *) echo closed ;; esac\n')
        gh.chmod(0o755)
        env = dict(ENV, PATH=f"{bindir}{os.pathsep}{ENV['PATH']}")

        def make_clone(name, branch_name, msg):
            c = self.root / name
            git("clone", "-q", str(self.tmp / "origin.git"), str(c), cwd=self.tmp)
            git("remote", "set-url", "origin", "https://github.com/example/demo.git", cwd=c)
            git("checkout", "-q", "-b", branch_name, cwd=c)
            (c / "work.txt").write_text("in progress\n")
            git("add", "work.txt", cwd=c)
            git("commit", "-q", "-m", msg, cwd=c)
            git("checkout", "-q", "main", cwd=c)
            return c

        c_branch = make_clone("clone-branch", "issue-57", "wip")
        c_commit = make_clone("clone-commit", "feature", "fix (#58)")
        c_closed = make_clone("clone-closed", "issue-8", "done (#8)")

        args = ("--no-fetch", "--min-age", "0")
        rows, _ = self.run_script(*args, issues=True, env=env)
        self.assertEqual(rows["clone-branch"][0], "active")
        self.assertEqual(rows["clone-commit"][0], "active")
        self.assertEqual(rows["clone-closed"][0], "unproven")

        archive = self.tmp / "archive"
        self.run_script(*args, "--apply", "--archive", str(archive), issues=True, env=env)
        self.assertTrue(c_branch.exists())
        self.assertTrue(c_commit.exists())
        self.assertFalse(c_closed.exists())
        self.assertTrue((archive / "root__clone-closed.bundle").exists())

    def test_apply_deletes_branch_delivered_as_cherry_pick(self):
        path = self.root / "issue-5"
        git("worktree", "add", "-q", "-b", "issue-5", str(path), "origin/main", cwd=self.main)
        (path / "f").write_text("a\n")
        git("add", "f", cwd=path)
        git("commit", "-q", "-m", "change (#5)", cwd=path)
        git("commit", "-q", "--allow-empty", "-m", "other", cwd=self.main)
        git("cherry-pick", "issue-5", cwd=self.main)
        git("push", "-q", "origin", "main", cwd=self.main)
        gitdir = Path(git("rev-parse", "--absolute-git-dir", cwd=path))
        then = time.time() - 3 * 3600
        for f in (gitdir / "HEAD", gitdir / "logs" / "HEAD"):
            os.utime(f, (then, then))
        rows, out = self.run_script("--apply")
        self.assertEqual(rows["issue-5"][0], "integrated")
        self.assertIn("integrated branch issue-5", out)
        self.assertFalse(path.exists())
        self.assertEqual(git("branch", "--list", "issue-5", cwd=self.main), "")

    def test_merge_commit_with_own_content_is_not_integrated(self):
        def commit(path, name):
            (path / name).write_text(name + "\n")
            git("add", name, cwd=path)
            git("commit", "-q", "-m", name, cwd=path)

        paths = {name: self.root / name for name in ("clean", "edited")}
        for name, path in paths.items():
            git("worktree", "add", "-q", "-b", name, str(path), "origin/main", cwd=self.main)
            commit(path, f"{name}.txt")
        commit(self.main, "other.txt")
        git("push", "-q", "origin", "main", cwd=self.main)
        for name, path in paths.items():
            git("merge", "-q", "--no-commit", "origin/main", cwd=path)
            if name == "edited":
                (path / "only-in-merge.txt").write_text("unique\n")
                git("add", "only-in-merge.txt", cwd=path)
            git("commit", "-q", "-m", "merge main", cwd=path)
            git("cherry-pick", f"{name}^1", cwd=self.main)  # the feature is delivered
        git("push", "-q", "origin", "main", cwd=self.main)
        rows, _ = self.run_script("--min-age", "0", "--apply")
        self.assertEqual(rows["clean"][0], "integrated")
        self.assertFalse(paths["clean"].exists())
        self.assertEqual(git("branch", "--list", "clean", cwd=self.main), "")
        self.assertEqual(rows["edited"][0], "unproven")
        self.assertTrue((paths["edited"] / "only-in-merge.txt").exists())

    def test_failed_fetch_protects_every_worktree(self):
        paths = [self.worktree(name, age_hours=3) for name in ("one", "two")]
        (self.tmp / "origin.git").rename(self.tmp / "gone.git")
        rows, _ = self.run_script("--apply")
        for path in paths:
            self.assertEqual(rows[path.name][0], "protected")
            self.assertIn("fetch failed", rows[path.name][1])
            self.assertTrue(path.exists())
        rows, _ = self.run_script("--no-fetch", "--apply")
        for path in paths:
            self.assertEqual(rows[path.name][0], "integrated")
            self.assertFalse(path.exists())

    def test_failed_fetch_of_a_nested_repository_protects_the_checkout(self):
        path = self.worktree("outer", age_hours=3)
        (self.main / ".git" / "info" / "exclude").write_text("/lib/\n")
        git("clone", "-q", "--bare", "origin.git", "lib.git", cwd=self.tmp)
        git("clone", "-q", str(self.tmp / "lib.git"), "lib", cwd=path)
        (self.tmp / "lib.git").rename(self.tmp / "gone.git")
        rows, _ = self.run_script("--apply")
        self.assertEqual(rows["outer"][0], "protected")
        self.assertIn("nested lib fetch failed", rows["outer"][1])
        self.assertTrue((path / "lib").exists())

    def test_untracked_files_count_although_git_config_hides_them(self):
        config = self.tmp / "gitconfig"
        config.write_text("[status]\n\tshowUntrackedFiles = no\n")
        env = dict(ENV, GIT_CONFIG_GLOBAL=str(config))
        path = self.worktree("untracked", age_hours=3)
        (path / "new.txt").write_text("only copy\n")
        outer = self.worktree("outer", age_hours=3)
        (self.main / ".git" / "info" / "exclude").write_text("/lib/\n")
        git("clone", "-q", str(self.tmp / "origin.git"), "lib", cwd=outer)
        (outer / "lib" / "new.txt").write_text("only copy\n")
        rows, _ = self.run_script("--apply", env=env)
        for name, file in (("untracked", path / "new.txt"), ("outer", outer / "lib" / "new.txt")):
            with self.subTest(checkout=name):
                self.assertEqual(rows[name][0], "unproven")
                self.assertTrue(file.exists())

    def test_failed_status_protects_the_checkout(self):
        path = self.worktree("damaged", age_hours=3)
        outer = self.worktree("outer", age_hours=3)
        (self.main / ".git" / "info" / "exclude").write_text("/lib/\n")
        git("clone", "-q", str(self.tmp / "origin.git"), "lib", cwd=outer)
        for repo in (path, outer / "lib"):
            gitdir = Path(git("rev-parse", "--absolute-git-dir", cwd=repo))
            (gitdir / "index").write_text("garbage")
        rows, _ = self.run_script("--no-fetch", "--apply", "--archive",
                                  str(self.tmp / "archive"))
        for name, note in (("damaged", "(git status failed"), ("outer", "nested lib git status failed")):
            with self.subTest(checkout=name):
                self.assertEqual(rows[name][0], "protected")
                self.assertIn(note, rows[name][1])
                self.assertTrue((self.root / name).exists())

    def test_locked_worktree_is_active_until_unlocked(self):
        path = self.worktree("locked", age_hours=3)
        (path / "edit.txt").write_text("work in progress\n")
        git("worktree", "lock", "--reason", "agent at work", str(path), cwd=self.main)
        args = ("--apply", "--archive", str(self.tmp / "archive"))
        rows, _ = self.run_script(*args)
        self.assertEqual(rows["locked"][0], "active")
        self.assertIn("locked: agent at work", rows["locked"][1])
        self.assertTrue((path / "edit.txt").exists())
        git("worktree", "unlock", str(path), cwd=self.main)
        rows, _ = self.run_script(*args)
        self.assertEqual(rows["locked"][0], "unproven")
        self.assertFalse(path.exists())

    def test_archive_never_overwrites_an_earlier_archive(self):
        archive = self.tmp / "archive"
        for n in (1, 2, 3):  # the same checkout name pruned again and again
            path = self.worktree("issue-1", age_hours=3)
            (path / "edit.txt").write_text(f"work {n}\n")
            if n == 2:  # a commit too, so one checkout writes a bundle and a patch
                git("commit", "-q", "--allow-empty", "-m", "local", cwd=path)
            _, out = self.run_script("--apply", "--archive", str(archive), "--min-age", "0")
            self.assertFalse(path.exists())
        self.assertIn("root__issue-1-3.patch", out)
        self.assertEqual(sorted(f.name for f in archive.iterdir()),
                         ["root__issue-1-2.bundle", "root__issue-1-2.patch",
                          "root__issue-1-3.patch", "root__issue-1.patch"])
        for name, n in (("root__issue-1", 1), ("root__issue-1-2", 2), ("root__issue-1-3", 3)):
            self.assertIn(f"+work {n}\n", (archive / f"{name}.patch").read_text())

    def test_submodule_of_an_active_checkout_is_left_alone(self):
        git("init", "-q", "--bare", "-b", "main", "lib.git", cwd=self.tmp)
        git("clone", "-q", "lib.git", "lib-src", cwd=self.tmp)
        git("commit", "-q", "--allow-empty", "-m", "lib", cwd=self.tmp / "lib-src")
        git("push", "-q", "origin", "main", cwd=self.tmp / "lib-src")
        allow = ("-c", "protocol.file.allow=always")
        git(*allow, "submodule", "add", "-q", str(self.tmp / "lib.git"), "lib", cwd=self.main)
        git("commit", "-q", "-m", "add lib", cwd=self.main)
        git("push", "-q", "origin", "main", cwd=self.main)
        path = self.worktree("claimed", age_hours=3, claim="#57")
        git(*allow, "submodule", "update", "-q", "--init", cwd=path)
        self.assertTrue((path / "lib" / ".git").exists())
        rows, out = self.run_script("--apply", "--min-age", "0")
        self.assertEqual(rows["claimed"][0], "active")
        self.assertNotIn("lib", rows)
        self.assertIn("checkouts: 1 ", out)
        self.assertTrue((path / "lib" / ".git").exists())
        self.assertEqual(git("status", "--porcelain", cwd=path), "")

    def test_clone_with_only_a_stash_is_kept_and_archived(self):
        clone = self.root / "clone"
        git("clone", "-q", str(self.tmp / "origin.git"), str(clone), cwd=self.tmp)
        for n in (1, 2):
            (clone / f"stashed{n}.txt").write_text(f"work {n}\n")
            git("add", f"stashed{n}.txt", cwd=clone)
            git("stash", "-q", cwd=clone)
        self.assertEqual(git("status", "--porcelain", cwd=clone), "")
        args = ("--min-age", "0")
        rows, _ = self.run_script(*args)
        self.assertEqual(rows["clone"][0], "unproven")
        self.assertIn("2 stash entries", rows["clone"][1])
        self.run_script(*args, "--apply")
        self.assertTrue(clone.exists())
        archive = self.tmp / "archive"
        self.run_script(*args, "--apply", "--archive", str(archive))
        self.assertFalse(clone.exists())
        restored = self.tmp / "restored"
        git("clone", "-q", str(self.tmp / "origin.git"), str(restored), cwd=self.tmp)
        git("fetch", "-q", str(archive / "root__clone.bundle"),
            "refs/orchestra-stash/*:refs/orchestra-stash/*", cwd=restored)
        for n, ref in ((2, "refs/orchestra-stash/0"), (1, "refs/orchestra-stash/1")):
            git("stash", "apply", "-q", ref, cwd=restored)
            self.assertEqual((restored / f"stashed{n}.txt").read_text(), f"work {n}\n")
            git("reset", "-q", "--hard", cwd=restored)

    def test_submodule_unpublished_work_is_kept_and_archived_and_clean_integrated(self):
        git("init", "-q", "--bare", "-b", "main", "lib.git", cwd=self.tmp)
        git("clone", "-q", "lib.git", "lib-src", cwd=self.tmp)
        (self.tmp / "lib-src" / "f.txt").write_text("base\n")
        git("add", "f.txt", cwd=self.tmp / "lib-src")
        git("commit", "-q", "-m", "lib init", cwd=self.tmp / "lib-src")
        git("push", "-q", "origin", "main", cwd=self.tmp / "lib-src")
        allow = ("-c", "protocol.file.allow=always")
        git(*allow, "submodule", "add", "-q", str(self.tmp / "lib.git"), "lib", cwd=self.main)
        git("commit", "-q", "-m", "add lib", cwd=self.main)
        git("push", "-q", "origin", "main", cwd=self.main)

        def make_wt(name):
            wt = self.worktree(name, age_hours=3)
            git(*allow, "submodule", "update", "-q", "--init", cwd=wt)
            return wt

        wt_clean = make_wt("sub-clean")
        wt_dirty = make_wt("sub-dirty")
        (wt_dirty / "lib" / "f.txt").write_text("edited in submodule\n")
        (wt_dirty / "lib" / "new.txt").write_text("untracked in submodule\n")

        wt_commit = make_wt("sub-commit")
        (wt_commit / "lib" / "f.txt").write_text("committed in submodule\n")
        git("add", "f.txt", cwd=wt_commit / "lib")
        git("commit", "-q", "-m", "submodule commit", cwd=wt_commit / "lib")
        sub_sha = git("rev-parse", "HEAD", cwd=wt_commit / "lib")

        wt_stash = make_wt("sub-stash")
        (wt_stash / "lib" / "stashed.txt").write_text("stashed in submodule\n")
        git("add", "stashed.txt", cwd=wt_stash / "lib")
        git("stash", "-q", cwd=wt_stash / "lib")
        self.assertEqual(git("status", "--porcelain", cwd=wt_stash), "")

        args = ("--min-age", "0")
        rows, _ = self.run_script(*args)
        self.assertEqual(rows["sub-clean"][0], "integrated")
        self.assertEqual(rows["sub-dirty"][0], "unproven")
        self.assertEqual(rows["sub-commit"][0], "unproven")
        self.assertEqual(rows["sub-stash"][0], "unproven")

        # --apply without --archive removes only sub-clean and preserves all three unproven ones
        self.run_script(*args, "--apply")
        self.assertFalse(wt_clean.exists())
        self.assertTrue(wt_dirty.exists())
        self.assertTrue(wt_commit.exists())
        self.assertTrue(wt_stash.exists())

        # --apply --archive preserves patches and bundles for nested submodule work
        archive = self.tmp / "archive"
        self.run_script(*args, "--apply", "--archive", str(archive))
        self.assertFalse(wt_dirty.exists())
        self.assertFalse(wt_commit.exists())
        self.assertFalse(wt_stash.exists())

        dirty_patch = archive / "root__sub-dirty__lib.patch"
        self.assertTrue(dirty_patch.exists() and dirty_patch.stat().st_size > 0)
        restored_lib = self.tmp / "restored-lib"
        git("clone", "-q", str(self.tmp / "lib.git"), str(restored_lib), cwd=self.tmp)
        git("apply", str(dirty_patch), cwd=restored_lib)
        self.assertEqual((restored_lib / "f.txt").read_text(), "edited in submodule\n")
        self.assertEqual((restored_lib / "new.txt").read_text(), "untracked in submodule\n")

        commit_bundle = archive / "root__sub-commit__lib.bundle"
        self.assertTrue(commit_bundle.exists())
        git("reset", "-q", "--hard", cwd=restored_lib)
        git("clean", "-q", "-fd", cwd=restored_lib)
        git("fetch", "-q", str(commit_bundle), "HEAD:refs/heads/recovered", cwd=restored_lib)
        self.assertEqual(git("rev-parse", "recovered", cwd=restored_lib), sub_sha)

        stash_bundle = archive / "root__sub-stash__lib.bundle"
        self.assertTrue(stash_bundle.exists())
        git("fetch", "-q", str(stash_bundle),
            "refs/orchestra-stash/*:refs/orchestra-stash/*", cwd=restored_lib)
        git("stash", "apply", "-q", "refs/orchestra-stash/0", cwd=restored_lib)
        self.assertEqual((restored_lib / "stashed.txt").read_text(), "stashed in submodule\n")


if __name__ == "__main__":
    unittest.main()
