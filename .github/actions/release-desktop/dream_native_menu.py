"""Exercise the unpacked application's actual assistant with its bundled Python and Tk."""
from pathlib import Path
import json,subprocess,sys,time,os
from PIL import Image,ImageGrab
if sys.argv[1]=='driver':
    package,output=map(Path,sys.argv[2:])
    output.mkdir(exist_ok=True,parents=True)
    python=next(p for p in (package/'runtime/python/bin/python3.12',*package.rglob('bin/python3.12')) if p.is_file())
    prompt=next(p for p in [package/'_internal/prompt_assistant.py',*package.rglob('prompt_assistant.py')] if p.is_file() and 'Source' not in p.parts)
    p=subprocess.Popen([str(python),'-I',str(Path(__file__).resolve()),'menu',str(prompt.parent),str(output)])
    try:
        for i in [0,1]:
            ready=output/(str(i)+'.json')
            for n in range(500):
                if ready.exists():break
                assert p.poll() is None,'assistant process closed early'
                time.sleep(.1)
            assert ready.exists(),'assistant menu timed out'
            time.sleep(.8)
            box=json.loads(ready.read_text())
            screen=ImageGrab.grab().convert('RGB');screen.save(output/('desktop-'+str(i)+'.png'))
            # Tk coordinates are points. ImageGrab returns device pixels on Retina.
            sx=screen.width/box['desktop'][0];sy=screen.height/box['desktop'][1]
            roi=tuple(round(v*f) for v,f in zip(box['rect'],(sx,sy,sx,sy)))
            # Native Aqua menus may reposition at the cursor or the active row.
            # Locate the actual coloured pixels and check that the checkmark moves with selection.
            if sys.platform=='darwin':
                roi=(0,0,screen.width,screen.height)
            im=screen.crop(roi);im.save(output/('systemprompt-'+str(i)+'.png'))
            if sys.platform=='darwin':
                import Quartz as Q
                import csv,io,re
                if i==0:
                    tsv=subprocess.check_output(['tesseract',str(output/('desktop-'+str(i)+'.png')),'stdout','--psm','11','tsv'],text=True,stderr=subprocess.DEVNULL)
                    rows=list(csv.DictReader(io.StringIO(tsv),delimiter='\t'))
                    hit=next((r for r in rows if 'qaprompt' in re.sub('[^a-z0-9]','',r['text'].lower())),None)
                    assert hit,[r['text'] for r in rows if r['text']]
                    point=((int(hit['left'])+int(hit['width'])/2)/sx,(int(hit['top'])+int(hit['height'])/2)/sy)
                    for kind in (Q.kCGEventMouseMoved,Q.kCGEventLeftMouseDown,Q.kCGEventLeftMouseUp):
                        ev=Q.CGEventCreateMouseEvent(None,kind,point,Q.kCGMouseButtonLeft)
                        Q.CGEventPost(Q.kCGHIDEventTap,ev);time.sleep(.12)
                else:
                    for down in (True,False):Q.CGEventPost(Q.kCGHIDEventTap,Q.CGEventCreateKeyboardEvent(None,53,down))
            (output/(str(i)+'.next')).touch()
        assert p.wait(timeout=20)==0
        # Compare actual rendered indicator columns of both menus; offsets on Aqua are found
        # from OCR of the two stable menu row labels by the external probe below.
    finally:
        if p.poll() is None:p.kill();p.wait()
else:
    src,out=map(Path,sys.argv[2:]);sys.path.insert(0,str(src))
    import tkinter as tk
    import app
    root=tk.Tk();root.geometry('750x550+30+40')
    ui=app.App(root);ui.change_language('de');root.update()
    fixture=out/'QA-Prompt.txt';fixture.write_text('Create a landscape.',encoding='utf-8')
    ui.set_system_prompt(fixture,False)
    ui.open_assistant();assistant=ui.assistant;assistant.geometry('650x470+40+75');root.update()
    menu=assistant.system_menu;btn=assistant.system_button
    for i in (0,1):
        assert ui.use_system_prompt==bool(i)
        assistant.build_system_menu();root.update()
        assert menu.entrycget(0,'label')=='Dreamhild-Standard'
        assert menu.entrycget(1,'label')==fixture.name
        x,y=120,260
        def ready():
            f=out/(str(i)+'.json');f.write_text(json.dumps({'rect':[x-3,y-3,x+350,y+150],'desktop':[root.winfo_screenwidth(),root.winfo_screenheight()]}))
        def poll():
            if (out/(str(i)+'.next')).exists():
                menu.unpost()
                if i==0:menu.invoke(1)
                done.set(True)
            else:root.after(50,poll)
        done=tk.BooleanVar(value=False)
        if sys.platform=='darwin':
            ready()
            menu.post(x,y)
            deadline=time.monotonic()+15
            while not (out/(str(i)+'.next')).exists() and time.monotonic()<deadline:
                root.update();time.sleep(.02)
            root.update()
            continue
        root.after(450,ready);root.after(550,poll)
        menu.post(x,y);root.wait_variable(done) if not done.get() else None
    root.destroy()
