"""Render identical ttk roles and compare pixels with different repeat lengths."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch

from PIL import ImageChops, ImageGrab


def tile(root, spec, size):
    fill, line, _, width, dashed = spec
    image = tk.PhotoImage(master=root,width=size,height=size)
    image.put(fill,to=(0,0,size,size))
    step = 5 if dashed else size
    for i in range(0,size,step):
        stop = min(i+3,size) if dashed else size
        for pos in (0,size-width):
            image.put(line,to=(pos,i,pos+width,stop))
            image.put(line,to=(i,pos,stop,pos+width))
    return image


def render(ui, size):
    root = tk.Tk()
    try:
        root.geometry("940x310+40+50")
        root._ui_images = []
        root._ui_roles = {}
        style = ttk.Style(root)
        style.theme_use("clam")
        states = ((),("active",),("focus",),("disabled",),("pressed",),("focus","active"))
        dimensions = ((19,18),(35,23),(96,28),(123,31),(183,42),(248,51))
        buttons = []
        for row,(role,menu) in enumerate((("normal",False),("start",False),("danger",False),("normal",True))):
            name = role + (".TMenubutton" if menu else ".TButton")
            root._ui_roles[name] = role
            create = style.element_create
            def element(name, *args, **options):
                if size != 14:
                    options.update(width=14,height=14)
                return create(name,*args,**options)
            if size is None:
                ui._button_style(root,style,name,menu)
            else:
                with patch.object(ui,"_tile",lambda w,spec:tile(w,spec,size)), \
                     patch.object(style,"element_create",element):
                    ui._button_style(root,style,name,menu)
            x = 10
            for width,height in dimensions:
                widget = (ttk.Menubutton if menu else ttk.Button)(root,style=name,text="Test")
                widget.place(x=x,y=10+row*70,width=width,height=height)
                buttons.append(widget)
                x += width+12
        root.update()
        root.event_generate("<Motion>",x=2,y=2,warp=True)
        root.update()
        data = {}
        for state in states:
            for w in buttons:
                w.state(("!active","!focus","!pressed","!disabled")+state)
            root.update()
            sleep(.1)
            frame = ImageGrab.grab()
            for w in buttons:
                x,y = w.winfo_rootx(),w.winfo_rooty()
                key = (w.cget("style"),w.winfo_width(),state)
                image = frame.crop((x,y,x+w.winfo_width(),y+w.winfo_height()))
                data[key] = ((w.winfo_reqwidth(),w.winfo_reqheight()),image)
        assert len(data)==len(states)*len(buttons)==144
        return data
    finally:
        root.destroy()


def check(ui, candidate=64):
    before,after = render(ui,14),render(ui,candidate)
    assert before.keys()==after.keys()
    for key,(size,image) in before.items():
        other,pixels = after[key]
        assert size==other,(key,size,other)
        delta = ImageChops.difference(image,pixels).getbbox()
        assert delta is None,(key,delta)
    print("TILE MATCH",len(before),flush=True)


if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--package"]:
        from navigation_scales import exe
        from packaged_modules import load_shipped
        loader = load_shipped(exe, ("ui_standard",))
        import ui_standard as ui
        assert ui.__loader__ is loader
        check(ui, None)
        raise SystemExit(0)
    parser = argparse.ArgumentParser()
    parser.add_argument("module",type=Path)
    args = parser.parse_args()
    spec=spec_from_file_location("ui",args.module)
    ui=module_from_spec(spec)
    spec.loader.exec_module(ui)
    check(ui)
