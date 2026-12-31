"""Regression checks for scripts/publish-release.sh in a disposable repository."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_check_release import ENV, PINNED, pin

SCRIPTS = Path(__file__).parent
# Stands in for GitHub: lists releases, and creates the tag in origin with the release.
FAKE_GH = """#!/bin/sh
cd "$FAKE" || exit 1
if [ "$1" = api ]; then cat releases; exit 0; fi
[ "$1 $2" = "release create" ] || exit 1
echo "$3" >> releases
echo "$*" > call
while [ $# -gt 0 ]; do
  [ "$1" = --target ] && target=$2
  [ "$1" = --notes-file ] && cat "$2" > notes
  tag=${tag:-$3}; shift
done
git --git-dir=origin.git rev-parse -q --verify "refs/tags/$tag" >/dev/null ||
  git --git-dir=origin.git tag "$tag" "$target"
"""


@unittest.skipUnless(shutil.which("sh") and shutil.which("git"), "needs sh and git")
class PublishReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        (self.repo / "scripts").mkdir(parents=True)
        (self.repo / "docs").mkdir()
        (self.tmp / "bin").mkdir()
        gh = self.tmp / "bin" / "gh"
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        (self.tmp / "releases").write_text("v0.9.0\n")
        self.env = dict(ENV, FAKE=str(self.tmp),
                        PATH=f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}")
        for name in ("publish-release.sh", "check-release.sh"):
            shutil.copy(SCRIPTS / name, self.repo / "scripts" / name)
        self.git("init", "-q", "--bare", "-b", "main", "../origin.git")
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", str(self.tmp / "origin.git"))
        self.git("commit", "-q", "--allow-empty", "-m", "init")
        self.git("tag", "v0.9.0")
        self.write()
        self.commit("Release v0.10.0 — a subtitle")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, env=ENV, check=True,
                              capture_output=True, text=True).stdout.strip()

    def write(self, version="0.10.0", unreleased="", pinned="v0.10.0"):
        for name in PINNED:
            (self.repo / name).write_text(pin(pinned))
        (self.repo / "CHANGELOG.md").write_text(
            f"# Changelog\n\n## Unreleased\n\n{unreleased}## {version} — 2026-01-02\n\n"
            "- New rule.\n\n## 0.9.0 — 2026-01-01\n\n- Old rule.\n")

    def commit(self, subject):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", subject)
        self.git("push", "-q", "origin", "main", "--tags")

    def run_script(self, *args):
        return subprocess.run(["sh", "scripts/publish-release.sh", *args], cwd=self.repo,
                              env=self.env, capture_output=True, text=True)

    def assert_refused(self, reason):
        for args in (("--check",), ()):
            result = self.run_script(*args)
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn("NOT RELEASED", result.stderr)
            self.assertIn(reason, result.stderr)
        self.assertFalse((self.tmp / "call").exists())

    def test_check_validates_without_leaving_a_tag(self):
        result = self.run_script("--check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "READY: v0.10.0 — a subtitle\n")
        self.assertEqual(self.git("tag", "-l"), "v0.9.0")
        self.assertFalse((self.tmp / "call").exists())

    def test_publishes_tag_title_and_notes_once(self):
        for _ in range(2):  # a rerun of the workflow changes nothing
            result = self.run_script()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("OK: pins, releases and CHANGELOG match v0.10.0", result.stdout)
        self.assertEqual((self.tmp / "releases").read_text(), "v0.9.0\nv0.10.0\n")
        self.assertIn("--title v0.10.0 — a subtitle", (self.tmp / "call").read_text())
        self.assertEqual((self.tmp / "notes").read_text().strip(), "- New rule.")
        self.assertIn(self.git("rev-parse", "HEAD") + "\trefs/tags/v0.10.0",
                      self.git("ls-remote", "origin"))

    def test_existing_tag_on_head_gets_its_missing_release(self):
        self.git("tag", "v0.10.0")
        self.git("push", "-q", "origin", "v0.10.0")
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("v0.10.0", (self.tmp / "releases").read_text())

    def test_refuses_a_tag_on_another_commit(self):
        self.git("tag", "v0.10.0", "HEAD~1")
        self.assert_refused("already exists on another commit")

    def test_refuses_a_subject_without_subtitle(self):
        self.commit("Release v0.10.0")
        self.assert_refused("the subject of HEAD")

    def test_refuses_unreleased_entries(self):
        self.write(unreleased="- Forgotten entry.\n\n")
        self.commit("Release v0.10.0 — a subtitle")
        self.assert_refused("Forgotten entry")

    def test_refuses_stale_pins(self):
        self.write(pinned="v0.9.0")
        self.commit("Release v0.10.0 — a subtitle")
        self.assert_refused("README.md: pin v0.9.0 differs")

    def test_refuses_an_older_version(self):
        self.write(version="0.8.0", pinned="v0.8.0")
        self.commit("Release v0.8.0 — a subtitle")
        self.assert_refused("v0.8.0 is not newer than every tag")


if __name__ == "__main__":
    unittest.main()
