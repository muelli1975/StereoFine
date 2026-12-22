"""Measure the shipped StereoFine dialogs in a disposable Windows extraction."""
import ctypes
from ctypes import wintypes as W
import importlib.abc, importlib.util
import json, os, sys, time, threading, subprocess
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from PyInstaller.archive.readers import CArchiveReader
exe=next(Path('extracted').rglob('StereoFine.exe')).resolve()
sys.frozen=True
sys._MEIPASS=str(exe.parent/'_internal')
sys.executable=str(exe)
class Shipped(importlib.abc.MetaPathFinder,importlib.abc.Loader):
    def __init__(self):
        a=CArchiveReader(str(exe));self.pyz=a.open_embedded_archive('PYZ.pyz')
    def find_spec(self,name,path=None,target=None):
        if name.split('.')[0]=='stereofine' and name in self.pyz.toc:
            return importlib.util.spec_from_loader(name,self,is_package=self.pyz.toc[name][0]==1)
    def create_module(self,spec):return None
    def exec_module(self,mod):
        mod.__file__=str(exe.parent/'_internal'/(mod.__name__.replace('.','/')+'.py'))
        exec(self.pyz.extract(mod.__name__),mod.__dict__)
sys.meta_path.insert(0,Shipped())

import customtkinter as ctk
from stereofine import app_dialogs as dialogs
from stereofine.dialog_buttons import DialogButton
ctk.set_appearance_mode('dark')
win=ctk.CTk()
win.app_dir=exe.parent
win.geometry('870x610+60+40')
win.update()
from unittest.mock import patch
from PIL import Image,ImageGrab
import tkinter as tk
from tkinter import ttk
import time,os,ctypes
from pathlib import Path
after=sys.argv[-1]=='candidate'
def settle(t=.25):
    end=time.monotonic()+t
    while time.monotonic()<end:
        win.update();time.sleep(.005)
def walk(w):
    yield w
    for ch in w.winfo_children():yield from walk(ch)
def dim(w):return (w.winfo_width(),w.winfo_height())
frames={}
def watch(e):
    w=e.widget
    if isinstance(w,tk.Toplevel) and w.winfo_exists() and w.winfo_ismapped() and float(w.attributes('-alpha'))>0:
        l=frames.setdefault(w,[])
        if not l or dim(w)!=l[-1]:l.append(dim(w))
for seq in ('<Map>','<Configure>'):win.bind_all(seq,watch,add='+')
def check(w,label):
    settle()
    l=frames.get(w,[])
    print('OBSERVED',sys.argv[-1],label,w.title(),l,'final',dim(w),flush=True)
    assert w.winfo_viewable() and l
    if after:assert l==[dim(w)] and dim(w)[0]>200,(label,l,dim(w))
    frames.clear()
def border(w,b,label):
    if not after:return
    u=ctypes.windll.user32
    w.lift();w.focus_force();settle()
    x,y=b.winfo_rootx(),b.winfo_rooty()
    width,height=dim(b)
    def grab(state,color):
        settle(.35)
        ctypes.windll.dwmapi.DwmFlush()
        im=ImageGrab.grab((x,y,x+width,y+height)).convert('RGB')
        im.save('desktop-evidence/'+label+'-'+state+'.png')
        assert sum(im.getpixel((i,0))==color for i in range(width))>.7*width,(label,state,im.getpixel((5,0)))
    u.SetCursorPos(x+width//2,y+height//2)
    grab('hover',(156,124,56))
    u.SetCursorPos(w.winfo_rootx()+3,w.winfo_rooty()+3)
    b.focus_force()
    grab('focus',(198,169,94))

def buttons(w,cancel,accept,name):
    settle()
    assert all(isinstance(b,DialogButton) for b in (cancel,accept))
    assert cancel.winfo_rootx()+cancel.winfo_width()<=accept.winfo_rootx()
    assert accept.winfo_rootx()+accept.winfo_width()<=w.winfo_rootx()+w.winfo_width()
    for b in (cancel,accept):
        assert ttk.Style(b).lookup(b.cget('style'),'foreground',())=='#f2f2f2'
    border(w,cancel,name+'-cancel')
    border(w,accept,name+'-accept')
    print('VERIFIED',name,cancel.cget('text'),accept.cget('text'),flush=True)
for lang in ('de','en'):
    for idx,ask in enumerate((dialogs.askyesno,)):
        def drive(w,ref=None):
            cancel=w.initial_focus
            buttons(w,cancel,cancel.master.children['accept'],lang+str(idx))
            cancel.invoke()
        with patch.object(dialogs.ActionDialog,'wait_window',drive):
            assert not ask('Test','Sample',parent=win,language=lang,action=('Weiter','Continue'))

    from types import SimpleNamespace
    from stereofine.folder_dialog import FolderSettingsDialog
    from stereofine.i18n import Translator
    win.settings=SimpleNamespace(language=lang)
    win._t=Translator(lang).t
    win._lock_widgets=[]
    win._font=lambda size:ctk.CTkFont(family='Segoe UI',size=size)
    win._current_look_option=lambda: SimpleNamespace(enabled=False)
    win.current=SimpleNamespace(state=SimpleNamespace(exposure=0.2))
    win.color_match_enabled=tk.BooleanVar(value=True)
    win.output_aspect=tk.StringVar(value='maximum')
    w=FolderSettingsDialog(win,[SimpleNamespace(input_root=exe.parent)])
    assert w.apply_button.instate(['disabled'])
    w.selection['aspect'].set(True)
    w._changed()
    assert not w.apply_button.instate(['disabled'])
    buttons(w,w.cancel_button,w.apply_button,lang+'-folder')
    w.cancel_button.invoke()
    assert not w.winfo_exists()
win.destroy()
