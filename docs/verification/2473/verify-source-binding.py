"""Read-only reproduction of the six-function historical comparison; no editor."""
from pathlib import Path
import ast,hashlib,json,subprocess
ROOT=Path(__file__).resolve().parents[3]
CURRENT='add4f260f5cfacd7f0ce61bb603183fa561ea496'
HISTORICAL='53ad36797de7750ee9c71ffe95279fa944cf0b2c'
FILE='tools/unreal-engine/run-linux.py'
NAMES=['cancellation_signals','write_result','child_pids','owner_managed_service','stop_children','run_process']
def read(revision):return subprocess.check_output(['git','show',f'{revision}:{FILE}'],cwd=ROOT)
def functions(raw):return {node.name:ast.dump(node,include_attributes=False) for node in ast.parse(raw).body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name in NAMES}
old=read(HISTORICAL);current=read(CURRENT);before=functions(old);after=functions(current)
assert set(before)==set(after)==set(NAMES)
rows=[{'function':name,'same':before[name]==after[name],'historicalCanonicalAstSha256':hashlib.sha256(before[name].encode()).hexdigest(),'currentCanonicalAstSha256':hashlib.sha256(after[name].encode()).hexdigest()} for name in NAMES]
result={'sourcePath':FILE,'historicalRevision':HISTORICAL,'currentRevision':CURRENT,'historicalFileSha256':hashlib.sha256(old).hexdigest(),'currentFileSha256':hashlib.sha256(current).hexdigest(),'canonicalForm':'ast.dump(function_node, include_attributes=False)','functions':rows,'allSixEqual':all(row['same'] for row in rows),'limit':'This shows no later change in these six functions. It proves neither a signal sender nor a fix for #2473.'}
print(json.dumps(result,indent=2))
