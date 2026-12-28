"""Wheel/Tab behavior in the upper, scrollable part of the sidebar."""
from ui_windows import *
from ui_review import box
from PIL import ImageChops
def sidebar(dpi):
    proc=subprocess.Popen([str(exe)],cwd=exe.parent)
    record=dict(exe_sha256=sha,target=dpi)
    try:
        until=time.monotonic()+35
        while not windows(proc.pid) and time.monotonic()<until:time.sleep(.05)
        time.sleep(3)
        h,title,_=windows(proc.pid)[-1]
        record.update(title=title,monitor=monitor(h))
        u.SetForegroundWindow(h)
        for mode in ('initial','max'):
            if mode=='max':u.ShowWindow(h,3);time.sleep(1.1)
            bounds=box(h)
            x,y,r,b=bounds
            scale=dpi/96
            data=record[mode]={'rect':bounds,'changes':[]}
            u.SetCursorPos(x+int(95*scale),y+int(180*scale))
            time.sleep(.25)
            def snap(stage):
                time.sleep(.3)
                frame=ImageGrab.grab(bbox=(x,y,x+int((390 if APP=='Freeda' else 340)*scale),b))
                frame.save(out/(str(dpi)+'-'+mode+'-'+stage+'.png'))
                return frame
            a=snap('top')
            for tag,count in [('mid',3),('end',32),('return',-37)]:
                for _ in range(abs(count)):
                    u.mouse_event(0x800,0,0,-120 if count>0 else 120,0)
                    time.sleep(.022)
                img=snap(tag)
                data['changes'].append(ImageChops.difference(a,img).getbbox())
            u.SetCursorPos(4,4)
            for i in range(10):
                if not press(h,9):break
                if i in (0,4,9):snap('tab'+str(i+1))
        return record
    finally:
        for hw,_,_ in windows(proc.pid):u.PostMessageW(hw,16,0,0)
        try:proc.wait(4)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
records=[]
try:
    for dpi in [96,120,144]:
        scale(dpi)
        records.append(sidebar(dpi))
        print('SIDEBAR',records[-1],flush=True)
        (out/'sidebar.json').write_text(json.dumps(records,indent=2))
finally:scale(96)
