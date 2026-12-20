"""Inspect native windows through ordinary keyboard and mouse input in release EXEs."""
import ctypes
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import tempfile
import hashlib
import unicodedata
import traceback
from PIL import Image, ImageGrab, ImageDraw
import psutil
import numpy as np
from rapidocr_onnxruntime import RapidOCR

BASE=Path(__file__).resolve().parent
OUT=Path('captures').resolve(); OUT.mkdir(exist_ok=True)
user=ctypes.WinDLL('user32');user.SetProcessDPIAware()
user.GetForegroundWindow.restype=W.HWND
user.GetWindow.argtypes=[W.HWND,W.UINT];user.GetWindow.restype=W.HWND
user.SendMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM];user.SendMessageW.restype=ctypes.c_ssize_t
user.GetClassLongPtrW.argtypes=[W.HWND,ctypes.c_int];user.GetClassLongPtrW.restype=ctypes.c_size_t
ocr=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if c.isascii() and (c.isalnum() or c==' ')).strip()
def key(code):
    user.keybd_event(code,0,0,0);user.keybd_event(code,0,2,0)
def xyclick(x,y):
    user.SetCursorPos(int(x),int(y));time.sleep(.12)
    user.mouse_event(2,0,0,0,0);user.mouse_event(4,0,0,0,0);time.sleep(.35)
def geometry(w):
    r=W.RECT()
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(W.HWND(w),9,ctypes.byref(r),ctypes.sizeof(r)):
        user.GetWindowRect(W.HWND(w),ctypes.byref(r))
    return r.left,r.top,r.right,r.bottom
def title(w):
    t=ctypes.create_unicode_buffer(512);user.GetWindowTextW(W.HWND(w),t,512);return t.value
def winclass(w):
    t=ctypes.create_unicode_buffer(128);user.GetClassNameW(W.HWND(w),t,128);return t.value
def windows(pid):
    try:pids={pid}|{p.pid for p in psutil.Process(pid).children(recursive=True)}
    except psutil.NoSuchProcess:pids={pid}
    found=[]
    @ctypes.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def visit(w,l):
        p=W.DWORD();user.GetWindowThreadProcessId(w,ctypes.byref(p))
        if p.value in pids and user.IsWindowVisible(w) and title(w) and winclass(w) in ('TkTopLevel','#32770'):
            found.append(w)
        return True
    user.EnumWindows(visit,0);return found
def waitlook(f,seconds):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        v=f()
        if v:return v
        time.sleep(.15)
def scans(w):
    x,y,r,b=geometry(w)
    im=ImageGrab.grab((x,y,r,b)).convert('RGB')
    data,_=ocr(np.asarray(im))
    rows=[]
    for box,label,score in (data or []):
        left,right=min(v[0] for v in box),max(v[0] for v in box)
        top,bottom=min(v[1] for v in box),max(v[1] for v in box)
        rows.append((norm(label),x+left,y+top,right-left,bottom-top,label))
    return rows
def position(rows,labels,last=False):
    for query in labels:
        q=norm(query)
        exact=[a for a in rows if a[0]==q]
        options=exact or [a for a in rows if re.search(r'(?<![a-z0-9])'+re.escape(q)+r'(?![a-z0-9])',a[0])]
        if options:
            a=options[-1 if last else 0];frac=(a[0].find(q)+len(q)/2)/max(1,len(a[0]))
            return a[1]+a[3]*frac,a[2]+a[4]/2
