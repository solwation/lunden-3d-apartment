#!/usr/bin/env python3
"""#2467: opt-in Linux development runner; Windows delivery keeps its own scripts/profile.

Local settings: ~/.config/lunden-unreal/linux.json (engineRoot, dataDir, optional vulkanIcd/libraryPath/allowCpuDevice).
Use `check`, `python SCRIPT [ARGS...]`, or `tests [FILTER]`. Rendering requires --render.
"""
import argparse
import contextlib
import ctypes
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import signal
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "unreal/Lunden"
SETTINGS = Path.home() / ".config/lunden-unreal/linux.json"
STOP_GRACE_SECONDS = 10
ZEN_GUARD = Path("/tmp/lunden-unreal-zen-8558.lock")
ZEN_POLL_SECONDS = 1.0


class RunCancelled(Exception):
    pass


@contextlib.contextmanager
def cancellation_signals():
    # Record cancellation rather than exiting between editor completion and the
    # durable result. Polling below observes it without interrupting cleanup.
    # Also trap SIGHUP when not ignored (e.g. nohup), so a PTY hangup runs
    # bounded cleanup and releases locks instead of orphaning the editor.
    received = []
    previous = {}
    watched = [signal.SIGTERM, signal.SIGINT]
    if hasattr(signal, "SIGHUP") and signal.getsignal(signal.SIGHUP) != signal.SIG_IGN:
        watched.append(signal.SIGHUP)
    for sig in watched:
        previous[sig] = signal.signal(sig, lambda signum, frame: received.append(signum))
    try:
        yield received
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def engine_version(engine):
    data = json.loads((engine / "Engine/Build/Build.version").read_text())
    return ".".join(str(data[k]) for k in ("MajorVersion", "MinorVersion", "PatchVersion"))


def low_ini(cpu_automation_wait=None, shader_reserved_threads=None):
    # Default-file override preserves the engine's base config hierarchy, including RHI arrays.
    # https://dev.epicgames.com/documentation/unreal-engine/configuration-files-in-unreal-engine
    config = ((PROJECT / "Config/DefaultEngine.ini").read_text()
              + "\n" + Path(__file__).with_name("linux-low.ini").read_text())
    if cpu_automation_wait is not None:
        config += ("\n[/Script/Engine.AutomationTestSettings]\n"
                   f"DefaultInteractiveFramerateWaitTime={cpu_automation_wait}\n")
    if shader_reserved_threads is not None:
        # UE 5.8.4 CalculateNumberOfCompilingThreads replaces the absolute
        # reservation with a percentage above this threshold outside commandlets.
        # Keep the explicit reservation effective for Automation editor runs too.
        config += ("\n[DevOptions.Shaders]\n"
                   "ShaderCompilerCoreCountThreshold=2147483647\n"
                   f"NumUnusedShaderCompilingThreads={shader_reserved_threads}\n"
                   f"NumUnusedShaderCompilingThreadsDuringGame={shader_reserved_threads}\n")
    return config


def automation_passed(report):
    # Unreal exports JSON with a UTF-8 BOM on Linux as well as Windows.
    result = json.loads(report.read_text(encoding="utf-8-sig")) if report.is_file() else {}
    return (result.get("succeeded", 0) + result.get("succeededWithWarnings", 0) > 0
            and result.get("failed") == 0 and result.get("notRun") == 0)


def log_errors(content):
    # UE can exit 0 after a material fails and renders its default fallback.
    # Compiler diagnostics are lowercase `error:` under warning log categories;
    # cache-miss/recompile warnings alone do not mean compilation failed.
    failure = re.compile(
        r"LogPython: Error:|Traceback \(most recent call last\)"
        r"|Log(?:ShaderCompilers?|Material):\s*(?:Warning|Error):\s*Failed to compile Material\b"
        r"|^\s*[^\r\n]*\.(?:ush|usf|hlsl|glsl)(?::\d+(?::\d+)?|\(\d+(?:,\d+)?\)):\s*(?:fatal\s+)?error:",
        re.IGNORECASE)
    return [line.strip() for line in content.splitlines() if failure.search(line)]


def render_size(value):
    match = re.fullmatch(r"([1-9]\d*)x([1-9]\d*)", value)
    if not match or any(int(n) > 16384 for n in match.groups()):
        raise argparse.ArgumentTypeError("render size must be WIDTHxHEIGHT, each between 1 and 16384")
    return tuple(map(int, match.groups()))


def screenshot_snapshot(roots):
    # stat identity detects rewrites as well as new paths, without reading old images.
    return {path.resolve(): (path.stat().st_size, path.stat().st_mtime_ns,
                            path.stat().st_ctime_ns, path.stat().st_ino)
            for root in roots if root.is_dir() for path in root.rglob("*.png") if path.is_file()}


def native_screenshots(content, roots, before, expected):
    targets = {}
    for line in content.splitlines():
        if "LUNDEN_VIEWPORT_TARGET " in line:
            item = json.loads(line.split("LUNDEN_VIEWPORT_TARGET ", 1)[1])
            targets[Path(item["path"]).resolve()] = tuple(item["size"])
    current = screenshot_snapshot(roots)
    changed = [path for path, identity in current.items() if before.get(path) != identity]
    screenshots, errors = [], []
    traces = re.findall(r'Tracing Screenshot "([^"\n]+)" taken with size: (\d+) x (\d+)', content)
    for name, width, height in traces:
        trace_path = Path(name)
        if trace_path.is_absolute() or trace_path.parent != Path("."):
            exact = trace_path if trace_path.suffix.lower() == ".png" else Path(str(trace_path) + ".png")
            exact = exact.resolve() if exact.is_absolute() else (ROOT / exact).resolve()
            matching = [p for p in changed if p == exact]
        else:
            matching = [p for p in changed if p.stem == trace_path.stem]
        if not matching:
            errors.append(f"Native screenshot {name!r}: no new or changed original PNG in screenshot directories")
        elif len(matching) != 1:
            errors.append(f"Native screenshot {name!r}: ambiguous original PNG paths: " + ", ".join(map(str, matching)))
            continue
        for path in matching:
            wanted = targets.get(path, expected)
            try:
                with path.open("rb") as stream:
                    header = stream.read(24)
                if header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR" or len(header) != 24:
                    raise ValueError("missing PNG IHDR")
                actual = struct.unpack(">II", header[16:24])
                record = {"path": str(path), "expected": list(wanted), "actual": list(actual),
                          "traced": [int(width), int(height)],
                          "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                screenshots.append(record)
                if actual != wanted or actual != (int(width), int(height)):
                    errors.append(f"{path}: expected {wanted[0]}x{wanted[1]}, actual PNG {actual[0]}x{actual[1]} "
                                  f"(native trace {width}x{height})")
            except (OSError, ValueError) as error:
                errors.append(f"{path}: {error}")
    return screenshots, errors


def write_result(run, result):
    temporary = run / "result.json.tmp"
    temporary.write_text(json.dumps(result, indent=2) + "\n")
    temporary.replace(run / "result.json")


def process_start_ticks(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(')', 1)[1].split()[19]
    except (OSError, IndexError):
        return None


def zen_queue_dir():
    return ZEN_GUARD.with_name(ZEN_GUARD.name + ".queue")


def live_tickets(queue, own=None):
    """Ticket names in FIFO order; tickets of dead owners are removed (never the guard itself)."""
    tickets = []
    for path in sorted(queue.glob("[0-9]*.ticket")):
        if path.name != own:
            try:
                pid, ticks = path.read_text().split()
                alive = process_start_ticks(int(pid)) == ticks
            except (OSError, ValueError):
                alive = time.time() - path.stat().st_mtime < 5 if path.exists() else False
            if not alive:
                # Another user's dead ticket in the sticky /tmp queue may not be removable; skip it.
                with contextlib.suppress(OSError):
                    path.unlink(missing_ok=True)
                continue
        tickets.append(path.name)
    return tickets


@contextlib.contextmanager
def zen_ticket(wait_seconds, cancelled=()):
    """#2589: FIFO ticket so that waiting callers take the guard in arrival order.

    Yields once this caller is first in line (or immediately when not waiting and nobody
    else is queued). Raises RuntimeError when the wait budget ends first. The ticket
    is only a place in line; the atomic guard directory still decides who may start.
    """
    queue = zen_queue_dir()
    queue.mkdir(exist_ok=True)
    with contextlib.suppress(OSError):
        queue.chmod(0o1777)
    name = f"{time.time_ns():020d}-{os.getpid()}.ticket"
    ticket = queue / name
    temporary = queue / f".{name}.tmp"
    temporary.write_text(f"{os.getpid()} {process_start_ticks(os.getpid())}\n")
    temporary.replace(ticket)
    try:
        deadline = time.monotonic() + max(wait_seconds, 0)
        while True:
            if cancelled:
                raise RunCancelled()
            line = live_tickets(queue, own=name)
            if line and line[0] == name and (wait_seconds > 0 or not ZEN_GUARD.exists()):
                yield
                return
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Linux Zen serialization guard is occupied or queued: {ZEN_GUARD}. "
                                   "No editor started. Retry after its owner finishes; a stale guard "
                                   "requires checking that owner's editor/services before manual recovery.")
            time.sleep(ZEN_POLL_SECONDS)
    finally:
        ticket.unlink(missing_ok=True)


@contextlib.contextmanager
def zen_guard(owner, data, state, wait_seconds=0, cancelled=()):
    """#2528: serialize cooperating Linux editors/cooks across checkouts and users.

    A directory survives a killed supervisor. Never infer that a stale PID makes
    it safe to start: its editor or Zen may still be alive. Recovery is manual.
    """
    state.update(path=str(ZEN_GUARD), port=8558, owner=owner,
                 dataDir=str(data) if data is not None else None,
                 acquired=False, released=False, cleanupConfirmed=True)
    deadline = time.monotonic() + max(wait_seconds, 0)
    with zen_ticket(wait_seconds, cancelled):  # keep the place in line until the guard is ours
        while True:
            if cancelled:
                raise RunCancelled()
            try:
                ZEN_GUARD.mkdir(mode=0o700)
                break
            except FileExistsError:
                if time.monotonic() >= deadline:
                    raise RuntimeError(f"Linux Zen serialization guard is occupied: {ZEN_GUARD}. "
                                       "No editor started. Retry after its owner finishes; a stale guard "
                                       "requires checking that owner's editor/services before manual recovery.")
                time.sleep(ZEN_POLL_SECONDS)
    identity = ZEN_GUARD.stat()
    marker = ZEN_GUARD / "owner.json"
    marker_bytes = None
    try:
        state.update(acquired=True, wrapperPid=os.getpid(),
                     wrapperStartTicks=Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19])
        marker_bytes = (json.dumps(state, indent=2) + "\n").encode()
        with marker.open("xb") as stream:
            stream.write(marker_bytes)
        yield state
    finally:
        if state["cleanupConfirmed"]:
            current = ZEN_GUARD.lstat()
            if (current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino):
                raise RuntimeError("Zen guard identity changed; refusing to remove it")
            if set(ZEN_GUARD.iterdir()) - {marker}:
                raise RuntimeError("Unexpected Zen guard contents; refusing to remove them")
            if marker_bytes is not None and marker.read_bytes() != marker_bytes:
                raise RuntimeError("Zen guard owner changed; refusing to remove it")
            marker.unlink(missing_ok=True)
            ZEN_GUARD.rmdir()
            state["released"] = True
        else:
            print(f"Editor cleanup unconfirmed; retaining Zen guard {ZEN_GUARD}", file=sys.stderr, flush=True)


@contextlib.contextmanager
def editor_slot(owner):
    """Share the PC-wide slots with the Windows editors; never remove somebody else's lock."""
    slots = Path.home() / ".local/state/lunden-editor-slots"
    slots.mkdir(parents=True, exist_ok=True)
    held = None
    try:
        for number in range(1, 4):
            candidate = slots / f"slot-{number}"
            try:
                candidate.mkdir()
            except FileExistsError:
                continue
            held = candidate
            (held / "owner").write_text(owner + "\n")
            powershell = Path("/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")
            if "microsoft" in os.uname().release.lower():
                result = subprocess.run(
                    [str(powershell), "-NoProfile", "-NonInteractive", "-Command",
                     "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"],
                    check=True, capture_output=True, text=True, timeout=30)
                free_gib = int(result.stdout.strip()) / 1024 / 1024
                occupied = sum((slots / f"slot-{n}").exists() for n in range(1, 4))
                minimum = 10 if occupied == 3 else 6
                if free_gib < minimum:
                    raise RuntimeError(f"Windows has {free_gib:.1f} GiB free; this editor needs {minimum} GiB")
                if occupied == 3 and any(slots.glob("waiting-*")):
                    own = sum(owner.split(" #")[0] in p.read_text()
                              for p in slots.glob("slot-*/owner"))
                    if own > 2:
                        raise RuntimeError("Another orchestra is waiting; this session may hold at most two editors")
            yield
            return
        raise RuntimeError("All three PC-wide editor slots are occupied; retry after one is released")
    finally:
        if held is not None:
            (held / "owner").unlink(missing_ok=True)
            held.rmdir()


def child_pids():
    return [int(pid) for pid in Path(f"/proc/self/task/{os.getpid()}/children").read_text().split()]


def owner_managed_service(pid, process):
    # Parentage alone does not imply exclusive ownership of a shared daemon.
    # Recognize the actual engine/installed executables and this editor's explicit
    # owner/sponsor contract, never a process name or a global process search.
    try:
        executable = Path(f"/proc/{pid}/exe").resolve(strict=True)
        args = Path(f"/proc/{pid}/cmdline").read_bytes().decode().split("\0")
    except (OSError, UnicodeError):
        return False
    binaries = Path(process.args[0]).resolve().parent
    if executable == (binaries / "UnrealTraceServer").resolve():
        return "fork" in args and f"--sponsor={process.pid}" in args
    zen = {binaries / "zenserver", Path.home() / ".config/Epic/UnrealEngine/Common/Zen/Install/zenserver"}
    if executable in {path.resolve() for path in zen} and "--detach" in args:
        return any(a == "--owner-pid" and b == str(process.pid) for a, b in zip(args, args[1:]))
    return False


def stop_children(process, protected=()):
    # Unreal starts shader workers in separate sessions. Adopted descendants must
    # therefore be cleaned by parentage rather than process-group membership.
    # Give the editor its normal shutdown, then allow owner/sponsor-managed
    # services to exit naturally. Never run an adopted orphan's SIGTERM handler:
    # it may forward the signal to getppid(), which now names this supervisor.
    protected = set(protected)
    if process.poll() is None:
        try:
            process.send_signal(signal.SIGTERM)
        except ProcessLookupError:
            pass
    for kill in (False, True):
        deadline = time.monotonic() + STOP_GRACE_SECONDS
        sent = set()
        while True:
            process.poll()  # Only Popen reaps the editor, preserving its exit code.
            children = set(child_pids()) - protected
            for pid in list(children):
                if owner_managed_service(pid, process):
                    protected.add(pid)
                    children.remove(pid)
                    print(f"Leaving owner/sponsor-managed service {pid} to its own lifetime", flush=True)
            if not children:
                return
            for pid in children:
                if kill and pid not in sent:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    sent.add(pid)
                if pid != process.pid:
                    try:
                        os.waitpid(pid, os.WNOHANG)
                    except ChildProcessError:
                        pass
            if time.monotonic() >= deadline:
                break
            time.sleep(0.02)
    raise RuntimeError("Invocation children did not exit after SIGKILL")


def run_process(command, env, timeout, cancelled=(), cleanup_state=None):
    # This single-invocation CLI owns no unrelated subprocesses. Become a Linux
    # child subreaper before launch, so detached workers return to us on editor exit.
    libc = ctypes.CDLL(None, use_errno=True)
    previous = ctypes.c_int()
    if libc.prctl(37, ctypes.byref(previous), 0, 0, 0) or libc.prctl(36, 1, 0, 0, 0):
        raise OSError(ctypes.get_errno(), "Cannot supervise engine descendants")
    try:
        protected = child_pids()
        if cancelled:
            raise RunCancelled()
        if cleanup_state is not None:
            cleanup_state["cleanupConfirmed"] = False
        try:
            # The editor runs -unattended; detach stdin so surviving
            # owner/sponsor-managed daemons never inherit a caller's PTY/stdin FD.
            process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, start_new_session=True)
        except BaseException:
            if cleanup_state is not None:
                cleanup_state["cleanupConfirmed"] = True  # Popen failed and reaped its failed exec.
            raise
        try:
            deadline = time.monotonic() + timeout
            while True:
                if cancelled:
                    raise RunCancelled()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                try:
                    return process.wait(timeout=min(0.1, remaining))
                except subprocess.TimeoutExpired:
                    pass
        finally:
            stop_children(process, protected)
            process.wait()
            if cleanup_state is not None:
                cleanup_state["cleanupConfirmed"] = True
    finally:
        if libc.prctl(36, previous.value, 0, 0, 0):
            raise OSError(ctypes.get_errno(), "Cannot restore child supervision")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-root", type=Path)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--render", action="store_true", help="Vulkan SM5 offscreen, low profile; explicit native screenshot size via viewport_capture helper")
    parser.add_argument("--render-size", type=render_size, metavar="WIDTHxHEIGHT",
                        help="Native viewport_capture screenshot size (default 640x360); does not resize the editor viewport")
    parser.add_argument("--screenshot-dir", type=Path, action="append", default=[],
                        help="Additional original screenshot directory to check for this rendered invocation")
    parser.add_argument("--vulkan-icd", type=Path, help="Override the private driver for this rendered run only")
    parser.add_argument("--allow-cpu-device", action="store_true", help="Explicitly permit a Vulkan software device (requires --render)")
    parser.add_argument("--cpu-automation-wait", type=int, metavar="SECONDS",
                        help="Override the interactive-framerate wait for CPU-capable rendered Automation tests")
    parser.add_argument("--shader-reserved-threads", type=int, metavar="COUNT",
                        help="Reserve threads from local shader compilation for this rendered run")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--wait-zen", type=int, default=0, metavar="SECONDS",
                        help="Queue (FIFO) for up to SECONDS for the shared Zen guard instead of failing at once (#2589)")
    parser.add_argument("--owner", default="local-linux #2467")
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("check")
    python = commands.add_parser("python")
    python.add_argument("script", type=Path)
    python.add_argument("args", nargs=argparse.REMAINDER)
    tests = commands.add_parser("tests")
    tests.add_argument("filter", nargs="?", default="Editor.Python.Lunden.test_fixture_material")
    args = parser.parse_args(argv)
    if (args.render_size or args.screenshot_dir) and not args.render:
        parser.error("--render-size/--screenshot-dir require --render")
    size = args.render_size or (640, 360)
    if args.allow_cpu_device and not args.render:
        parser.error("--allow-cpu-device requires --render")
    settings = json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
    allow_cpu_device = args.allow_cpu_device or settings.get("allowCpuDevice", False)
    if args.cpu_automation_wait is not None:
        if args.cpu_automation_wait < 1:
            parser.error("--cpu-automation-wait must be positive")
        if not (args.render and allow_cpu_device and args.mode == "tests"):
            parser.error("--cpu-automation-wait requires rendered CPU-capable Automation tests")
    if args.shader_reserved_threads is not None:
        if args.shader_reserved_threads < 1:
            parser.error("--shader-reserved-threads must be positive")
        if not args.render or args.mode == "check":
            parser.error("--shader-reserved-threads requires a rendered Python or Automation run")
    engine = args.engine_root or Path(os.environ.get("LUNDEN_UNREAL_LINUX_ROOT", settings.get("engineRoot", "/nonexistent")))
    data = args.data_dir or Path(settings.get("dataDir", str(PROJECT / "Saved/LinuxDev")))
    engine, data = engine.expanduser().resolve(), data.expanduser().resolve()
    locked = (PROJECT / "ENGINE_VERSION").read_text().strip()
    editor = engine / "Engine/Binaries/Linux/UnrealEditor-Cmd"
    if not editor.is_file():
        editor = engine / "Engine/Binaries/Linux/UnrealEditor"
    if not editor.is_file():
        print(f"ERROR: Linux editor missing: {editor}", file=sys.stderr)
        return 2
    actual = engine_version(engine)
    if actual != locked:
        print(f"ERROR: Engine {actual}; project requires {locked}", file=sys.stderr)
        return 3
    print(f"Engine {actual}; project {PROJECT}; data {data}")
    if args.mode == "check":
        return 0
    if args.timeout < 1:
        parser.error("--timeout must be positive")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%f") + f"-{os.getpid()}"
    run = data / "runs" / stamp
    run.mkdir(parents=True)
    ini = run / "LowEngine.ini"
    ini.write_text(low_ini(args.cpu_automation_wait, args.shader_reserved_threads))
    log = run / "editor.log"
    command = [str(editor), str(PROJECT / "Lunden.uproject"), f"-DefEngineIni={ini}",
               f"-LocalDataCachePath={data / 'DerivedDataCache'}",
               f"-ZenDataPath={data / 'Zen'}",
               "-unattended", "-nosplash", "-nosound", "-nop4", "-stdout", "-FullStdOutLogOutput",
               "-NoCrashDialog", f"-abslog={log}"]
    command += (["-vulkan", "-sm5", "-AllowCommandletRendering", "-RenderOffscreen", f"-ResX={size[0]}", f"-ResY={size[1]}", "-windowed"]
                if args.render else ["-nullrhi"])
    if args.render and allow_cpu_device:
        command.append("-AllowCPUDevices")
    if args.mode == "python":
        script = args.script.resolve()
        if not script.is_file():
            raise RuntimeError(f"Python script missing: {script}")
        command += ["-run=pythonscript", "-script=" + shlex.join([str(script), *args.args])]
    else:
        command += ["-EnablePlugins=PythonAutomationTest", f"-ExecCmds=Automation RunTests {args.filter}; Quit",
                    "-TestExit=Automation Test Queue Empty", f"-ReportExportPath={run / 'automation'}"]
    env = os.environ.copy()
    # UnixPlatformMisc translates '-' to '_' when reading environment variable names.
    env["UE_LocalDataCachePath"] = str(data / "DerivedDataCache")
    env["UE_ZenDataPath"] = str(data / "Zen")
    if args.render and (args.vulkan_icd or settings.get("vulkanIcd")):
        env["VK_DRIVER_FILES"] = str(args.vulkan_icd.resolve()) if args.vulkan_icd else settings["vulkanIcd"]
    if args.render and settings.get("libraryPath"):
        env["LD_LIBRARY_PATH"] = settings["libraryPath"] + ":" + env.get("LD_LIBRARY_PATH", "")
    if args.render:
        env["LUNDEN_VIEWPORT_SIZE"] = f"{size[0]}x{size[1]}"
    screenshot_roots = [PROJECT / "Saved", *(p.expanduser().resolve() for p in args.screenshot_dir)]
    before_screenshots = screenshot_snapshot(screenshot_roots) if args.render else {}
    print(shlex.join(command), flush=True)
    start = time.monotonic()
    result = {"engine": actual, "profile": "linux-low" if args.render else "nullrhi",
              "exitCode": None, "timedOut": False, "passed": False, "completed": False,
              "log": str(log), "logErrors": [], "command": command,
              "engineIniSha256": hashlib.sha256(ini.read_bytes()).hexdigest(),
              "vulkanIcd": env.get("VK_DRIVER_FILES") if args.render else None,
              "revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}
    if args.render:
        result.update(screenshotTargetSize=list(size), editorViewportSize="unverified; ResX/ResY are window hints",
                      screenshots=[], screenshotErrors=[], screenshotCheck="not-run")
    if args.cpu_automation_wait is not None:
        result["cpuAutomationWaitSeconds"] = args.cpu_automation_wait
    if args.shader_reserved_threads is not None:
        result["shaderReservedThreads"] = args.shader_reserved_threads
    # A hard kill cannot run Python's finally blocks. Leave an explicit incomplete,
    # failed record before launching, then replace it atomically on handled exits.
    write_result(run, result)
    code, ok, timed_out, error = 1, False, False, None
    result["zenGuard"] = guard = {}
    with cancellation_signals() as cancelled:
        try:
            with zen_guard(args.owner, data, guard, args.wait_zen, cancelled):
                write_result(run, result)
                with editor_slot(args.owner):
                    code = run_process(command, env, args.timeout, cancelled=cancelled, cleanup_state=guard)
            content = log.read_text(errors="replace") if log.is_file() else ""
            result["logErrors"] = log_errors(content)
            ok = code == 0 and bool(content) and not result["logErrors"]
            if args.render:
                shots, errors = native_screenshots(content, screenshot_roots, before_screenshots, size)
                result.update(screenshots=shots, screenshotErrors=errors,
                              screenshotCheck="failed" if errors else ("passed" if shots else "no-screenshots"))
                ok = ok and not errors
            if args.mode == "tests":
                ok = ok and automation_passed(run / "automation/index.json")
        except subprocess.TimeoutExpired:
            code, timed_out = 124, True
        except (RunCancelled, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as failure:
            error = str(failure) or type(failure).__name__
            code, ok = 1, False
        finally:
            if cancelled:
                code, ok = 128 + cancelled[0], False
            result.update(exitCode=code, timedOut=timed_out, passed=bool(ok), completed=True,
                          signal=cancelled[0] if cancelled else None, error=error,
                          seconds=round(time.monotonic() - start, 2))
            write_result(run, result)
    print(json.dumps(result, indent=2))
    return code if cancelled else (0 if ok else 1)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
