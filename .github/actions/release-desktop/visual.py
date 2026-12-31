"""Check that stable sidebar lettering is present when the window first appears."""
import numpy as np
from PIL import ImageFilter


def check_panel(images, bounds, screen):
    x,y,width,height=bounds
    final=images[-1][1]
    sx,sy=final.width/screen[0],final.height/screen[1]
    box=(max(0,round((x+4)*sx)),max(0,round((y+32)*sy)),
         min(final.width,round((x+min(width*.30,340))*sx)),min(final.height,round((y+height-35)*sy)))
    if box[2]-box[0]<14 or box[3]-box[1]<16:
        raise AssertionError("Startup sidebar outside the recorded desktop")
    def edges(im):
        return im.crop(box).convert("L").filter(ImageFilter.FIND_EDGES)
    reference=np.array(edges(final))>50
    reference[:2]=False;reference[-2:]=False;reference[:,:2]=False;reference[:,-2:]=False
    if reference.sum()<16:
        raise AssertionError("No visible controls in the final startup sample")
    for ms,image in images[:-1]:
        present=np.array(edges(image).filter(ImageFilter.MaxFilter(3)))>35
        if (reference & present).sum()<reference.sum()*.70:
            raise AssertionError(f"Startup controls not drawn or displaced at {ms} ms")


def visible_samples(images, initial):
    """Distinguish a measured empty X11 root from a blank or partial window."""
    if initial is None or any(lo!=hi for lo,hi in initial.getextrema()):
        return images
    frames=list(images)
    while frames and frames[0][1].tobytes()==initial.tobytes():
        print('Unchanged X11 desktop before first paint',frames[0][0],flush=True)
        frames.pop(0)
    if len(frames)<2 or frames[0][0]>150:
        raise AssertionError("Native window did not appear in time")
    return frames
