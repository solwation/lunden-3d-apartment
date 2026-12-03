"""#2467: Linux editor failures must never be reported as a successful Unreal check."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("linux_runner", Path(__file__).parents[1] / "run-linux.py")
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


def process_has_stopped(pid):
    # Reaping can remove /proc entries during open/read, not just before exists().
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except (FileNotFoundError, ProcessLookupError):
        return True
    return state == "Z"


@unittest.skipUnless(sys.platform == "linux", "Linux-only runner and process supervision")
class LinuxRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.engine = self.root / "engine"
        self.editor = self.engine / "Engine/Binaries/Linux/UnrealEditor"
        self.editor.parent.mkdir(parents=True)
        self.editor.touch()
        version = self.engine / "Engine/Build/Build.version"
        version.parent.mkdir(parents=True)
        version.write_text(json.dumps({"MajorVersion": 5, "MinorVersion": 8, "PatchVersion": 4}))
        self.project = self.root / "project"
        self.project.mkdir()
        (self.project / "ENGINE_VERSION").write_text("5.8.4\n")
        (self.project / "Config").mkdir()
        (self.project / "Config/DefaultEngine.ini").write_text("[Retained]\nValue=from-project\n")
        self.script = self.root / "check.py"
        self.script.write_text("pass\n")
        self.patch_project = patch.object(runner, "PROJECT", self.project)
        self.patch_project.start()
        self.addCleanup(self.patch_project.stop)
        self.patch_settings = patch.object(runner, "SETTINGS", self.root / "absent-settings.json")
        self.patch_settings.start()
        self.addCleanup(self.patch_settings.stop)
        self.patch_guard = patch.object(runner, "ZEN_GUARD", self.root / "zen.lock")
        self.patch_guard.start()
        self.addCleanup(self.patch_guard.stop)
        self.arguments = ["--engine-root", str(self.engine), "--data-dir", str(self.root / "data")]

    def invoke(self, mode, *, exit_code=0, log="Normal log", report=None):
        def engine_process(command, env, timeout, **kwargs):
            path = Path(next(a.split("=", 1)[1] for a in command if a.startswith("-abslog=")))
            if log is not None:
                path.write_text(log)
            if report is not None:
                directory = path.parent / "automation"
                directory.mkdir()
                (directory / "index.json").write_text("\ufeff" + json.dumps(report))
            return exit_code
        with patch.object(runner, "editor_slot", return_value=runner.contextlib.nullcontext()), \
                patch.object(runner, "run_process", side_effect=engine_process):
            return runner.main(self.arguments + mode)

    def test_capture_helper_keeps_windows_command_and_checks_original(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock
        spec = importlib.util.spec_from_file_location("viewport_capture", Path(__file__).with_name("viewport_capture.py"))
        capture = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(capture)
        fake = SimpleNamespace(log=MagicMock(), SystemLibrary=SimpleNamespace(execute_console_command=MagicMock()))
        target = self.root / "native.png"
        with patch.dict(sys.modules, {"unreal": fake}), patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(capture.request("game", target, "pc"))
            self.assertEqual(fake.SystemLibrary.execute_console_command.call_args.args,
                             ("game", f'shot filename="{target}" -nosuffix', "pc"))
        with patch.dict(sys.modules, {"unreal": fake}), patch.dict(os.environ, {"LUNDEN_VIEWPORT_SIZE": "640x360"}):
            self.assertEqual(capture.request("game", target, "pc"), (640, 360))
            self.assertEqual(fake.SystemLibrary.execute_console_command.call_args.args,
                             ("game", f'HighResShot 640x360 filename="{target}"', "pc"))
        original = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 1526, 910)
        target.write_bytes(original)
        with self.assertRaisesRegex(RuntimeError, "expected 640x360, actual PNG 1526x910"):
            capture.verify(target, (640, 360))
        self.assertEqual(target.read_bytes(), original)

    def test_native_png_dimensions_preserve_exit_and_original(self):
        path = self.project / "Saved/Automation/control.png"
        path.parent.mkdir(parents=True)
        trace = 'LogCore: Display: Tracing Screenshot "control" taken with size: 1526 x 910'
        def engine_process(command, env, timeout, **kwargs):
            path.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 1526, 910))
            Path(next(a.split("=", 1)[1] for a in command if a.startswith("-abslog="))).write_text(trace)
            return 0
        with patch.object(runner, "editor_slot", return_value=runner.contextlib.nullcontext()), \
                patch.object(runner, "run_process", side_effect=engine_process):
            self.assertEqual(runner.main(self.arguments + ["--render", "python", str(self.script)]), 1)
        result = json.loads(next((self.root / "data/runs").glob("*/result.json")).read_text())
        self.assertEqual(result["exitCode"], 0)
        self.assertFalse(result["passed"])
        self.assertIn(str(path), result["screenshotErrors"][0])
        self.assertIn("expected 640x360, actual PNG 1526x910", result["screenshotErrors"][0])
        self.assertEqual(result["screenshots"][0]["actual"], [1526, 910])
        self.assertTrue(path.is_file())

    def test_old_png_is_not_evidence_for_current_trace(self):
        path = self.project / "Saved/Screenshots/old.png"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 640, 360))
        self.assertEqual(self.invoke(["--render", "python", str(self.script)]), 0)
        result = json.loads(max((self.root / "data/runs").glob("*/result.json")).read_text())
        self.assertEqual(result["screenshotCheck"], "no-screenshots")
        self.assertFalse(result["screenshots"])
        self.assertEqual(self.invoke(["--render", "python", str(self.script)],
            log='Tracing Screenshot "old" taken with size: 640 x 360'), 1)
        result = json.loads(max((self.root / "data/runs").glob("*/result.json")).read_text())
        self.assertFalse(result["screenshots"])
        self.assertIn("no new or changed original PNG", result["screenshotErrors"][0])

    def test_duplicate_basenames_need_an_exact_native_path(self):
        paths = [self.root / directory / "same.png" for directory in ("a", "b")]
        for path, size in zip(paths, ((640, 360), (1526, 910))):
            path.parent.mkdir()
            path.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", *size))
        roots = [p.parent for p in paths]
        shots, errors = runner.native_screenshots('Tracing Screenshot "same" taken with size: 640 x 360', roots, {}, (640, 360))
        self.assertFalse(shots)
        self.assertIn("ambiguous original PNG paths", errors[0])
        for path in paths:
            self.assertIn(str(path), errors[0])
        # A full native path chooses only its exact original, including extensionless traces.
        for name in (str(paths[0]), str(paths[0].with_suffix(""))):
            shots, errors = runner.native_screenshots(f'Tracing Screenshot "{name}" taken with size: 640 x 360', roots, {}, (640, 360))
            self.assertEqual(errors, [])
            self.assertEqual([shot["path"] for shot in shots], [str(paths[0])])

    def test_changed_native_png_uses_explicit_capture_target(self):
        path = self.root / "custom-shots/small.png"
        path.parent.mkdir()
        path.write_bytes(b"old evidence")
        before = runner.screenshot_snapshot([path.parent])
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 320, 200))
        content = ('LUNDEN_VIEWPORT_TARGET ' + json.dumps({"path": str(path), "size": [320, 200]}) +
                   '\nTracing Screenshot "small" taken with size: 320 x 200')
        shots, errors = runner.native_screenshots(content, [path.parent], before, (640, 360))
        self.assertEqual(errors, [])
        self.assertEqual(shots[0]["expected"], [320, 200])
        self.assertEqual(shots[0]["actual"], [320, 200])
        self.assertEqual(runner.render_size("800x450"), (800, 450))
        for invalid in ("0x360", "640x-1", "16385x360", "640,360"):
            with self.assertRaises(runner.argparse.ArgumentTypeError):
                runner.render_size(invalid)

    def test_wrong_engine_never_starts_editor(self):
        (self.project / "ENGINE_VERSION").write_text("5.8.3")
        with patch.object(runner, "run_process") as process:
            self.assertEqual(runner.main(self.arguments + ["check"]), 3)
            process.assert_not_called()

    def test_zero_exit_with_python_error_fails(self):
        self.assertEqual(self.invoke(["python", str(self.script)], log="LogPython: Error: script failed"), 1)

    def test_timeout_records_failed_result(self):
        with patch.object(runner, "editor_slot", return_value=runner.contextlib.nullcontext()), \
                patch.object(runner, "run_process", side_effect=runner.subprocess.TimeoutExpired("editor", 1)):
            self.assertEqual(runner.main(self.arguments + ["python", str(self.script)]), 1)
        result = json.loads(next((self.root / "data/runs").glob("*/result.json")).read_text())
        self.assertEqual(result["exitCode"], 124)
        self.assertTrue(result["timedOut"])
        self.assertFalse(result["passed"])

    def test_exited_editor_does_not_leave_resistant_worker(self):
        pid_file = self.root / "worker.pid"
        child = ("import os,signal,time;from pathlib import Path;"
                 "signal.signal(signal.SIGTERM,signal.SIG_IGN);"
                 f"Path({str(pid_file)!r}).write_text(str(os.getpid()));time.sleep(30)")
        parent = ("import subprocess,sys,time;from pathlib import Path;"
                  f"subprocess.Popen([sys.executable,'-c',{child!r}],start_new_session=True);"
                  f"p=Path({str(pid_file)!r});\nwhile not p.exists():time.sleep(.01)")
        try:
            with patch.object(runner, "STOP_GRACE_SECONDS", 0.1):
                self.assertEqual(runner.run_process([sys.executable, "-c", parent], os.environ.copy(), 5), 0)
            pid = int(pid_file.read_text())
            # An orphan can remain briefly as a zombie until PID1 reaps it, but must not run.
            for _ in range(100):
                if process_has_stopped(pid):
                    break
                runner.time.sleep(0.01)
            else:
                self.fail("Worker survived editor exit and process-group cleanup")
        finally:
            if pid_file.exists():
                try:
                    os.kill(int(pid_file.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def supervisor(self, editor_code, *, timeout=5, mode=None, render=False, data=None, stdin=None, sighup=None):
        self.editor.write_text("#!" + sys.executable + "\n" + editor_code)
        self.editor.chmod(0o755)
        program = self.root / "supervisor.py"
        sighup_setup = f"signal.signal(signal.SIGHUP,{int(sighup)!r})\n" if sighup is not None else ""
        program.write_text(
            "import importlib.util,signal,sys\nfrom pathlib import Path\n"
            "from types import SimpleNamespace\nfrom unittest.mock import patch\n"
            + sighup_setup
            + f"s=importlib.util.spec_from_file_location('runner',{str(Path(runner.__file__).resolve())!r})\n"
            "r=importlib.util.module_from_spec(s);s.loader.exec_module(r)\n"
            f"r.PROJECT=Path({str(self.project)!r});r.SETTINGS=Path({str(self.root / 'absent.json')!r})\n"
            f"r.ZEN_GUARD=Path({str(self.root / 'zen.lock')!r})\n"
            "r.STOP_GRACE_SECONDS=.1\n"
            f"with patch.object(r.Path,'home',return_value=Path({str(self.root)!r})), "
            "patch.object(r.os,'uname',return_value=SimpleNamespace(release='linux')):\n"
            f" sys.exit(r.main({self.arguments + (['--data-dir', str(data)] if data else []) + ['--timeout', str(timeout)] + (['--render'] if render else []) + (mode or ['python', str(self.script)])!r}))\n")
        return subprocess.Popen([sys.executable, str(program)], stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def test_different_data_dirs_cannot_launch_a_second_editor_or_take_a_slot(self):
        ready, release = self.root / "ready", self.root / "release"
        editor = ("import sys,time\nfrom pathlib import Path\n"
                  "Path(next(a.split('=',1)[1] for a in sys.argv if a.startswith('-abslog='))).write_text('Normal log')\n"
                  f"Path({str(ready)!r}).touch()\n"
                  f"while not Path({str(release)!r}).exists():time.sleep(.01)\n")
        first = self.supervisor(editor)
        try:
            deadline = runner.time.monotonic() + 5
            while not ready.exists():
                self.assertLess(runner.time.monotonic(), deadline)
                runner.time.sleep(.01)
            marker = (runner.ZEN_GUARD / "owner.json").read_bytes()
            second = self.supervisor(editor, data=self.root / "other-data")
            stdout, stderr = second.communicate(timeout=5)
            self.assertEqual(second.returncode, 1, (stdout, stderr))
            blocked = json.loads(next((self.root / "other-data/runs").glob("*/result.json")).read_text())
            self.assertFalse(blocked["zenGuard"]["acquired"])
            self.assertFalse(blocked["passed"])
            self.assertIn("No editor started", blocked["error"])
            self.assertEqual((runner.ZEN_GUARD / "owner.json").read_bytes(), marker)
            self.assertEqual(len(list((self.root / ".local/state/lunden-editor-slots").glob("slot-*"))), 1)
            self.assertIsNone(first.poll())
            release.touch()
            stdout, stderr = first.communicate(timeout=5)
            self.assertEqual(first.returncode, 0, (stdout, stderr))
            self.assertFalse(runner.ZEN_GUARD.exists())
            third = self.supervisor(editor, data=self.root / "other-data")
            stdout, stderr = third.communicate(timeout=5)
            self.assertEqual(third.returncode, 0, (stdout, stderr))
        finally:
            release.touch()
            if first.poll() is None:
                first.terminate()
                first.communicate(timeout=5)

    def test_waiters_take_the_guard_in_ticket_order(self):
        import threading
        runner.ZEN_POLL_SECONDS = 0.02
        self.addCleanup(setattr, runner, "ZEN_POLL_SECONDS", 1.0)
        order, threads = [], []
        def waiter(name):
            with runner.zen_guard(name, None, {}, wait_seconds=10):
                order.append(name)
                time.sleep(0.05)
        with runner.zen_guard("holder", None, {}):
            for name in ("first", "second", "third"):
                thread = threading.Thread(target=waiter, args=(name,))
                thread.start()
                threads.append(thread)
                time.sleep(0.15)
        for thread in threads:
            thread.join(10)
        self.assertEqual(order, ["first", "second", "third"])
        self.assertFalse(runner.ZEN_GUARD.exists())
        self.assertEqual(list(runner.zen_queue_dir().glob("*.ticket")), [])

    def test_abandoned_ticket_is_removed_but_live_guard_is_kept(self):
        runner.ZEN_POLL_SECONDS = 0.02
        self.addCleanup(setattr, runner, "ZEN_POLL_SECONDS", 1.0)
        queue = runner.zen_queue_dir()
        queue.mkdir()
        dead = queue / f"{1:020d}-999999.ticket"
        dead.write_text("999999 1\n")
        state = {}
        with runner.zen_guard("holder", None, state):
            marker = (runner.ZEN_GUARD / "owner.json").read_bytes()
            with self.assertRaisesRegex(RuntimeError, "guard is occupied"):
                with runner.zen_guard("waiter", None, {}, wait_seconds=0.2):
                    self.fail("Live guard must not be taken")
            self.assertEqual((runner.ZEN_GUARD / "owner.json").read_bytes(), marker)
        self.assertFalse(dead.exists())
        self.assertEqual(list(queue.glob("*.ticket")), [])

    def test_non_waiting_call_does_not_jump_a_live_queue(self):
        queue = runner.zen_queue_dir()
        queue.mkdir()
        ahead = queue / f"{1:020d}-{os.getpid()}.ticket"
        ahead.write_text(f"{os.getpid()} {runner.process_start_ticks(os.getpid())}\n")
        with self.assertRaisesRegex(RuntimeError, "guard is occupied"):
            with runner.zen_guard("late", None, {}):
                self.fail("A non-waiting call must not pass a live queued caller")
        self.assertTrue(ahead.exists())
        self.assertFalse(runner.ZEN_GUARD.exists())

    def test_cancelled_waiter_stops_queueing_and_leaves_no_ticket(self):
        runner.ZEN_POLL_SECONDS = 0.02
        self.addCleanup(setattr, runner, "ZEN_POLL_SECONDS", 1.0)
        with runner.zen_guard("holder", None, {}):
            started = time.monotonic()
            with self.assertRaises(runner.RunCancelled):
                with runner.zen_guard("waiter", None, {}, wait_seconds=30, cancelled=[15]):
                    self.fail("A cancelled waiter must not take the guard")
            self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(list(runner.zen_queue_dir().glob("*.ticket")), [])

    def test_unknown_cleanup_keeps_guard_and_cannot_delete_another_owner(self):
        state = {}
        with runner.zen_guard("test owner", self.root / "data", state):
            state["cleanupConfirmed"] = False
        self.assertTrue(runner.ZEN_GUARD.is_dir())
        marker = (runner.ZEN_GUARD / "owner.json").read_bytes()
        with self.assertRaisesRegex(RuntimeError, "guard is occupied"):
            with runner.zen_guard("another owner", self.root / "other-data", {}):
                self.fail("An unsafe editor launch would be allowed")
        self.assertEqual((runner.ZEN_GUARD / "owner.json").read_bytes(), marker)

    def test_cleanup_error_does_not_mark_native_cleanup_confirmed(self):
        state = {}
        with patch.object(runner, "stop_children", side_effect=RuntimeError("cleanup failed")):
            with self.assertRaisesRegex(RuntimeError, "cleanup failed"):
                runner.run_process([sys.executable, "-c", "pass"], os.environ.copy(), 5, cleanup_state=state)
        self.assertFalse(state["cleanupConfirmed"])

    def test_killed_supervisor_leaves_guard_and_blocks_stale_recovery(self):
        ready, release = self.root / "ready", self.root / "release"
        editor = ("import os,sys,time\nfrom pathlib import Path\n"
                  "Path(next(a.split('=',1)[1] for a in sys.argv if a.startswith('-abslog='))).write_text('Normal log')\n"
                  f"Path({str(ready)!r}).write_text(str(os.getpid()))\n"
                  f"end=time.monotonic()+5\nwhile not Path({str(release)!r}).exists() and time.monotonic()<end:time.sleep(.01)\n"
                  # Pipe EOF may arrive before the child becomes a zombie or is reaped.
                  "os.close(1)\nos.close(2)\n"
                  "time.sleep(.15)\n")
        first = self.supervisor(editor)
        try:
            deadline = runner.time.monotonic() + 5
            while not ready.exists():
                self.assertLess(runner.time.monotonic(), deadline)
                runner.time.sleep(.01)
            first.kill()  # Only this test's exact own supervisor, never the child/group.
            first.wait(timeout=2)
            self.assertEqual(first.returncode, -signal.SIGKILL)
            self.assertTrue(runner.ZEN_GUARD.is_dir())
            second = self.supervisor(editor, data=self.root / "other-data")
            stdout, stderr = second.communicate(timeout=5)
            self.assertEqual(second.returncode, 1, (stdout, stderr))
            pending = json.loads(next((self.root / "data/runs").glob("*/result.json")).read_text())
            self.assertFalse(pending["completed"])
            self.assertFalse(pending["passed"])
            self.assertTrue(runner.ZEN_GUARD.is_dir())
        finally:
            release.touch()
            if first.poll() is None:
                first.kill()
            first.communicate(timeout=6)
        pid = int(ready.read_text())
        deadline = runner.time.monotonic() + 5
        while not process_has_stopped(pid):
            self.assertLess(runner.time.monotonic(), deadline, f"Test editor {pid} did not exit after release")
            runner.time.sleep(.01)

    def test_process_stop_read_handles_reaping_but_rejects_live_or_unreadable(self):
        for error in (FileNotFoundError(), ProcessLookupError()):
            with self.subTest(error=type(error).__name__), patch.object(Path, "read_text", side_effect=error):
                self.assertTrue(process_has_stopped(123))
        for state in ("Z", "R", "S"):
            with self.subTest(state=state), patch.object(Path, "read_text", return_value=f"123 (own child) {state} 0"):
                self.assertEqual(process_has_stopped(123), state == "Z")
        with patch.object(Path, "read_text", side_effect=PermissionError("unreadable")):
            with self.assertRaises(PermissionError):
                process_has_stopped(123)

    def test_real_zero_exit_shader_failure_is_rejected_in_both_modes(self):
        # Actual UE5.8.4 diagnostics from #2421, 20261127T215602997730-2566723.
        fallback = ("[2026.11.27-22.01.21:628][  0]LogShaderCompilers: Warning: Failed to compile Material "
                    "/Game/Lunden/Lighting/M_LundenPrecipitation.M_LundenPrecipitation for platform "
                    "SF_VULKAN_SM5, Default Material will be used in game.")
        compiler = "\t/Engine/Generated/Material.ush:3828:15: error: redefinition of 'offset' with a different type: 'float' vs 'float2'"
        cases = ((fallback + "\n" + compiler, True), (compiler, False), (fallback, False))
        for index, (diagnostic, render) in enumerate(cases):
            with self.subTest(diagnostic=diagnostic, render=render):
                mode = ["tests"] if index == 2 else ["python", str(self.script)]
                editor = ("import json,sys\nfrom pathlib import Path\n"
                          f"text={diagnostic!r}\nprint(text,flush=True)\n"
                          "Path(next(a.split('=',1)[1] for a in sys.argv if a.startswith('-abslog='))).write_text(text)\n"
                          "report=next((a.split('=',1)[1] for a in sys.argv if a.startswith('-ReportExportPath=')),None)\n"
                          "if report:\n p=Path(report);p.mkdir();(p/'index.json').write_text(json.dumps({'succeeded':1,'failed':0,'notRun':0}))\n")
                p = self.supervisor(editor, mode=mode, render=render)
                stdout, stderr = p.communicate(timeout=10)
                self.assertEqual(p.returncode, 1, (stdout, stderr))
                result = json.loads(max((self.root / "data/runs").glob("*/result.json")).read_text())
                self.assertEqual(result["exitCode"], 0)  # Preserve the actual native exit.
                self.assertFalse(result["passed"])
                self.assertTrue(result["completed"])
                self.assertTrue(result["logErrors"])
                self.assertFalse(list((self.root / ".local/state/lunden-editor-slots").glob("slot-*")))

    def test_shader_cache_warnings_do_not_reject_success(self):
        log = ("LogShaderCompilers: Warning: Shader cache unavailable; compiling locally.\n"
               "LogMaterial: Warning: Missing cached shadermap, compiling.\n"
               "LogShaderCompilers: Warning: Shader compiler error: cache miss, retrying cache lookup.\n"
               "LogShaderCompilers: Display: Finished compiling Material, 0 errors.\n")
        self.assertEqual(self.invoke(["python", str(self.script)], log=log), 0)
        self.assertEqual(self.invoke(["tests"], log=log, report={"succeeded": 1, "failed": 0, "notRun": 0}), 0)

    def test_adopted_worker_cannot_forward_cleanup_term_to_supervisor(self):
        # The old cleanup reproducibly died with -SIGTERM before result.json.
        child = ("import os,signal,time;"
                 "signal.signal(signal.SIGTERM,lambda *_: (os.kill(os.getppid(),signal.SIGTERM),exit(0)));"
                 "print('ready',flush=True);time.sleep(30)")
        editor = ("import subprocess,sys\nfrom pathlib import Path\n"
                  "log=Path(next(a.split('=',1)[1] for a in sys.argv if a.startswith('-abslog=')))\n"
                  "log.write_text('Commandlet finished execution (result 0)')\n"
                  f"c=subprocess.Popen([sys.executable,'-c',{child!r}],start_new_session=True,stdout=subprocess.PIPE,text=True)\n"
                  "assert c.stdout.readline().strip()=='ready'\n")
        p = self.supervisor(editor)
        stdout, stderr = p.communicate(timeout=10)
        self.assertEqual(p.returncode, 0, (stdout, stderr))
        result = json.loads(next((self.root / "data/runs").glob("*/result.json")).read_text())
        self.assertTrue(result["completed"])
        self.assertTrue(result["passed"])
        self.assertEqual(result["exitCode"], 0)

    def test_external_cancellation_records_failure_and_releases_slot(self):
        pid_file = self.root / "editor.pid"
        editor = ("import os,signal,sys,time\nfrom pathlib import Path\n"
                  "signal.signal(signal.SIGTERM,signal.SIG_IGN)\n"
                  "Path(next(a.split('=',1)[1] for a in sys.argv if a.startswith('-abslog='))).write_text('Normal log')\n"
                  f"Path({str(pid_file)!r}).write_text(str(os.getpid()))\n"
                  "time.sleep(30)\n")
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with self.subTest(signal=sig):
                pid_file.unlink(missing_ok=True)
                p = self.supervisor(editor, sighup=signal.SIG_DFL)
                try:
                    deadline = runner.time.monotonic() + 5
                    while not pid_file.exists():
                        self.assertLess(runner.time.monotonic(), deadline)
                        runner.time.sleep(.01)
                    editor_pid = int(pid_file.read_text())
                    pending = json.loads(max((self.root / "data/runs").glob("*/result.json")).read_text())
                    self.assertFalse(pending["completed"])
                    self.assertFalse(pending["passed"])
                    os.kill(p.pid, sig)
                    stdout, stderr = p.communicate(timeout=10)
                    self.assertEqual(p.returncode, 128 + sig, (stdout, stderr))
                    results = [json.loads(path.read_text()) for path in (self.root / "data/runs").glob("*/result.json")]
                    result = next(r for r in results if r.get("signal") == sig)
                    self.assertTrue(result["completed"])
                    self.assertFalse(result["passed"])
                    self.assertEqual(result["exitCode"], 128 + sig)
                    self.assertFalse(Path(f"/proc/{editor_pid}").exists())
                    self.assertFalse(list((self.root / ".local/state/lunden-editor-slots").glob("slot-*")))
                    self.assertFalse(runner.ZEN_GUARD.exists())
                finally:
                    if p.poll() is None:
                        p.kill()
                        p.communicate()

    def test_ignored_sighup_is_preserved_across_run(self):
        ready, release = self.root / "ready", self.root / "release"
        editor = ("import sys,time\nfrom pathlib import Path\n"
                  "Path(next(a.split('=',1)[1] for a in sys.argv if a.startswith('-abslog='))).write_text('Normal log')\n"
                  f"Path({str(ready)!r}).touch()\n"
                  f"while not Path({str(release)!r}).exists():time.sleep(.01)\n")
        p = self.supervisor(editor, sighup=signal.SIG_IGN)
        try:
            deadline = runner.time.monotonic() + 5
            while not ready.exists():
                self.assertLess(runner.time.monotonic(), deadline)
                runner.time.sleep(.01)
            os.kill(p.pid, signal.SIGHUP)
            runner.time.sleep(.15)
            self.assertIsNone(p.poll())
            release.touch()
            stdout, stderr = p.communicate(timeout=10)
            self.assertEqual(p.returncode, 0, (stdout, stderr))
            result = json.loads(next((self.root / "data/runs").glob("*/result.json")).read_text())
            self.assertTrue(result["completed"])
            self.assertTrue(result["passed"])
            self.assertEqual(result["exitCode"], 0)
            self.assertIsNone(result["signal"])
        finally:
            release.touch()
            if p.poll() is None:
                p.kill()
                p.communicate()

    def test_editor_and_detached_daemon_do_not_inherit_caller_stdin(self):
        service = self.editor.with_name("UnrealTraceServer")
        shutil.copy2(sys.executable, service)
        editor_stdin = self.root / "editor-stdin.txt"
        daemon_info = self.root / "daemon-stdin.json"
        daemon = ("import json,os,time\nfrom pathlib import Path\n"
                  f"Path({str(daemon_info)!r}).write_text(json.dumps("
                  "{'pid':os.getpid(),'fd0':os.readlink('/proc/self/fd/0')}))\n"
                  "time.sleep(30)\n")
        editor = ("import os,subprocess,sys,time\nfrom pathlib import Path\n"
                  "Path(next(a.split('=',1)[1] for a in sys.argv if a.startswith('-abslog='))).write_text('Normal log')\n"
                  "assert sys.stdin.read() == ''\n"
                  f"Path({str(editor_stdin)!r}).write_text(os.readlink('/proc/self/fd/0'))\n"
                  f"subprocess.Popen([{str(service)!r},'-c',{daemon!r},'fork','--sponsor='+str(os.getpid())],"
                  "start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)\n"
                  f"p=Path({str(daemon_info)!r})\nwhile not p.exists():time.sleep(.01)\n")
        read_fd, write_fd = os.pipe()
        p = None
        try:
            p = self.supervisor(editor, stdin=read_fd)
            os.close(read_fd)
            read_fd = None
            stdout, stderr = p.communicate(timeout=10)
            self.assertEqual(p.returncode, 0, (stdout, stderr))
            self.assertEqual(editor_stdin.read_text(), "/dev/null")
            info = json.loads(daemon_info.read_text())
            self.assertEqual(info["fd0"], "/dev/null")
            self.assertTrue(Path(f"/proc/{info['pid']}").exists())
        finally:
            if read_fd is not None:
                os.close(read_fd)
            os.close(write_fd)
            if p is not None and p.poll() is None:
                p.kill()
                p.communicate()
            if daemon_info.exists():
                daemon_pid = json.loads(daemon_info.read_text())["pid"]
                try:
                    os.kill(daemon_pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                deadline = runner.time.monotonic() + 5
                while not process_has_stopped(daemon_pid) and runner.time.monotonic() < deadline:
                    runner.time.sleep(.01)

    def test_cleanup_failure_still_records_failed_result(self):
        with patch.object(runner, "editor_slot", return_value=runner.contextlib.nullcontext()), \
                patch.object(runner, "run_process", side_effect=RuntimeError("cleanup failed")):
            self.assertEqual(runner.main(self.arguments + ["python", str(self.script)]), 1)
        result = json.loads(next((self.root / "data/runs").glob("*/result.json")).read_text())
        self.assertTrue(result["completed"])
        self.assertFalse(result["passed"])
        self.assertEqual(result["error"], "cleanup failed")

    def test_preexisting_service_is_not_an_invocation_child(self):
        foreign = subprocess.Popen([sys.executable, "-c", "import time;time.sleep(30)"], start_new_session=True)
        try:
            self.assertEqual(runner.run_process([sys.executable, "-c", "pass"], os.environ.copy(), 5), 0)
            self.assertIsNone(foreign.poll())
        finally:
            foreign.kill()
            foreign.wait()

    def test_owner_managed_daemon_uses_identity_and_sponsor_contract(self):
        # A real detached executable at the exact engine service path, not a name
        # match. Its owner/sponsor is responsible for its shared-service lifetime.
        service = self.editor.with_name("UnrealTraceServer")
        shutil.copy2(sys.executable, service)
        pid_file = self.root / "daemon.pid"
        daemon = f"import os,time;from pathlib import Path;Path({str(pid_file)!r}).write_text(str(os.getpid()));time.sleep(30)"
        editor = ("import os,subprocess,sys,time\nfrom pathlib import Path\n"
                  f"subprocess.Popen([{str(service)!r},'-c',{daemon!r},'fork','--sponsor='+str(os.getpid())],start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)\n"
                  f"p=Path({str(pid_file)!r})\nwhile not p.exists():time.sleep(.01)\n")
        self.editor.write_text("#!" + sys.executable + "\n" + editor)
        self.editor.chmod(0o755)
        try:
            with patch.object(runner, "STOP_GRACE_SECONDS", .1):
                self.assertEqual(runner.run_process([str(self.editor)], os.environ.copy(), 5), 0)
            self.assertTrue(Path(f"/proc/{int(pid_file.read_text())}").exists())
        finally:
            if pid_file.exists():
                pid = int(pid_file.read_text())
                try:
                    os.kill(pid, signal.SIGKILL)
                    os.waitpid(pid, 0)
                except ProcessLookupError:
                    pass

    def test_daemon_name_without_matching_sponsor_is_cleaned(self):
        service = self.editor.with_name("UnrealTraceServer")
        shutil.copy2(sys.executable, service)
        pid_file = self.root / "daemon.pid"
        daemon = f"import os,time;from pathlib import Path;Path({str(pid_file)!r}).write_text(str(os.getpid()));time.sleep(30)"
        editor = ("import subprocess,time\nfrom pathlib import Path\n"
                  f"subprocess.Popen([{str(service)!r},'-c',{daemon!r},'fork','--sponsor=0'],start_new_session=True)\n"
                  f"p=Path({str(pid_file)!r})\nwhile not p.exists():time.sleep(.01)\n")
        self.editor.write_text("#!" + sys.executable + "\n" + editor)
        self.editor.chmod(0o755)
        try:
            with patch.object(runner, "STOP_GRACE_SECONDS", .1):
                self.assertEqual(runner.run_process([str(self.editor)], os.environ.copy(), 5), 0)
            self.assertFalse(Path(f"/proc/{int(pid_file.read_text())}").exists())
        finally:
            if pid_file.exists():
                try:
                    os.kill(int(pid_file.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_daemon_name_and_sponsor_without_engine_identity_is_cleaned(self):
        service = self.root / "UnrealTraceServer"  # Outside the engine's Binaries directory.
        shutil.copy2(sys.executable, service)
        pid_file = self.root / "daemon.pid"
        daemon = f"import os,time;from pathlib import Path;Path({str(pid_file)!r}).write_text(str(os.getpid()));time.sleep(30)"
        editor = ("import os,subprocess,time\nfrom pathlib import Path\n"
                  f"subprocess.Popen([{str(service)!r},'-c',{daemon!r},'fork','--sponsor='+str(os.getpid())],start_new_session=True)\n"
                  f"p=Path({str(pid_file)!r})\nwhile not p.exists():time.sleep(.01)\n")
        self.editor.write_text("#!" + sys.executable + "\n" + editor)
        self.editor.chmod(0o755)
        try:
            with patch.object(runner, "STOP_GRACE_SECONDS", .1):
                self.assertEqual(runner.run_process([str(self.editor)], os.environ.copy(), 5), 0)
            self.assertFalse(Path(f"/proc/{int(pid_file.read_text())}").exists())
        finally:
            if pid_file.exists():
                try:
                    os.kill(int(pid_file.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_missing_log_and_failed_process_fail(self):
        self.assertEqual(self.invoke(["python", str(self.script)], log=None), 1)
        self.assertEqual(self.invoke(["python", str(self.script)], exit_code=1), 1)

    def test_tests_require_complete_nonempty_passing_report(self):
        for report in (None, {"succeeded": 0, "failed": 0, "notRun": 0},
                       {"succeeded": 1, "failed": 0, "notRun": 1},
                       {"succeeded": 1, "failed": 1, "notRun": 0}):
            self.assertEqual(self.invoke(["tests"], report=report), 1)
        self.assertEqual(self.invoke(["tests"], report={"succeeded": 1, "failed": 0, "notRun": 0}), 0)

    def test_low_profile_retains_project_config_without_writing_it(self):
        before = (self.project / "Config/DefaultEngine.ini").read_bytes()
        ini = runner.low_ini()
        self.assertIn("Value=from-project", ini)
        self.assertIn("+TargetedRHIs=SF_VULKAN_SM5", ini)
        self.assertIn("r.DynamicGlobalIlluminationMethod=0", ini)
        self.assertNotIn("DefaultInteractiveFramerateWaitTime", ini)
        self.assertNotIn("NumUnusedShaderCompilingThreads", ini)
        self.assertNotIn("ShaderCompilerCoreCountThreshold", ini)
        self.assertEqual((self.project / "Config/DefaultEngine.ini").read_bytes(), before)

    def test_cpu_automation_wait_reaches_editor_and_keeps_failed_report(self):
        editor = """import json, sys
from pathlib import Path

arguments = dict(arg.split('=', 1) for arg in sys.argv if '=' in arg)
assert '-AllowCPUDevices' in sys.argv
config = Path(arguments['-DefEngineIni']).read_text()
assert '[/Script/Engine.AutomationTestSettings]\\nDefaultInteractiveFramerateWaitTime=30\\n' in config
assert 'DefaultInteractiveFramerate=' not in config
Path(arguments['-abslog']).write_text('Fixture ran after the interactive-framerate wait')
report = Path(arguments['-ReportExportPath'])
report.mkdir()
(report / 'index.json').write_text(json.dumps({'succeeded': 0, 'failed': 1, 'notRun': 0}))
"""
        process = self.supervisor(editor, render=True,
                                  mode=["--allow-cpu-device", "--cpu-automation-wait", "30", "tests"])
        stdout, stderr = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 1, (stdout, stderr))
        result = json.loads(next((self.root / "data/runs").glob("*/result.json")).read_text())
        self.assertTrue(result["completed"])
        self.assertEqual(result["exitCode"], 0, (stdout, stderr))
        self.assertEqual(result["cpuAutomationWaitSeconds"], 30)
        self.assertFalse(result["passed"])

    def test_shader_reservation_is_used_by_the_rendered_run(self):
        result = self.invoke(["--render", "--shader-reserved-threads", "17", "python", str(self.script)],
                             log="LogMaterial: Warning: Failed to compile Material '/Fixture'")
        run_result = json.loads(next((self.root / "data/runs").glob("*/result.json")).read_text())
        config = next(arg.split("=", 1)[1] for arg in run_result["command"] if arg.startswith("-DefEngineIni="))
        self.assertIn("[DevOptions.Shaders]\nShaderCompilerCoreCountThreshold=2147483647\n"
                      "NumUnusedShaderCompilingThreads=17\n"
                      "NumUnusedShaderCompilingThreadsDuringGame=17\n", Path(config).read_text())
        self.assertEqual(run_result["shaderReservedThreads"], 17)
        self.assertTrue(run_result["logErrors"])
        self.assertFalse(run_result["passed"])
        self.assertEqual(result, 1)


if __name__ == "__main__":
    unittest.main()
