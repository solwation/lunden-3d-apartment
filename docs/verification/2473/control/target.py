from pathlib import Path
import datetime,json,os,sys,time
folder=Path(sys.argv[1]); code=int(sys.argv[2])
stat=Path('/proc/self/stat').read_text();tail=stat[stat.rfind(')')+2:].split()
record={'pid':os.getpid(),'uid':os.getuid(),'startTicks':tail[19],'parentPid':os.getppid(),'processGroup':os.getpgrp(),'sessionId':os.getsid(0),'exe':str(Path('/proc/self/exe').resolve()),'argv':Path('/proc/self/cmdline').read_bytes().decode().split('\0')[:-1],'startedUtc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'plannedExitCode':code,'sleepSeconds':8}
(folder/'target-start.json').write_text(json.dumps(record,indent=2)+'\n')
time.sleep(8)
record['exitIntentUtc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
(folder/'target-exit-intent.json').write_text(json.dumps(record,indent=2)+'\n')
raise SystemExit(code)
