"""Compare candidate rendering costs only after checking the unmodified controls."""
from contextlib import nullcontext
import json
from statistics import median
from time import perf_counter
from unittest.mock import patch

from keyboard_navigation import controls, settle


def compare(root, lang):
    import tkinter as tk
    from PIL import ImageGrab
    buttons = [w for w in controls(root) if w.winfo_class()=="TButton"]
    assert buttons
    originals = {}
    for image in root._ui_images:
        if image.width()==image.height()==14:
            originals[image] = image.copy()
    assert len(originals)>=4

    def tile(size):
        # Keep two border pixels and repeat the same ten-pixel center.
        for image, source in originals.items():
            image.configure(width=size,height=size)
            edges = ((0,2,0,2),(2,12,2,size-2),(12,14,size-2,size))
            for x,xx,u,uu in edges:
                for y,yy,v,vv in edges:
                    root.tk.call(str(image),"copy",str(source),"-from",x,y,xx,yy,"-to",u,v,uu,vv)
        settle(root,.25)

    def capture():
        desktop = ImageGrab.grab()
        return [(w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(),w.winfo_height(),
                 desktop.crop((w.winfo_rootx(),w.winfo_rooty(),
                               w.winfo_rootx()+w.winfo_width(),w.winfo_rooty()+w.winfo_height())).tobytes())
                for w in buttons]

    initial = root.geometry()
    minimum = root.minsize()
    before = capture()
    try:
        for size, nested in ((14,True),(64,True),(14,False),(14,True)):
            tile(size)
            same = capture()==before
            times = []
            guard = nullcontext() if nested else patch.object(root,"update_idletasks",lambda:None)
            with guard:
                for state in ("zoomed","normal")*3:
                    start = perf_counter()
                    root.state(state)
                    root.update()
                    times.append(round(1000*(perf_counter()-start),1))
                    settle(root,.24)
                    assert root.state()==state
            print("RESIZE COMPARISON",json.dumps(dict(language=lang,tile=size,nested=nested,
                  median=median(times),times=times,buttons=len(buttons),same_pixels=same and capture()==before,
                  same_layout=root.geometry()==initial and root.minsize()==minimum)),flush=True)
    finally:
        tile(14)
