"""#2981: run sync-import.ps1's final checks in one editor instead of one editor start each.

    run-python.ps1 tools/unreal-engine/python/run_checks.py <name>=<script.py> [<name>=<script.py> ...]

Each entry runs <script.py> (from this folder) as __main__ with sys.argv = [<script>, '--check'], in the given order,
exactly as its own `run-python.ps1 <script> --check` step would. The first check that raises, exits non-zero or logs a
Python error (sys.stderr or unreal.log_error) stops the chain: it is logged as LUNDEN_CHECK_FAILED <name> with its
traceback, so run-python.ps1 fails, and the remaining checks are not run.

The progress is written after every check to unreal/Lunden/Saved/Lunden/check-batch.json
({"checks": [{"name", "script", "seconds", "ok", "error"}], "done": bool}); sync-import.ps1 reads it to name the
failing check (or the one that was running when the editor died) and to print each check's time.
Ends with LUNDEN_CHECKS_OK.

#3388: with --survey first, the checks only say which builders are stale: none stops the chain or fails the step, nothing
is logged as an error, and the progress goes to Saved/Lunden/check-survey.json. sync-import.ps1 then builds only those.
Ends with LUNDEN_SURVEY_OK.
"""

import json
import runpy
import sys
import time
import traceback
from pathlib import Path

import unreal as u

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REPORT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Lunden" / "check-batch.json"


def write(report):
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=1), encoding="utf-8")


class ErrorWatch:
    """Notes a Python error the running check logs without raising (the separate step failed on it as well)."""

    def __init__(self, quiet=False):
        self.quiet = quiet  # (#3388: a survey notes the error without logging it as one)
        self.lines = []
        self._stderr = sys.stderr
        self._log_error = u.log_error

    def __enter__(self):
        watch = self

        class Stderr:
            def write(self, text):
                if text.strip():
                    watch.lines.append(text.strip())
                return len(text) if watch.quiet else watch._stderr.write(text)

            def __getattr__(self, name):
                return getattr(watch._stderr, name)

        def log_error(message, *args, **kwargs):
            watch.lines.append(str(message))
            return u.log(message) if watch.quiet else watch._log_error(message, *args, **kwargs)

        sys.stderr = Stderr()
        u.log_error = log_error
        return self

    def __exit__(self, *exc):
        sys.stderr = self._stderr
        u.log_error = self._log_error
        return False


def run_one(name, script, quiet=False):
    # Same map provenance check as the standalone run-python.ps1 invocation.
    path = HERE / ("interaction_sources.py" if script == "build_interaction.py" else script)
    if not path.is_file():
        raise FileNotFoundError(f"{script} not found in {HERE}")
    argv = sys.argv
    sys.argv = [str(path), "--check"]
    try:
        with ErrorWatch(quiet) as watch:
            try:
                runpy.run_path(str(path), run_name="__main__")
            except SystemExit as stop:
                if stop.code not in (None, 0):
                    raise RuntimeError(f"{script} --check exited {stop.code}") from stop
        if watch.lines:
            raise RuntimeError(f"{script} --check logged a Python error: {watch.lines[0][:300]}")
    finally:
        sys.argv = argv


def survey(checks):
    """#3388: every check, none stops the chain; the report's `ok: false` rows are the stale builders."""
    global REPORT
    REPORT = REPORT.with_name("check-survey.json")
    report = {"checks": [], "done": False}
    write(report)
    for name, script in checks:
        row = {"name": name, "script": script, "seconds": None, "ok": None, "error": None}
        report["checks"].append(row)
        write(report)
        start = time.monotonic()
        try:
            run_one(name, script, quiet=True)
            row["ok"] = True
        except BaseException as exc:  # noqa: BLE001 - any failure means: build it
            row.update(ok=False, error=f"{type(exc).__name__}: {exc}"[:300])
        row["seconds"] = round(time.monotonic() - start, 1)
        write(report)
        u.log(f"LUNDEN_SURVEY {name} {'current' if row['ok'] else 'stale: ' + row['error']}")
    report["done"] = True
    write(report)
    u.log(f"LUNDEN_SURVEY_OK {sum(not r['ok'] for r in report['checks'])} of {len(checks)} stale")


def main(entries):
    surveying = entries[:1] == ["--survey"]
    checks = []
    for entry in entries[1:] if surveying else entries:
        name, sep, script = entry.partition("=")
        if not sep or not name or not script.endswith(".py"):
            raise ValueError(f"expected <name>=<script.py>, got {entry!r}")
        checks.append((name, script))
    if surveying:
        return survey(checks)
    report = {"checks": [], "done": False}
    write(report)
    total = time.monotonic()
    for name, script in checks:
        u.log(f"LUNDEN_CHECK_START {name} ({script} --check)")
        row = {"name": name, "script": script, "seconds": None, "ok": None, "error": None}
        report["checks"].append(row)
        write(report)
        start = time.monotonic()
        try:
            run_one(name, script)
        except BaseException as exc:  # noqa: BLE001 - every failure stops the chain and names its check
            row.update(seconds=round(time.monotonic() - start, 1), ok=False, error=f"{type(exc).__name__}: {exc}"[:2000])
            write(report)
            u.log_error(f"LUNDEN_CHECK_FAILED {name} ({script} --check): {row['error']}\n{traceback.format_exc()}")
            skipped = [n for n, _ in checks[len(report['checks']):]]
            if skipped:
                u.log_warning(f"LUNDEN_CHECKS_NOT_RUN {', '.join(skipped)}")
            raise RuntimeError(f"check {name} failed; {len(skipped)} later checks not run") from None
        row.update(seconds=round(time.monotonic() - start, 1), ok=True)
        write(report)
        u.log(f"LUNDEN_CHECK_PASSED {name} {row['seconds']}s")
    report["done"] = True
    write(report)
    u.log(f"LUNDEN_CHECKS_OK {len(checks)} checks in {round(time.monotonic() - total)}s")


if __name__ == "__main__":
    main(sys.argv[1:])
