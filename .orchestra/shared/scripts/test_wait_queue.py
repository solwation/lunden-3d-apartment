"""Checks for the queue waiter that does empty polls for the conductor."""
import importlib.util
from pathlib import Path
import subprocess
import unittest

SCRIPT = Path(__file__).with_name("wait-queue.py")
SPEC = importlib.util.spec_from_file_location("wait_queue", SCRIPT)
wait_queue = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(wait_queue)

REPO = "owner/repo"
T0 = wait_queue.parse_time("2026-12-04T06:00:00Z")


class Fake:
    """Serves one queue state per fetch and advances a fake clock on sleep."""

    def __init__(self, states):
        self.states = list(states)
        self.now = T0
        self.sleeps = []
        self.lines = []

    def fetch(self, repo):
        state = self.states.pop(0) if len(self.states) > 1 else self.states[0]
        if isinstance(state, Exception):
            raise state
        return {(repo, number): updated for number, updated in state.items()}

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

    def clock(self):
        return self.now

    def log(self, message, **_):
        self.lines.append(message)

    def run(self, deadline_after=1000, since=None, max_failures=3, max_wait=None,
            ignored=()):
        return wait_queue.wait([REPO], 300, T0 + deadline_after, since, max_failures,
                               self.fetch, self.sleep, self.clock, self.log, max_wait,
                               ignored={(REPO, number) for number in ignored})


OLD = "2026-12-04T05:00:00Z"
NEW = "2026-12-04T06:07:00Z"


class WaitTests(unittest.TestCase):
    def test_no_change_waits_until_deadline(self):
        fake = Fake([{1: OLD}])
        self.assertEqual(fake.run(), wait_queue.DEADLINE)
        self.assertEqual(fake.sleeps, [300, 300, 300, 100])
        self.assertEqual(fake.lines[-1], "DEADLINE: no change")

    def test_new_issue_ends_wait(self):
        fake = Fake([{}, {}, {7: NEW}])
        self.assertEqual(fake.run(), wait_queue.CHANGE)
        self.assertEqual(fake.lines[-1], f"CHANGE: new {REPO}#7")
        self.assertEqual(len(fake.sleeps), 2)

    def test_updated_and_closed_issues_end_wait(self):
        fake = Fake([{1: OLD, 2: OLD}, {1: NEW}])
        self.assertEqual(fake.run(), wait_queue.CHANGE)
        self.assertEqual(fake.lines[-1], f"CHANGE: closed {REPO}#2; updated {REPO}#1")

    def test_change_after_since_is_reported_at_once(self):
        fake = Fake([{1: OLD, 3: NEW}])
        since = wait_queue.parse_time("2026-12-04T06:05:00Z")
        self.assertEqual(fake.run(since=since), wait_queue.CHANGE)
        self.assertEqual(fake.lines[-1], f"CHANGE: updated {REPO}#3")
        self.assertEqual(fake.sleeps, [])

    def test_repeated_fetch_failures_are_not_an_empty_queue(self):
        error = subprocess.CalledProcessError(1, "gh")
        fake = Fake([error])
        self.assertEqual(fake.run(), wait_queue.FAILED)
        self.assertEqual(len(fake.sleeps), 2)

    def test_single_failure_resets_after_success(self):
        error = subprocess.CalledProcessError(1, "gh")
        fake = Fake([{1: OLD}, error, error, {1: OLD}, error, error, {1: NEW}])
        self.assertEqual(fake.run(deadline_after=10000), wait_queue.CHANGE)

    def test_deadline_in_the_past_still_fetches_once(self):
        fake = Fake([{1: OLD}])
        self.assertEqual(fake.run(deadline_after=-1), wait_queue.DEADLINE)
        self.assertEqual(fake.sleeps, [])

    def test_deadline_with_a_failed_last_fetch_is_a_failure(self):
        error = subprocess.CalledProcessError(1, "gh")
        fake = Fake([{1: OLD}, error])
        self.assertEqual(fake.run(deadline_after=300), wait_queue.FAILED)
        self.assertEqual(fake.lines[-1],
                         "FAILED: deadline reached, the last 1 fetches failed")

    def test_deadline_after_a_recovered_fetch_is_no_change(self):
        error = subprocess.CalledProcessError(1, "gh")
        fake = Fake([error, {1: OLD}])
        self.assertEqual(fake.run(deadline_after=300), wait_queue.DEADLINE)

    def test_max_wait_returns_before_the_deadline_after_a_last_fetch(self):
        fake = Fake([{1: OLD}])
        self.assertEqual(fake.run(deadline_after=3600, max_wait=540), wait_queue.WAITING)
        self.assertEqual(fake.sleeps, [300, 240])
        self.assertEqual(fake.lines[-1], "WAITING: no change yet, run the same command again")

    def test_max_wait_still_reports_a_change(self):
        fake = Fake([{1: OLD}, {1: NEW}])
        self.assertEqual(fake.run(deadline_after=3600, max_wait=540), wait_queue.CHANGE)
        self.assertEqual(fake.sleeps, [300])

    def test_deadline_wins_over_a_longer_max_wait(self):
        fake = Fake([{1: OLD}])
        self.assertEqual(fake.run(deadline_after=400, max_wait=540), wait_queue.DEADLINE)
        self.assertEqual(fake.sleeps, [300, 100])

    def test_max_wait_with_only_failed_fetches_is_a_failure(self):
        error = subprocess.CalledProcessError(1, "gh")
        fake = Fake([error])
        self.assertEqual(fake.run(deadline_after=3600, max_wait=200), wait_queue.FAILED)
        self.assertEqual(fake.sleeps, [200])
        self.assertEqual(fake.lines[-1], "FAILED: the last 2 fetches failed")

    def test_max_wait_after_a_recovered_fetch_is_waiting(self):
        error = subprocess.CalledProcessError(1, "gh")
        fake = Fake([error, {1: OLD}])
        self.assertEqual(fake.run(deadline_after=3600, max_wait=540), wait_queue.WAITING)

    def test_ignored_issue_alone_does_not_end_the_wait(self):
        for name, state in (("updated", {1: OLD, 9: NEW}), ("closed", {1: OLD})):
            with self.subTest(change=name):
                fake = Fake([{1: OLD, 9: OLD}, state])
                self.assertEqual(fake.run(ignored=[9]), wait_queue.DEADLINE)
                self.assertEqual(fake.lines, ["DEADLINE: no change"])

    def test_ignored_issue_changed_after_since_does_not_end_the_wait(self):
        fake = Fake([{1: OLD, 9: NEW}])
        since = wait_queue.parse_time("2026-12-04T06:05:00Z")
        self.assertEqual(fake.run(since=since, ignored=[9]), wait_queue.DEADLINE)

    def test_ignored_issue_is_named_with_another_change(self):
        # the ignored issue changes one poll before the other one
        fake = Fake([{1: OLD, 9: OLD}, {1: OLD, 9: NEW}, {1: NEW, 9: NEW}])
        self.assertEqual(fake.run(ignored=[9]), wait_queue.CHANGE)
        self.assertEqual(fake.lines[-1], f"CHANGE: updated {REPO}#1, {REPO}#9")
        self.assertEqual(len(fake.sleeps), 2)

    def test_ignored_issues_are_read_from_the_command_line(self):
        parse = wait_queue.parse_ignored
        self.assertEqual(parse(["9", "owner/repo#12"], [REPO]), {(REPO, 9), (REPO, 12)})
        self.assertEqual(parse(["owner/repo#9"], [REPO, "owner/other"]), {(REPO, 9)})
        for values, repos in ((["9"], [REPO, "owner/other"]),  # which repository?
                              (["owner/typo#9"], [REPO]), (["nine"], [REPO])):
            with self.subTest(values=values, repos=repos), self.assertRaises(ValueError):
                parse(values, repos)


if __name__ == "__main__":
    unittest.main()
