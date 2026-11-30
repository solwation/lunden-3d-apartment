from pathlib import Path
import datetime,json,os,signal,sys,time
folder=Path(sys.argv[1]);handled=[]
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def handler(number,frame):
 handled.append({'signal':number,'at':utc(),'selfPid':os.getpid()})
 (folder/'handled.json').write_text(json.dumps(handled,indent=2)+'\n')
signal.signal(signal.SIGUSR1,handler)
(folder/'target-ready.json').write_text(json.dumps({'pid':os.getpid(),'at':utc(),'signal':int(signal.SIGUSR1)})+'\n')
end=time.monotonic()+20
while not (folder/'send-approved').exists() and time.monotonic()<end:time.sleep(.02)
if not (folder/'send-approved').exists():raise SystemExit(3)
os.kill(os.getpid(),signal.SIGUSR1)
time.sleep(.3)
assert len(handled)==1 and handled[0]['signal']==int(signal.SIGUSR1)
(folder/'target-completed.json').write_text(json.dumps({'at':utc(),'pid':os.getpid(),'handledSignals':handled,'result':'known self-sent signal delivered'})+'\n')
