"""Read a completed own-watch raw file; no process operations or success inference."""
import hashlib
import json
from pathlib import Path
import struct
import sys

MAGIC = 0x4c554e44454e3331
FIELDS = ('magic', 'type', 'pid', 'childPid', 'signal', 'senderPid', 'senderUid',
          'siCode', 'rawChildWait', 'monotonicNs')


def decode(path):
    raw = Path(path).read_bytes()
    if not raw or len(raw) % 80:
        raise ValueError('Missing or partial 80-byte records; preserve original, no complete observation')
    rows = [dict(zip(FIELDS, struct.unpack('<10q', raw[i:i+80]))) for i in range(0, len(raw), 80)]
    if any(r['magic'] != MAGIC or r['type'] not in (1, 2, 3, 4) for r in rows):
        raise ValueError('Unknown watch format')
    if len({r['pid'] for r in rows}) != 1 or rows[0]['pid'] <= 0:
        raise ValueError('Mixed or invalid observer identities')
    if any(a['monotonicNs'] > b['monotonicNs'] for a, b in zip(rows, rows[1:])):
        raise ValueError('Unordered records')
    waits = [r for r in rows if r['type'] == 4]
    if len(waits) > 1:
        raise ValueError('More than one direct-child wait')
    return {'format': 'ten int64 little-endian fields per 80-byte record',
            'rawPath': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'records': rows, 'directChildRawWait': waits[0]['rawChildWait'] if waits else None,
            'incomingSignalRecords': [r for r in rows if r['type'] == 3],
            'ownFinalKernelWait': None, 'callerToolExit': None,
            'limits': ['Only this observer process is instrumented.',
                       'No incoming record does not establish signal absence.',
                       'A direct-child wait is not this wrapper or the editor wait.',
                       'Caller tool status requires an independent external receipt.',
                       'Sender PID/UID/code alone does not identify a historical executable or motive.']}


if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.byteorder != 'little':
        raise SystemExit('usage on this little-endian Linux host: decode.py RAW')
    print(json.dumps(decode(sys.argv[1]), indent=2))
