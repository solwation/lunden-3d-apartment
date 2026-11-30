from pathlib import Path
import os,json,datetime
mounts=[line for line in Path('/proc/self/mountinfo').read_text().splitlines() if ' - tracefs ' in line or ' - debugfs ' in line]
result={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'uid':os.getuid(),'tracefsOrDebugfsMounts':mounts,'tracefsListedInProcFilesystems':any(line.split()[-1]=='tracefs' for line in Path('/proc/filesystems').read_text().splitlines()),'paths':[],'collectionEnabledByThisCheck':False,'eventDataRead':False,'existingFilterContentsRead':False,'configurationWritten':False}
for name in ['/sys/kernel/tracing','/sys/kernel/debug/tracing','/sys/kernel/tracing/instances','/sys/kernel/tracing/events/signal/signal_generate/format','/sys/kernel/tracing/events/signal/signal_deliver/format','/sys/kernel/tracing/events/signal/signal_generate/filter','/sys/kernel/tracing/events/signal/signal_deliver/filter','/sys/kernel/tracing/set_event_pid']:
 p=Path(name);item={'path':name,'readable':os.access(p,os.R_OK),'writable':os.access(p,os.W_OK),'searchable':os.access(p,os.X_OK)}
 try:
  s=p.stat();item.update({'exists':True,'mode':oct(s.st_mode&0o777),'uid':s.st_uid,'gid':s.st_gid})
  if p.name=='format' and p.is_file():item['format']=p.read_text()
  if p.name=='instances' and p.is_dir():item['existingInstanceCount']=sum(1 for _ in p.iterdir())
 except OSError as e:item.update({'exists':False if isinstance(e,FileNotFoundError) else None,'error':type(e).__name__+': '+str(e)})
 result['paths'].append(item)
print(json.dumps(result,indent=2))
