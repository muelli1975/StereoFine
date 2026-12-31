"""Approximate milestones of our spawned Windows process without changing the executable."""
import ctypes as c
from ctypes import wintypes as w
import time


class LoadTimeline:
    def __init__(self, child, start):
        self.start = start
        self.child = child
        self.times = {}
        self.seen = set()
        self.paths = c.create_unicode_buffer(1024)
        self.handles = (w.HMODULE * 1024)()
        self.handle = w.HANDLE(int(child._handle))

    def poll(self):
        # Only the process returned by Popen. Read module names, never process memory.
        required = w.DWORD()
        api = c.windll.psapi
        if api.EnumProcessModules(self.handle,self.handles,c.sizeof(self.handles),c.byref(required)):
            for module in self.handles[:required.value//c.sizeof(w.HMODULE)]:
                if not module or module in self.seen:
                    continue
                if not api.GetModuleBaseNameW(self.handle,w.HMODULE(module),self.paths,len(self.paths)):
                    continue
                self.seen.add(module)
                name = self.paths.value.lower()
                if name.startswith(("python3","tcl8","tk8","_tkinter","_imaging","cv2.","_multiarray",
                                    "libopenblas","libscipy_openblas","opencv_videoio","lcms")):
                    self.times.setdefault(name,round(time.monotonic()-self.start,3))
