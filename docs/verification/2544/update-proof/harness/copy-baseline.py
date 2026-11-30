"""Future explicit-go only: byte-copy the actual accepted installation; never seed confirmation."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from lifecycle import P, write

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--execute-after-root-go', action='store_true', required=True)
args = parser.parse_args()
config = json.loads((P/'config.json').read_text())
source = Path('/mnt/d/LundenLinux/release-2534-20261130/update-proof')
target = Path(config['work'])
proof = Path(config['baselineProofFile'])
assert hashlib.sha256(proof.read_bytes()).hexdigest() == config['baselineProofSHA256']
accepted = json.loads(proof.read_text())
state = json.loads((source/'install/state.json').read_text())
assert accepted['passed'] and state['pending'] is False
assert state['active']['appVersion'] == '0.3.4' and state['active']['contentVersion'] == 24
assert state['active']['manifestHash'] == accepted['after']['Active']['ManifestHash']
assert not target.exists(), 'Refuse an existing/partial proof destination; preserve it for review'


def inventory(base):
    rows = {}
    for tree in ('install', 'UserData'):
        for path in sorted((base/tree).rglob('*')):
            assert not path.is_symlink(), f'Refuse symlink {path}'
            if path.is_file():
                rows[str(path.relative_to(base))] = {'size':path.stat().st_size,
                    'sha256':hashlib.file_digest(path.open('rb'),'sha256').hexdigest()}
    return rows

before = inventory(source)
assert before['UserData/Saved/Config/Linux/GameUserSettings.ini']['sha256'] == accepted['settingsSHA256After']
assert all(before['UserData/'+name]['sha256'] == digest for name,digest in accepted['saveFilesBefore'].items())
assert shutil.disk_usage('/mnt/d').free > sum(row['size'] for row in before.values()) + 1024**3, 'Need copy bytes plus 1 GiB headroom'
target.mkdir(parents=True)
receipt = {'completed':False, 'passed':False, 'source':str(source), 'target':str(target),
           'acceptedBaselineProof':config['baselineProof'], 'proofSHA256':config['baselineProofSHA256'],
           'confirmationSeeded':False, 'gameStarted':False, 'httpPayloadFetched':False}
write(target/'accepted-baseline-clone.json', receipt)
try:
    for tree in ('install', 'UserData'):
        shutil.copytree(source/tree, target/tree, copy_function=shutil.copyfile)
    copied = inventory(target)
    assert copied == before == inventory(source), 'Source changed or copied bytes/paths differ'
    assert all(path.stat().st_nlink == 1 for tree in ('install','UserData')
               for path in (target/tree).rglob('*') if path.is_file()), 'Destination must own file inodes'
    receipt.update(completed=True, passed=True, files=copied, fileCount=len(copied),
                   totalBytes=sum(row['size'] for row in copied.values()), byValue=True)
finally:
    write(target/'accepted-baseline-clone.json', receipt)
