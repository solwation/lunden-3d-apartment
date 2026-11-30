"""Run an owned command with its full output saved privately and return its real status."""
import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument('--log', type=Path, required=True)
parser.add_argument('--result', type=Path, required=True)
parser.add_argument('--cwd', required=True)
parser.add_argument('command', nargs=argparse.REMAINDER)
args = parser.parse_args()
command = args.command[1:] if args.command[:1] == ['--'] else args.command
if not command or args.log.exists() or args.result.exists():
    raise RuntimeError('A command and fresh private result paths are required')
started = datetime.datetime.now(datetime.timezone.utc).isoformat()
clock = time.monotonic()
with args.log.open('wb') as output:
    completed = subprocess.run(command, cwd=args.cwd, env=os.environ.copy(), stdout=output, stderr=subprocess.STDOUT)
record = {'command': command, 'cwd': args.cwd, 'startedAt': started,
          'completed': True, 'actualChildExitCode': completed.returncode,
          'seconds': round(time.monotonic() - clock, 3), 'log': str(args.log)}
args.result.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record))
sys.exit(completed.returncode)
