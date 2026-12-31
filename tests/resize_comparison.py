"""Compare candidate rendering costs only after checking the unmodified controls."""
import json
from statistics import median
from time import perf_counter

from keyboard_navigation import controls, settle


def compare(root, lang, *, reference=None, record=False):
    import ctypes
    from PIL import Image, ImageChops, ImageGrab
    buttons = [w for w in controls(root) if w.winfo_class()=="TButton"]
    assert buttons
    originals = {}
    for image in root._ui_images:
        if image.width()==image.height() and image.width() in (14,64):
            originals[image] = image.copy()
    assert len(originals)>=4
    original_size, = {img.width() for img in originals}

    def tile(size):
        # Keep two border pixels and repeat the same ten-pixel center.
        for image, source in originals.items():
            image.configure(width=size,height=size)
            edges = ((0,2,0,2),(2,12,2,size-2),(original_size-2,original_size,size-2,size))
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

    def matches(stage):
        after = capture()
        for widget, baseline, result in zip(buttons, before, after):
            if baseline == result:
                continue
            box = None
            if baseline[2:4] == result[2:4]:
                images = [Image.frombytes("RGB", data[2:4], data[4]) for data in (baseline, result)]
                box = ImageChops.difference(*images).getbbox()
            print("BUTTON DIFFERENCE", stage, widget, widget.cget("text"), widget.state(),
                  baseline[:4], result[:4], box, flush=True)
        return before == after

    assert ctypes.windll.user32.SetCursorPos(1,1)
    settle(root,.5)
    initial = root.geometry()
    minimum = root.minsize()
    before = capture()
    settle(root,.25)
    assert matches('baseline')
    if reference is not None:
        from hashlib import sha256
        fingerprint = json.dumps([initial,minimum,[
            [x,y,w,h,sha256(pixels).hexdigest()] for x,y,w,h,pixels in before]])
        if record:
            reference.write_text(fingerprint)
            return
        assert reference.read_text()==fingerprint, ('changed candidate geometry or pixels',fingerprint)
        print('SIZE CONSTRAINT MATCH',len(buttons),flush=True)
    try:
        other_size = 14 if original_size==64 else 64
        for size in (original_size,other_size,other_size,original_size):
            tile(size)
            same = matches('before resize')
            times = []
            for state in ("zoomed","normal")*3:
                start = perf_counter()
                root.state(state)
                root.update()
                times.append(round(1000*(perf_counter()-start),1))
                settle(root,.24)
                assert root.state()==state
            settle(root,.25)
            after_resize = matches('after resize')
            print("RESIZE COMPARISON",json.dumps(dict(language=lang,tile=size,original=original_size,
                  median=median(times),times=times,buttons=len(buttons),same_pixels=same and after_resize,
                  same_layout=root.geometry()==initial and root.minsize()==minimum)),flush=True)
            assert same and after_resize, (lang,size,'button redraw')
            assert root.geometry()==initial and root.minsize()==minimum
    finally:
        tile(original_size)
