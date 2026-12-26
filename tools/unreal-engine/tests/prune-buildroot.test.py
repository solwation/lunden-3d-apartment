"""Unit tests for tools/unreal-engine/prune-buildroot.py on a temporary tree (#3337)."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("prune_buildroot", HERE.parent / "prune-buildroot.py")
prune = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = prune
spec.loader.exec_module(prune)

OLD = time.time() - 30 * 86400


def age_tree(path: Path, when: float = OLD) -> None:
    """Backdate every entry (not following links), deepest first."""
    for dirpath, dirnames, filenames in os.walk(path, topdown=False):
        for name in filenames + dirnames:
            os.utime(os.path.join(dirpath, name), (when, when), follow_symlinks=False)
    os.utime(path, (when, when), follow_symlinks=False)


def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


class PruneBuildRootTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "LundenBuilds"
        self.outside = base / "outside"
        self.outside.mkdir()
        (self.outside / "precious.txt").write_text("must survive")
        r = self.root
        r.mkdir()
        # git checkout (clean) and a dirty one, both old.
        (r / "clean-git").mkdir()
        git("init", "-q", cwd=r / "clean-git")
        (r / "clean-git" / "a.txt").write_text("a")
        git("add", ".", cwd=r / "clean-git")
        git("commit", "-qm", "a", cwd=r / "clean-git")
        (r / "dirty-git").mkdir()
        git("init", "-q", cwd=r / "dirty-git")
        (r / "dirty-git" / "uncommitted.txt").write_text("x")
        # worktree-style checkout: `.git` is a file.
        (r / "worktree").mkdir()
        (r / "worktree" / ".git").write_text("gitdir: C:/elsewhere/.git/worktrees/w\n")
        # nested checkout inside a plain folder.
        (r / "evidence-nested" / "inner").mkdir(parents=True)
        (r / "evidence-nested" / "inner" / ".git").mkdir()
        # claims: open and closed issues.
        for name, number in (("claimed-open", 1), ("claimed-closed", 2)):
            (r / name).mkdir()
            (r / name / ".orchestra-claim").write_text(f"issue=solwation/lunden-3d-apartment#{number}\nsession=s\n")
        # release roots.
        (r / "release" / "stage").mkdir(parents=True)
        (r / "release-0.2.29-export").mkdir()
        # plain folders and loose root files.
        (r / "old-export" / "deep").mkdir(parents=True)
        (r / "old-export" / "deep" / "big.bin").write_bytes(b"0" * 4096)
        (r / "new-export").mkdir()
        (r / "new-export" / "f.txt").write_text("new")
        (r / "old-but-touched" / "sub").mkdir(parents=True)
        (r / "old-build.log").write_text("log")
        (r / "_deleted-20261226.txt").write_text("history")
        (r / "release-0.2.0.log").write_text("old release log")
        (r / "opus-wip.patch").write_text("unpublished")
        # keep list.
        (r / "kept-by-list").mkdir()
        (r / "kept-glob-1").mkdir()
        (r / "_keep.txt").write_text("# protected\nkept-by-list\nkept-glob-*\n")
        # exports container: old child goes, today's stays.
        (r / "exports" / "unreal-export-old").mkdir(parents=True)
        (r / "exports" / "unreal-export-today").mkdir()
        # links pointing outside the root.
        (r / "linkdir").mkdir()
        os.symlink(self.outside, r / "linkdir" / "to-outside")
        os.symlink(self.outside, r / "top-link")
        for child in r.iterdir():
            if child.name not in ("new-export",):
                age_tree(child)
        age_tree(r / "exports")
        os.utime(r / "exports" / "unreal-export-today", None)
        os.utime(r / "old-but-touched" / "sub", None)  # recent change deep inside an old folder
        self.closed = {("solwation/lunden-3d-apartment", 2)}

    def tearDown(self):
        self.tmp.cleanup()

    def fake_issue_open(self, repo, number):
        return (repo, number) not in self.closed

    def run_main(self, *args):
        out = io.StringIO()
        with patch.object(prune, "issue_open", self.fake_issue_open), contextlib.redirect_stdout(out):
            code = prune.main(["--root", str(self.root), *args])
        self.assertEqual(code, 0)
        return out.getvalue()

    def plan(self):
        with patch.object(prune, "issue_open", self.fake_issue_open):
            rows = prune.plan_root(self.root, 5, [], time.time())
        return {rel: (action, reason) for rel, action, reason, _ in rows}

    EXPECT_DELETE = {"old-export", "old-build.log", "release-0.2.0.log", "claimed-closed", "linkdir", "top-link",
                     "exports/unreal-export-old"}

    def test_plan_classification(self):
        plan = self.plan()
        deleted = {rel for rel, (action, _) in plan.items() if action == "delete"}
        self.assertEqual(deleted, self.EXPECT_DELETE)
        self.assertEqual(plan["clean-git"], ("keep", "git checkout"))
        self.assertEqual(plan["dirty-git"], ("keep", "git checkout"))
        self.assertEqual(plan["worktree"], ("keep", "git checkout"))
        self.assertEqual(plan["evidence-nested"], ("keep", "git checkout"))
        self.assertEqual(plan["claimed-open"][1], "claim solwation/lunden-3d-apartment#1")
        self.assertEqual(plan["release"], ("keep", "release output root"))
        self.assertEqual(plan["release-0.2.29-export"], ("keep", "release output root"))
        self.assertEqual(plan["new-export"], ("keep", "recent"))
        self.assertEqual(plan["old-but-touched"], ("keep", "recent"))
        self.assertEqual(plan["kept-by-list"], ("keep", "keep list"))
        self.assertEqual(plan["kept-glob-1"], ("keep", "keep list"))
        self.assertEqual(plan["exports"], ("keep", "container"))
        self.assertEqual(plan["exports/unreal-export-today"], ("keep", "recent"))
        self.assertEqual(plan["_keep.txt"], ("keep", "meta file"))
        self.assertEqual(plan["opus-wip.patch"], ("keep", "possible work file"))

    def test_dry_run_deletes_nothing(self):
        before = sorted(p.name for p in self.root.iterdir())
        out = self.run_main()
        self.assertIn("would delete 7 entries", out)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), before)
        self.assertFalse((self.root / prune.LOG_NAME).exists())

    def test_apply_deletes_only_old_unprotected_and_logs(self):
        out = self.run_main("--apply")
        self.assertIn("deleting 7 entries", out)
        for rel in self.EXPECT_DELETE:
            self.assertFalse(os.path.lexists(self.root / rel), rel)
        for rel in ("clean-git/a.txt", "dirty-git/uncommitted.txt", "worktree/.git", "evidence-nested/inner/.git",
                    "claimed-open", "release/stage", "release-0.2.29-export", "new-export/f.txt",
                    "old-but-touched/sub", "kept-by-list", "kept-glob-1", "exports/unreal-export-today",
                    "_keep.txt", "_deleted-20261226.txt"):
            self.assertTrue((self.root / rel).exists(), rel)
        # links were removed as links; their target outside the root survives untouched.
        self.assertEqual((self.outside / "precious.txt").read_text(), "must survive")
        log = (self.root / prune.LOG_NAME).read_text()
        self.assertIn("deleted old-export", log)
        self.assertIn("freed", log)

    def test_links_are_not_followed_when_measuring(self):
        (self.outside / "huge.bin").write_bytes(b"0" * 1_000_000)
        info = prune.scan(self.root / "linkdir")
        self.assertLess(info.size, 100_000)
        self.assertEqual(info.links, 1)

    def test_extra_protect_and_release_env(self):
        with patch.dict(os.environ, {"LUNDEN_RELEASE_ROOT": str(self.root / "old-export")}):
            plan = self.plan()
        self.assertEqual(plan["old-export"], ("keep", "keep list"))
        out = self.run_main("--protect", "old-build.*")
        self.assertIn("would delete 6 entries", out)

    def test_if_below_skips_when_space_is_plentiful(self):
        out = self.run_main("--apply", "--if-below", "0")
        self.assertIn("nothing to do", out)
        self.assertTrue((self.root / "old-export").exists())

    def test_unknown_claim_state_counts_as_open(self):
        with patch.object(prune.subprocess, "run", side_effect=OSError("no gh")):
            prune._issue_cache.clear()
            self.assertTrue(prune.issue_open("solwation/lunden-3d-apartment", 2))
        prune._issue_cache.clear()

    def test_no_roots_is_a_clean_no_op(self):
        out = io.StringIO()
        with patch.dict(os.environ, {"LUNDEN_BUILD_ROOTS": str(Path(self.tmp.name) / "missing")}), \
                contextlib.redirect_stdout(out):
            self.assertEqual(prune.main([]), 0)
        self.assertIn("nothing to do", out.getvalue())

    def test_env_roots_override_discovery(self):
        with patch.dict(os.environ, {"LUNDEN_BUILD_ROOTS": f"{self.root},{self.outside}"}):
            self.assertEqual(prune.discover_roots([]), [self.root, self.outside])


if __name__ == "__main__":
    unittest.main()
