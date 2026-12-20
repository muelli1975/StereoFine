from desktop import *
exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
fixture=exe.parent/'QA-Prompt.txt';fixture.write_text('Create a landscape.',encoding='utf-8')
(exe.parent/'settings.json').write_text(json.dumps(dict(language='de',assistant_system_prompt=str(fixture),use_system_prompt=False)),encoding='utf-8')
p=subprocess.Popen([str(exe)],cwd=exe.parent)
try:
    w=waitlook(lambda:next((h for h in windows(p.pid) if 'Dreamhild' in title(h)),None),60)
    assert w,'no main window'
    user.ShowWindow(W.HWND(w),3);user.SetForegroundWindow(W.HWND(w));time.sleep(1)
    def click_text(h,labels):
        rows=scans(h);xy=position(rows,labels)
        if not xy:
            xy=next(((r[1]+r[3]/2,r[2]+r[4]/2) for r in rows if any(norm(l).replace(' ','') in r[0].replace(' ','') for l in labels)),None)
        assert xy,[r[-1] for r in rows]
        xyclick(*xy)
    click_text(w,['Prompt-Assistenz','Prompt-Assistent','Prompt Assistant','Assistenz','Assistant'])
    assistant=waitlook(lambda:next((h for h in windows(p.pid) if 'ssist' in title(h)),None),15)
    assert assistant,[title(h) for h in windows(p.pid)]
    user.FindWindowW.argtypes=[W.LPCWSTR,W.LPCWSTR];user.FindWindowW.restype=W.HWND
    user.GetMenuItemRect.argtypes=[W.HWND,W.HMENU,W.UINT,ctypes.POINTER(W.RECT)]
    for selected in (0,1):
        time.sleep(.45)
        click_text(assistant,['Dreamhild-Standard','Dreamhild default'] if not selected else ['QA-Prompt.txt','QA Prompt'])
        popup=waitlook(lambda:user.FindWindowW('#32768',None),5);assert popup
        handle=user.SendMessageW(popup,0x01E1,0,0);assert handle
        time.sleep(.35)
        marks=[];rects=[]
        for i in (0,1):
            r=W.RECT();assert user.GetMenuItemRect(None,handle,i,ctypes.byref(r));rects.append(r)
            rgb=np.asarray(ImageGrab.grab((r.left,r.top,r.left+24,r.bottom)).convert('RGB'))
            marks.append(int(np.all(rgb==[198,169,94],axis=2).sum()))
        ImageGrab.grab(geometry(popup)).convert('RGB').save(out/('systemprompt-'+str(selected)+'.png'))
        assert marks[selected]>=4 and marks[1-selected]==0,(selected,marks)
        if selected==0:
            r=rects[1];xyclick(r.left+65,(r.top+r.bottom)//2)
        else:key(27)
        print('SYSTEM_PROMPT_VERIFIED',selected,marks,flush=True)
finally:
    p.terminate();p.wait(timeout=10)
