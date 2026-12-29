"""Summarise the synthetic two-client run. Keep identifiers and raw bridge events out of the report."""
import json
import math
import sys
from pathlib import Path

win, web, packets = map(Path, sys.argv[1:])
def read(file):
    return (win / file).read_text().splitlines()

first, second = ([json.loads(line) for line in read(run+'.frames')] for run in ('first','second'))
result = json.loads((web/'result.json').read_text())
assert result['pass'] and not result['errors'] and result['socketName'] == 'Prov Webb'
assert all(first[-1][k] == second[0][k] for k in ['Position','Yaw','Pitch'])
levels = [tuple(map(float, line.split())) for line in read('first.levels')]
steps = []
for event in read('first.events'):
    if ' key ' not in event:
        continue
    t, _, key, duration = event.split()
    if key not in ('83','87'):
        continue
    t, duration = int(t), int(duration)
    peak = lambda a,b: max(rms for ms,rms,_ in levels if a <= ms-t < b)
    steps.append(dict(key=key,durationMs=duration,priorRmsMax=peak(-2000,-100),walkRmsMax=peak(0,duration)))
assert len(steps)==3 and all(s['walkRmsMax']>s['priorRmsMax']>0 for s in steps)
paired = {}
for stage, n in [('before',2),('walk',3)]:
    line = (packets/f'second-{n}.csv').read_text().splitlines()[1].split(r'\n')[1].split(r'\t')
    assert line[1] == 'Prov Webb'
    peer = [int(line[k])/100 for k in (3,5,4)]
    ms = int(next(e for e in read('second.events') if e.endswith(f' shot {n}')).split()[0])
    own = min(second,key=lambda f:abs(f['ms']-ms))
    assert abs(own['ms']-ms)<1000
    dist = lambda x,y: math.hypot(x[0]-y[0],x[2]-y[2])
    assert dist(own['Position'],result[stage]['peer']['p'])<.01
    assert dist(peer,result[stage]['web']['p'])<.01
    paired[stage]=dict(windowMs=ms,windows=own,received=peer)
assert result['peerMetres']>.35 and result['webMetres']>.35
report=dict(start=first[0],jump=max(first,key=lambda f:f['Position'][1]),
            saved=first[-1],resumed=second[0],steps=steps,paired=paired,
            web={k:result[k] for k in ('stamp','client','browser','http','sockets','blocked','errors','before','after','walk','peerMetres','webMetres')})
print(json.dumps(report,indent=2,ensure_ascii=False))
