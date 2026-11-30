"""Three short Linux-only process groups for #2503; no Unreal/trace/attach."""
import ctypes
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

RECORDER = Path(__file__).parents[1] / 'record-command.py'


@unittest.skipUnless(sys.platform == 'linux', 'Linux kernel wait/proc metadata')
class RecordCommandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.started = time.monotonic()
        cls.evidence = {'groups': [], 'allOwnedProcessesGone': True}

    @classmethod
    def tearDownClass(cls):
        cls.evidence['totalSeconds'] = time.monotonic() - cls.started
        if os.environ.get('LUNDEN_RECORD_COMMAND_TEST_EVIDENCE'):
            Path(os.environ['LUNDEN_RECORD_COMMAND_TEST_EVIDENCE']).write_text(json.dumps(cls.evidence, indent=2) + '\n')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.processes = []
        self.addCleanup(self.cleanup_wrappers)

    def cleanup_wrappers(self):
        for child in self.processes:
            if child.returncode is None:
                child.kill()
                child.communicate(timeout=3)

    def launch(self, name, source):
        result = self.root / (name + '.json')
        command = [sys.executable, str(RECORDER), '--result', str(result),
                   '--log', str(self.root / (name + '.log')), '--cwd', str(self.root),
                   '--', sys.executable, '-c', source]
        child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, start_new_session=True)
        self.processes.append(child)
        return child, result

    def wait(self, process):
        until = time.monotonic() + 5
        while time.monotonic() < until:
            status = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
            if status is not None:
                pid, raw = os.waitpid(process.pid, os.WNOHANG)
                self.assertEqual(pid, process.pid)
                process.returncode = os.waitstatus_to_exitcode(raw)
                stdout, stderr = process.communicate(timeout=1)
                self.assertFalse(stderr, stderr)
                return {'pid': pid, 'waitidCode': status.si_code, 'waitidStatus': status.si_status,
                        'rawWaitpidStatus': raw, 'returncode': process.returncode}
            time.sleep(.01)
        self.fail('Owned process exceeded the five-second test bound')

    def preserve(self, name, result, outer):
        record = json.loads(result.read_text())
        pids = [outer['pid'], record['child']['pid']]
        gone = {str(pid): not Path('/proc', str(pid)).exists() for pid in pids}
        self.evidence['groups'].append({'case': name, 'receipt': record, 'outerRawWait': outer,
                                       'ownedPidsGone': gone})
        self.evidence['allOwnedProcessesGone'] &= all(gone.values())
        self.assertTrue(all(gone.values()), gone)
        self.assertIsNone(record['callerToolExitCode'])
        return record

    def test_01_normal_zero_and_failure_seven(self):
        for code in (0, 7):
            child, result = self.launch('exit' + str(code), f'print("child{code}");raise SystemExit({code})')
            outer = self.wait(child)
            record = self.preserve('normal-exit-' + str(code), result, outer)
            self.assertEqual(outer['returncode'], code)
            self.assertTrue(record['completed'])
            self.assertEqual(record['actualChildExitCode'], code)
            self.assertEqual(record['waitid']['si_code'], os.CLD_EXITED)
            self.assertEqual(record['waitpid']['rawStatus'], code << 8)
            self.assertEqual(record['wrapperIntendedExitCode'], code)
            self.assertIsNone(record['wrapperSignal'])
        # A second invocation cannot replace an earlier receipt or its log.
        before = result.read_bytes()
        duplicate = subprocess.run(child.args, capture_output=True, timeout=3)
        self.assertEqual(duplicate.returncode, 2)
        self.assertEqual(result.read_bytes(), before)

    def test_02_exit143_is_not_a_sigterm_death(self):
        cases = [('exit143', 'raise SystemExit(143)'),
                 ('self-term', 'import os,signal;os.kill(os.getpid(),signal.SIGTERM)')]
        records = []
        for name, source in cases:
            child, result = self.launch(name, source)
            outer = self.wait(child)
            self.assertEqual(outer['returncode'], 143)
            records.append(self.preserve(name, result, outer))
        exited, signalled = records
        self.assertEqual(exited['waitid']['si_code'], os.CLD_EXITED)
        self.assertEqual(exited['waitpid']['rawStatus'], 143 << 8)
        self.assertEqual(exited['actualChildExitCode'], 143)
        self.assertTrue(exited['waitpid']['exitedNormally'])
        self.assertEqual(signalled['waitid']['si_code'], os.CLD_KILLED)
        self.assertEqual(signalled['waitpid']['rawStatus'], signal.SIGTERM)
        self.assertEqual(signalled['actualChildExitCode'], -signal.SIGTERM)
        self.assertTrue(signalled['waitpid']['signalled'])

    def test_03_wrapper_sigterm_leaves_child_unknown(self):
        # Scoped to this test process, restored below: adopt and reap only our
        # short-lived orphan after intentionally terminating our wrapper.
        libc = ctypes.CDLL(None, use_errno=True)
        previous = ctypes.c_int()
        self.assertEqual(libc.prctl(37, ctypes.byref(previous), 0, 0, 0), 0)
        self.assertEqual(libc.prctl(36, 1, 0, 0, 0), 0)
        child_pid = None
        try:
            wrapper, result = self.launch('wrapper-term', 'import time;time.sleep(1)')
            until = time.monotonic() + 3
            while time.monotonic() < until:
                if result.exists():
                    running = json.loads(result.read_text())
                    if running['phase'] == 'running':
                        child_pid = running['child']['pid']
                        break
                time.sleep(.01)
            else:
                self.fail('Wrapper did not publish its running receipt')
            os.kill(wrapper.pid, signal.SIGTERM)  # Exact owned wrapper, never a process group.
            outer = self.wait(wrapper)
            self.assertEqual(outer['waitidCode'], os.CLD_KILLED)
            self.assertEqual(outer['rawWaitpidStatus'], signal.SIGTERM)
            until = time.monotonic() + 3
            while time.monotonic() < until:
                pid, raw = os.waitpid(child_pid, os.WNOHANG)
                if pid:
                    self.assertEqual(raw, 0)  # Child self-finished; recorder did not signal it.
                    break
                time.sleep(.01)
            else:
                self.fail('Own short-lived child did not self-finish')
            record = self.preserve('wrapper-term-unknown-child', result, outer)
            self.assertFalse(record['completed'])
            self.assertEqual(record['phase'], 'interrupted')
            self.assertEqual(record['wrapperSignal']['signal'], signal.SIGTERM)
            self.assertEqual(record['wrapperSignal']['sender'], 'unknown')
            self.assertIsNone(record['actualChildExitCode'])
            self.assertIsNone(record['waitpid'])
            self.assertIsNone(record['wrapperIntendedExitCode'])
        finally:
            if child_pid is not None:
                try:
                    pid, raw = os.waitpid(child_pid, os.WNOHANG)
                    if not pid:
                        os.kill(child_pid, signal.SIGKILL)
                        os.waitpid(child_pid, 0)
                except ChildProcessError:
                    pass
            self.assertEqual(libc.prctl(36, previous.value, 0, 0, 0), 0)


if __name__ == '__main__':
    unittest.main()
