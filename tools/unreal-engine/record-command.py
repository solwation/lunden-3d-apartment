#!/usr/bin/env python3
"""Record one Linux command's real wait status, separately from this wrapper and its caller.

Opt in: --log FRESH.log --result FRESH.json --cwd DIR -- COMMAND [ARG...].
This observer never forwards signals or takes over child/engine cleanup.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def identity(pid):
    """Only call for self or the unreaped command child owned by this wrapper."""
    root = Path('/proc') / str(pid)
    stat = (root / 'stat').read_text()
    fields = stat[stat.rindex(')') + 2:].split()
    try:
        executable = str((root / 'exe').resolve(strict=True))
    except OSError:  # A terminal child may already be a zombie.
        executable = None
    try:
        argv = (root / 'cmdline').read_bytes().decode(errors='replace').rstrip('\0').split('\0')
    except FileNotFoundError:
        argv = None
    return {'pid': pid, 'startTicks': fields[19], 'parentPid': int(fields[1]),
            'processGroup': int(fields[2]), 'session': int(fields[3]),
            'executable': executable, 'argv': argv}


def write_record(path, record, *, exclusive=False):
    """Atomic replacement, with flushed file and directory, of our fresh result."""
    data = (json.dumps(record, indent=2) + '\n').encode()
    temporary = None
    try:
        fd, temporary = tempfile.mkstemp(prefix=path.name + '.', dir=path.parent)
        with os.fdopen(fd, 'wb') as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        if exclusive:
            os.link(temporary, path)  # Atomic publication without overwriting an existing attempt.
        else:
            os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)


def run(command, cwd, log, result):
    start = time.monotonic()
    record = {'schemaVersion': 1, 'command': command, 'cwd': str(cwd),
              'log': str(log), 'startedAt': utc(), 'phase': 'prepared',
              'completed': False, 'wrapper': identity(os.getpid()), 'child': None,
              'waitid': None, 'waitpid': None, 'actualChildExitCode': None,
              'wrapperIntendedExitCode': None, 'wrapperSignal': None,
              'callerToolExitCode': None, 'error': None}
    child = None
    previous = {}

    def interrupted(number, frame):
        # Preserve default signal termination. Never signal the child/group.
        for watched in previous:
            signal.signal(watched, signal.SIG_DFL)
        record.update(phase='interrupted', completed=False, finishedAt=utc(),
                      seconds=round(time.monotonic() - start, 6),
                      wrapperIntendedExitCode=None,
                      wrapperSignal={'signal': number, 'sender': 'unknown',
                                     'action': 'default and same signal to self'})
        try:
            if child is not None and record['child'] is None:
                record['child'] = identity(child.pid)
            write_record(result, record)
        except BaseException:
            # This is best effort: SIGKILL, filesystem failure, or another signal
            # can leave the earlier incomplete record. Unknown remains unknown.
            pass
        os.kill(os.getpid(), number)

    # Reserve both paths before launch. Never overwrite another attempt.
    fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as output:
        write_record(result, record, exclusive=True)
        try:
            for watched in (signal.SIGTERM, signal.SIGINT):
                previous[watched] = signal.signal(watched, interrupted)
            record['phase'] = 'launching'
            write_record(result, record)
            child = subprocess.Popen(command, cwd=cwd, stdout=output, stderr=subprocess.STDOUT)
            record.update(phase='running', child=identity(child.pid))
            write_record(result, record)
            # Popen.wait/poll would consume the raw kernel wait status.
            status = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOWAIT)
            record['waitid'] = {'si_pid': status.si_pid, 'si_code': status.si_code,
                                'si_status': status.si_status}
            pid, raw = os.waitpid(child.pid, 0)
            child.returncode = os.waitstatus_to_exitcode(raw)
            record['waitpid'] = {'pid': pid, 'rawStatus': raw,
                                 'exitedNormally': os.WIFEXITED(raw),
                                 'exitCode': os.WEXITSTATUS(raw) if os.WIFEXITED(raw) else None,
                                 'signalled': os.WIFSIGNALED(raw),
                                 'signal': os.WTERMSIG(raw) if os.WIFSIGNALED(raw) else None,
                                 'coreDumped': os.WCOREDUMP(raw)}
            code = child.returncode if child.returncode >= 0 else 128 - child.returncode
            record.update(phase='finished', completed=True,
                          actualChildExitCode=child.returncode,
                          wrapperIntendedExitCode=code, finishedAt=utc(),
                          seconds=round(time.monotonic() - start, 6))
            write_record(result, record)
            return code
        except (OSError, ValueError, subprocess.SubprocessError) as failure:
            record.update(phase='failed', completed=False, error=repr(failure),
                          wrapperIntendedExitCode=1, finishedAt=utc(),
                          seconds=round(time.monotonic() - start, 6))
            write_record(result, record)
            raise
        # This is a CLI observer. Keep the handlers until process exit, including
        # output close and the interval after the child receipt is durable.


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', type=Path, required=True)
    parser.add_argument('--result', type=Path, required=True)
    parser.add_argument('--cwd', type=Path, required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    log, result, cwd = args.log.resolve(), args.result.resolve(), args.cwd.resolve()
    if sys.platform != 'linux':
        parser.error('This opt-in recorder requires Linux raw wait/proc metadata')
    if not command or log == result or not cwd.is_dir():
        parser.error('A command, existing cwd and distinct fresh log/result paths are required')
    if any(p.exists() or p.is_symlink() for p in (log, result)):
        parser.error('Never overwrite an earlier log/result')
    return run(command, cwd, log, result)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as failure:
        print(f'ERROR: {failure}', file=sys.stderr)
        sys.exit(1)
