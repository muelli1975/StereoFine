"""Measure geometry and retain screen frames from the native release launcher."""
import hashlib,json,os,signal,subprocess as sp,sys,tempfile,time
from pathlib import Path
from PIL import Image,ImageGrab,ImageDraw
app=os.environ["APP"]; mac=sys.platform=='darwin'
def run(*a,**kw):sp.run(list(map(str,a)),check=True,**kw)
if mac:
 import Quartz as Q
 def windows():
  opts=Q.kCGWindowListOptionOnScreenOnly|Q.kCGWindowListExcludeDesktopElements
  items=Q.CGWindowListCopyWindowInfo(opts,Q.kCGNullWindowID)
  return [(i.get('kCGWindowOwnerPID'),i.get('kCGWindowName',''),i['kCGWindowOwnerName'],tuple(round(i['kCGWindowBounds'][k]) for k in ('X','Y','Width','Height'))) for i in items if i['kCGWindowLayer']==0 and i.get('kCGWindowAlpha',1)>0.01]
else:
 from Xlib import display,error
 D=display.Display();root=D.screen().root
 title_atom=D.intern_atom('_NET_WM_NAME')
 utf8_atom=D.intern_atom('UTF8_STRING')
 def window_title(win):
  # ICCCM WM_NAME can expose a UTF-8 Tk title as Latin-1. Use the
  # window manager's UTF-8 property, keeping WM_NAME for older clients.
  title=win.get_full_property(title_atom,utf8_atom)
  if title is not None and title.property_type==utf8_atom and title.format==8:
   try:
    return bytes(title.value).decode('utf-8')
   except UnicodeDecodeError:
    pass
  return str(win.get_wm_name() or '')
 def windows():
  prop=root.get_full_property(D.intern_atom('_NET_CLIENT_LIST'),0)
  found=[]
  for h in prop.value if prop else []:
   win=D.create_resource_object('window',h)
   try:
    opacity=win.get_full_property(D.intern_atom('_NET_WM_WINDOW_OPACITY'),0)
    if opacity is not None and opacity.value[0] < 0x02000000:continue
    pid=win.get_full_property(D.intern_atom('_NET_WM_PID'),0)
    if win.get_attributes().map_state!=2:continue
    geo=win.get_geometry();coords=root.translate_coords(win,0,0)
    found.append((int(pid.value[0]) if pid else 0,window_title(win),' '.join(win.get_wm_class() or ()),(coords.x,coords.y,geo.width,geo.height)))
   except error.XError:pass
  return found
import psutil
def check(exe,label,base):
 out=Path(label);out.mkdir(parents=True,exist_ok=True)
 with (out/'launch.log').open('w') as log:
  # A bare X server can report a mapped client before painting a pixel.
  # Only the test desktop may compare against the measured empty root.
  initial=None
  if not mac and os.environ.get("CHECK_X11_ROOT")=="1":
   initial=ImageGrab.grab().convert('RGB').resize((384,224))
  p=sp.Popen([str(exe)],cwd=exe.parent,stdout=log,stderr=log,start_new_session=True)
  start=time.monotonic();pidset={p.pid};first=None;sizes=[];images=[]
  try:
   while time.monotonic()-start<70:
    try:pidset.update(x.pid for x in psutil.Process(p.pid).children(recursive=True))
    except psutil.NoSuchProcess:pass
    matches=[(pid,title,b) for pid,title,owner,b in windows() if (pid in pidset or app.casefold() in (title+' '+owner).casefold()) and b[2]>50 and b[3]>45]
    if matches:
     now=time.monotonic()
     if first is None:first=now
     ms=round((now-first)*1000);pid,title,b=matches[0]
     if not sizes or sizes[-1][1:]!=[title,list(b)]:sizes.append([ms,title,list(b)])
     if len(images)<8 and ms>=(0,30,70,130,220,400,700,1400)[len(images)]:
      try:images.append((ms,ImageGrab.grab().convert('RGB').resize((384,224))))
      except OSError as e:print('CAPTURE',e,flush=True)
     if ms>=2500:break
    if p.poll() is not None and not matches and not any(psutil.pid_exists(n) for n in pidset):break
    time.sleep(.007)
   if sizes and ms>=2500 and os.environ.get("CHECK_NATIVE_INPUT")=="1":
    from session import exercise
    exercise(p,pid,b,windows,out)
  finally:
   if p.poll() is None:
    try:os.killpg(p.pid,signal.SIGTERM)
    except ProcessLookupError:pass
    try:p.wait(timeout=3)
    except sp.TimeoutExpired:p.kill()
  if not sizes:raise RuntimeError('No native main window: '+str(windows())[:400])
  if not first or ms<2500 or len(images)<2:raise RuntimeError('Desktop capture unavailable')
  from visual import check_panel, visible_samples
  screen=ImageGrab.grab().size
  sheet=Image.new('RGB',(768,((len(images)+1)//2)*244),'white');draw=ImageDraw.Draw(sheet)
  for i,(ms,im) in enumerate(images):
   x=i%2*384;y=i//2*244;sheet.paste(im,(x,y));draw.text((x+3,y+224),str(ms)+' ms',fill='black')
  sheet.save(out/'desktop.jpg',quality=90);(out/'geometry.json').write_text(json.dumps(sizes))
  print('OBSERVED',label,json.dumps(sizes),flush=True)
  # Preserve the unfiltered first frame and geometry even on failure.
  images[0][1].save(out/'first.png')
  visible=visible_samples(images,initial)
  check_panel(visible,sizes[-1][2],screen)
  log.flush()
  if 'Exception in Tkinter callback' in (out/'launch.log').read_text(errors='replace'):
   raise AssertionError('Tk callback failed during startup')
  assert all(max(abs(a-b) for a,b in zip(s[2],sizes[-1][2]))<=2 for s in sizes), 'The native window changed position or size after appearing'


if __name__=='__main__':
 check(Path(sys.argv[1]).resolve(),sys.argv[2],None)
