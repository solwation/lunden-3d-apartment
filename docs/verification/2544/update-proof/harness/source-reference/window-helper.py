"""Root-only real Shipping desktop smoke; captures ONLY a window with our exact child's _NET_WM_PID."""
import argparse,ctypes as C,ctypes.util,hashlib,json,os,re,signal,subprocess,time
from pathlib import Path
from PIL import Image


PRESEEDED_GAME_USER_SETTINGS = ';METADATA=(Diff=true, UseCommands=true)\n[ScalabilityGroups]\nsg.ResolutionQuality=50\nsg.ViewDistanceQuality=0\nsg.AntiAliasingQuality=0\nsg.ShadowQuality=0\nsg.GlobalIlluminationQuality=0\nsg.ReflectionQuality=0\nsg.PostProcessQuality=0\nsg.TextureQuality=0\nsg.EffectsQuality=0\nsg.FoliageQuality=0\nsg.ShadingQuality=0\nsg.LandscapeQuality=0\n\n[/Script/Engine.GameUserSettings]\nbUseVSync=False\nbUseDynamicResolution=False\nResolutionSizeX=640\nResolutionSizeY=360\nLastUserConfirmedResolutionSizeX=640\nLastUserConfirmedResolutionSizeY=360\nFullscreenMode=2\nLastConfirmedFullscreenMode=2\nPreferredFullscreenMode=2\nDisplayID=\nDisplayIndex=-1\nLastUserConfirmedDisplayID=\nLastUserConfirmedDisplayIndex=-1\nVersion=5\nAudioQualityLevel=0\nLastConfirmedAudioQualityLevel=0\nFrameRateLimit=0.000000\nDynamicResolutionFrameTarget=0.000000\nDesiredScreenWidth=1280\nbUseDesiredScreenHeight=False\nDesiredScreenHeight=720\nLastUserConfirmedDesiredScreenWidth=1280\nLastUserConfirmedDesiredScreenHeight=720\nLastRecommendedScreenWidth=-1.000000\nLastRecommendedScreenHeight=-1.000000\nLastCPUBenchmarkResult=-1.000000\nLastGPUBenchmarkResult=-1.000000\nLastGPUBenchmarkMultiplier=1.000000\nbUseHDRDisplayOutput=False\nbUseHDRDisplayCalibration=False\nHDRDisplayOutputNits=1000\nHDRPaperWhiteNits=203.000000\nHDRUILuminanceNits=203.000000\nbIsHDRUILuminanceSeparate=False\n\n'

class Attributes(C.Structure):
    _fields_=[(n,t) for n,t in [('x',C.c_int),('y',C.c_int),('width',C.c_int),('height',C.c_int),('border_width',C.c_int),('depth',C.c_int),('visual',C.c_void_p),('root',C.c_ulong),('c_class',C.c_int),('bit_gravity',C.c_int),('win_gravity',C.c_int),('backing_store',C.c_int),('backing_planes',C.c_ulong),('backing_pixel',C.c_ulong),('save_under',C.c_int),('colormap',C.c_ulong),('map_installed',C.c_int),('map_state',C.c_int),('all_event_masks',C.c_long),('your_event_mask',C.c_long),('do_not_propagate_mask',C.c_long),('override_redirect',C.c_int),('screen',C.c_void_p)]]
class ImageHeader(C.Structure):
    _fields_=[('width',C.c_int),('height',C.c_int),('xoffset',C.c_int),('format',C.c_int),('data',C.c_void_p),('byte_order',C.c_int),('bitmap_unit',C.c_int),('bitmap_bit_order',C.c_int),('bitmap_pad',C.c_int),('depth',C.c_int),('bytes_per_line',C.c_int),('bits_per_pixel',C.c_int),('red_mask',C.c_ulong),('green_mask',C.c_ulong),('blue_mask',C.c_ulong)]
class ClientData(C.Union):
    _fields_=[('b',C.c_char*20),('s',C.c_short*10),('l',C.c_long*5)]
class Client(C.Structure):
    _fields_=[('type',C.c_int),('serial',C.c_ulong),('send_event',C.c_int),('display',C.c_void_p),('window',C.c_ulong),('message_type',C.c_ulong),('format',C.c_int),('data',ClientData)]
class Event(C.Union):
    _fields_=[('xclient',Client),('pad',C.c_long*24)]

class X11:
    def __init__(self):
        self.x=C.CDLL(ctypes.util.find_library('X11'));self.errors=[]
        sig={'XOpenDisplay':([C.c_char_p],C.c_void_p),'XCloseDisplay':([C.c_void_p],C.c_int),'XDefaultRootWindow':([C.c_void_p],C.c_ulong),'XInternAtom':([C.c_void_p,C.c_char_p,C.c_int],C.c_ulong),'XFree':([C.c_void_p],C.c_int),'XQueryTree':([C.c_void_p,C.c_ulong,C.POINTER(C.c_ulong),C.POINTER(C.c_ulong),C.POINTER(C.POINTER(C.c_ulong)),C.POINTER(C.c_uint)],C.c_int),'XGetWindowProperty':([C.c_void_p,C.c_ulong,C.c_ulong,C.c_long,C.c_long,C.c_int,C.c_ulong,C.POINTER(C.c_ulong),C.POINTER(C.c_int),C.POINTER(C.c_ulong),C.POINTER(C.c_ulong),C.POINTER(C.POINTER(C.c_ubyte))],C.c_int),'XGetWindowAttributes':([C.c_void_p,C.c_ulong,C.POINTER(Attributes)],C.c_int),'XGetImage':([C.c_void_p,C.c_ulong,C.c_int,C.c_int,C.c_uint,C.c_uint,C.c_ulong,C.c_int],C.c_void_p),'XGetPixel':([C.c_void_p,C.c_int,C.c_int],C.c_ulong),'XDestroyImage':([C.c_void_p],C.c_int),'XSendEvent':([C.c_void_p,C.c_ulong,C.c_int,C.c_long,C.POINTER(Event)],C.c_int),'XFlush':([C.c_void_p],C.c_int),'XSync':([C.c_void_p,C.c_int],C.c_int)}
        for n,(args,result) in sig.items():f=getattr(self.x,n);f.argtypes=args;f.restype=result
        self.callback=C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_void_p)(lambda d,e:self.errors.append('X11 request error')or 0)
        self.x.XSetErrorHandler.argtypes=[C.c_void_p];self.x.XSetErrorHandler.restype=C.c_void_p
        self.old_handler=self.x.XSetErrorHandler(C.cast(self.callback,C.c_void_p))
        self.display=self.x.XOpenDisplay(None)
        if not self.display:raise RuntimeError('XOpenDisplay failed; no capture or game launch')
        self.pid_atom=self.atom('_NET_WM_PID')
    def atom(self,name):return self.x.XInternAtom(self.display,name.encode(),0)
    def pid(self,window):
        typ=C.c_ulong();fmt=C.c_int();count=C.c_ulong();after=C.c_ulong();data=C.POINTER(C.c_ubyte)()
        code=self.x.XGetWindowProperty(self.display,window,self.pid_atom,0,1,0,6,C.byref(typ),C.byref(fmt),C.byref(count),C.byref(after),C.byref(data))
        try:return int(C.cast(data,C.POINTER(C.c_ulong))[0])if code==0 and typ.value==6 and fmt.value==32 and count.value==1 else None
        finally:
            if data:self.x.XFree(data)
    def owned(self,pid):
        todo=[self.x.XDefaultRootWindow(self.display)];seen=set();owned=[]
        while todo:
            window=todo.pop()
            if window in seen:continue
            seen.add(window)
            if len(seen)>20000:raise RuntimeError('X11 tree bound exceeded')
            # No window title/property other than ownership PID is requested.
            if self.pid(window)==pid:
                a=Attributes()
                if self.x.XGetWindowAttributes(self.display,window,C.byref(a))and a.map_state==2 and a.width>1 and a.height>1:owned.append((window,a.width,a.height))
            root=C.c_ulong();parent=C.c_ulong();children=C.POINTER(C.c_ulong)();count=C.c_uint()
            if self.x.XQueryTree(self.display,window,C.byref(root),C.byref(parent),C.byref(children),C.byref(count)):
                try:todo.extend(children[i]for i in range(count.value))
                finally:
                    if children:self.x.XFree(children)
        return sorted(owned,key=lambda w:w[1]*w[2],reverse=True)
    def capture(self,pid,window,width,height,path):
        if self.pid(window)!=pid:raise RuntimeError('Window no longer belongs to exact game PID')
        if not 1<width<=3840 or not 1<height<=2160:raise RuntimeError('Unexpected owned-window dimensions')
        image=self.x.XGetImage(self.display,window,0,0,width,height,C.c_ulong(-1).value,2)
        if not image:raise RuntimeError('XGetImage failed')
        try:
            h=C.cast(image,C.POINTER(ImageHeader)).contents;masks=[h.red_mask,h.green_mask,h.blue_mask]
            if not all(masks):raise RuntimeError('Expected TrueColor masks')
            shifts=[(m&-m).bit_length()-1 for m in masks];maximum=[m>>s for m,s in zip(masks,shifts)]
            rgb=bytearray(width*height*3);i=0
            for y in range(height):
                for x in range(width):
                    value=self.x.XGetPixel(image,x,y)
                    for m,s,maximum_value in zip(masks,shifts,maximum):rgb[i]=round(((value&m)>>s)*255/maximum_value);i+=1
            Image.frombytes('RGB',(width,height),bytes(rgb)).save(path)
            return {'window':window,'ownerPID':pid,'width':width,'height':height,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'distinctRGB':len(set(zip(rgb[0::3],rgb[1::3],rgb[2::3]))),'privacy':'Only exact child PID window drawable captured; no desktop/window-title capture'}
        finally:self.x.XDestroyImage(image)
    def close_window(self,pid,window):
        if self.pid(window)!=pid:raise RuntimeError('Refuse WM_DELETE to foreign window')
        event=Event();event.xclient.type=33;event.xclient.send_event=1;event.xclient.display=self.display;event.xclient.window=window;event.xclient.message_type=self.atom('WM_PROTOCOLS');event.xclient.format=32;event.xclient.data.l[0]=self.atom('WM_DELETE_WINDOW');event.xclient.data.l[1]=0
        sent=self.x.XSendEvent(self.display,window,0,0,C.byref(event));self.x.XFlush(self.display);return bool(sent)
    def close(self):
        self.x.XCloseDisplay(self.display);self.x.XSetErrorHandler(self.old_handler)

def write(path,value):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(value,indent=2)+'\n');tmp.replace(path)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--startup-timeout',type=float,default=180);p.add_argument('--alive-seconds',type=float,default=20);p.add_argument('--close-timeout',type=float,default=45);p.add_argument('--execute',action='store_true');p.add_argument('--vulkan-icd',type=Path,default=Path('/usr/share/vulkan/icd.d/lvp_icd.json'));p.add_argument('--library-path',help='Optional matching Native library prefix, per process only');a=p.parse_args()
    archive=a.archive.resolve();out=a.out.resolve();binary=archive/'Engine/Binaries/Linux/UnrealGame-Linux-Shipping';project=archive/'Lunden/Lunden.uproject'
    command=[str(binary),'../../../Lunden/Lunden.uproject',f'-UserDir={out}/UserData','-vulkan','-sm5','-AllowCPUDevices','-windowed','-nohighdpi','-ResX=640','-ResY=360','-nosplash','-stdout','-FullStdOutLogOutput',f'-abslog={out}/game.log']
    if not a.execute:print(json.dumps({'command':command,'cwd':str(binary.parent),'gameStarted':False,'requestOnly':'CPU Vulkan SM5 diagnostic; actual RHI/quality must be read from available logs, no Lumen/Windows/performance parity'},indent=2));return 0
    if not a.vulkan_icd.is_file():raise RuntimeError('Explicit CPU Vulkan ICD missing')
    env=os.environ.copy();env['VK_DRIVER_FILES']=str(a.vulkan_icd.resolve());env['VK_ICD_FILENAMES']=str(a.vulkan_icd.resolve());env['SDL_VIDEODRIVER']='x11';env['SDL_VIDEO_DRIVER']='x11'
    if a.library_path:env['LD_LIBRARY_PATH']=a.library_path+(':'+env['LD_LIBRARY_PATH']if env.get('LD_LIBRARY_PATH')else'')
    if not binary.is_file():raise RuntimeError('Archived Shipping runtime missing')
    info_path=archive/'build-info.json'
    info=json.loads(info_path.read_text())
    runtime_sha=hashlib.sha256(binary.read_bytes()).hexdigest()
    if(info.get('platform')!='linux-x64' or info.get('engineVersion')!='5.8.4'
       or info.get('runtime',{}).get('path')!='Engine/Binaries/Linux/UnrealGame-Linux-Shipping'
       or info.get('runtime',{}).get('sha256')!=runtime_sha
       or info.get('import',{}).get('gate')!='passed' or not info.get('builtUtc')
       or not re.fullmatch('[a-f0-9]{40}',str(info.get('commit','')))
       or not re.fullmatch('[a-f0-9]{40}',str(info.get('releaseScriptBlob','')))):
        raise RuntimeError('Completed Linux build-info/runtime provenance mismatch')
    # The descriptor can legitimately be inside the actual cooked pak/IoStore set.
    containers={ext:sorted(f for f in (archive/'Lunden/Content/Paks').rglob('*'+ext)if f.is_file()and f.stat().st_size>0)for ext in('.pak','.utoc','.ucas')}
    if not all(containers.values()):raise RuntimeError('Actual nonempty cooked pak/utoc/ucas containers required')
    if out.exists() or not out.is_relative_to(Path('/home/devcontainers/.local/state/lunden-codex-20261127/2422')):raise RuntimeError('Require fresh private S2422 output and UserDir')
    out.mkdir(parents=True);(out/'UserData').mkdir()
    profile_path=out/'UserData/Saved/Config/Linux/GameUserSettings.ini'
    profile_path.parent.mkdir(parents=True)
    profile_path.write_text(PRESEEDED_GAME_USER_SETTINGS)
    profile_sha=hashlib.sha256(profile_path.read_bytes()).hexdigest()
    write(out/'preseed-profile.json',{'path':str(profile_path),'sha256':profile_sha,'content':PRESEEDED_GAME_USER_SETTINGS,'source':'Observed v2 normal GameUserSettings.ini; only three stored mode values changed 1 to 2','currentAndConfirmedMode':'2 = Windowed','preferredModeLimit':'PreferredFullscreenMode=2 is preserved as explicitly requested; UE GetPreferredFullscreenMode maps every nonzero value to WindowedFullscreen. Actual current mode uses FullscreenMode=2.','actualWindowAuthority':'Own PID X11 drawable width/height; no DPI attribution or predicted resolution pass'})
    x=X11();proc=None;result={'completed':False,'passed':False,'command':command,'cwd':str(binary.parent),'requestedProfile':'640x360 normal GUS Windowed mode2 preseed, nohighdpi CPU Vulkan SM5; actual own drawable dimensions control claim; no DPI cause claim','preseedProfileSHA256':profile_sha,'actualOuterExitCode':None,'outerProvenance':'Root records actual tool/shell outer status; never inferred','shaderAndSceneAcceptance':'Not established by process/window smoke; Root reviews raw own-window image and actual Shipping logs'};write(out/'outcome.json',result);start=time.monotonic()
    try:
        result['binarySHA256']=runtime_sha
        result['buildInfo']={'path':str(info_path),'sha256':hashlib.sha256(info_path.read_bytes()).hexdigest(),'platform':info['platform'],'commit':info['commit'],'builtUtc':info['builtUtc'],'runtimeSHA256Matched':True,'looseUprojectExists':project.is_file(),'descriptorPolicy':'May reside inside cooked containers'}
        result['cookedContainers']={k:[{'path':str(f.relative_to(archive)),'size':f.stat().st_size}for f in rows]for k,rows in containers.items()}
        result['requestedChildEnvironment']={k:env[k]for k in('SDL_VIDEODRIVER','SDL_VIDEO_DRIVER','VK_DRIVER_FILES','VK_ICD_FILENAMES')}
        result['vulkanICD']={'path':str(a.vulkan_icd.resolve()),'sha256':hashlib.sha256(a.vulkan_icd.read_bytes()).hexdigest(),'libraryPathPrefix':a.library_path,'policy':'Explicit per-process software ICD; actual selected device remains a log/runtime observation'}
        with (out/'console.log').open('wb')as log:
            proc=subprocess.Popen(command,cwd=binary.parent,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,env=env);result['pid']=proc.pid;write(out/'outcome.json',result)
            deadline=time.monotonic()+a.startup_timeout;window=None
            while time.monotonic()<deadline and proc.poll()is None:
                owned=x.owned(proc.pid)
                if owned:window=owned[0];break
                time.sleep(.25)
            if window is None:raise RuntimeError('No mapped window with exact child _NET_WM_PID before exit/deadline')
            alive=time.monotonic()
            while time.monotonic()-alive<a.alive_seconds:
                if proc.poll()is not None:raise RuntimeError('Shipping process exited before liveness observation finished')
                time.sleep(.25)
            owned=x.owned(proc.pid)
            if not owned:raise RuntimeError('Owned game window disappeared')
            window,width,height=owned[0];result['image']=x.capture(proc.pid,window,width,height,out/'shipping-window.png');result['aliveSecondsAfterWindow']=round(time.monotonic()-alive,3)
            result['wmDeleteSent']=x.close_window(proc.pid,window);write(out/'outcome.json',result)
            if not result['wmDeleteSent']:raise RuntimeError('WM_DELETE event could not be sent')
            try:result['gameExitCode']=proc.wait(timeout=a.close_timeout)
            except subprocess.TimeoutExpired:raise RuntimeError('Shipping ignored WM_DELETE; clean exit not established')
            result['completed']=True;result['passed']=result['gameExitCode']==0 and result['image']['distinctRGB']>1
    except BaseException as error:result['error']=repr(error)
    finally:
        if proc is not None and proc.poll()is None:
            result['forcedCleanup']=True
            try:os.killpg(proc.pid,signal.SIGTERM);proc.wait(timeout=10)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=10)
            except ProcessLookupError:proc.wait(timeout=10)
        if proc is not None:result['gameExitCode']=proc.returncode
        result['elapsedSeconds']=round(time.monotonic()-start,3);result['x11Errors']=x.errors;write(out/'outcome.json',result);x.close()
    return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
