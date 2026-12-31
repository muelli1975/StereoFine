"""Read visible CTk corner pixels without modifying controls or saving screenshots."""
from collections import Counter
import json

from PIL import ImageGrab


def corner(image, x, y, dx, dy, offset):
    """A missing tip between two matching edge pixels is evidence of a cut corner."""
    tip = image.getpixel((x,y))
    across = image.getpixel((x + dx*offset, y))
    down = image.getpixel((x, y + dy*offset))
    if across != down:
        return "mixed"
    if tip != across:
        return "cut"
    return "continuous"


def sample(top, children, label):
    import customtkinter as ctk
    roles = (ctk.CTkEntry,ctk.CTkComboBox,ctk.CTkOptionMenu,ctk.CTkCheckBox,
             ctk.CTkButton,ctk.CTkTextbox,ctk.CTkFrame)
    image = ImageGrab.grab()
    counts = Counter()
    for widget in children:
        role = next((cls.__name__ for cls in roles if isinstance(widget,cls)),None)
        if role is None:
            continue
        canvas = getattr(widget,"_canvas",None)
        if canvas is None or not canvas.winfo_viewable():
            counts[(role,None,"unmapped")] += 1
            continue
        radius = widget.cget("corner_radius")
        left,top_y = canvas.winfo_rootx(),canvas.winfo_rooty()
        width,height = canvas.winfo_width(),canvas.winfo_height()
        right,bottom = left+width-1,top_y+height-1
        corners = ((left,top_y,1,1),(right,top_y,-1,1),(left,bottom,1,-1),(right,bottom,-1,-1))
        if left<0 or top_y<0 or right>=image.width or bottom>=image.height or min(width,height)<8:
            counts[(role,radius,"outside")] += 1
            continue
        offset = min((min(width,height)-1)//2, max(4,round(widget._apply_widget_scaling(radius+2))))
        observed = []
        for x,y,dx,dy in corners:
            probes = ((x,y),(x+dx*offset,y),(x,y+dy*offset))
            if any(top.winfo_containing(*point) is not canvas for point in probes):
                observed.append("covered")
                continue
            observed.append(corner(image,x,y,dx,dy,offset))
        state = ("cut" if observed.count("cut")>=2 else
                 "continuous" if observed.count("continuous")==4 else "uncertain")
        counts[(role,radius,state)] += 1
    print("CORNER SAMPLE",label,json.dumps([list(k)+[v] for k,v in counts.items()]),flush=True)
    assert counts and any(k[2] in ("cut","continuous") for k in counts)


if __name__=="__main__":
    from PIL import Image,ImageDraw
    test = Image.new("RGB",(32,32),"black")
    draw = ImageDraw.Draw(test)
    draw.rounded_rectangle((0,0,31,31),radius=7,fill="gray",outline="white")
    assert corner(test,0,0,1,1,9)=="cut"
    draw.rectangle((0,0,31,31),fill="gray",outline="white")
    assert corner(test,31,31,-1,-1,9)=="continuous"
    test.putpixel((31,22),(255,0,0))
    assert corner(test,31,31,-1,-1,9)=="mixed"
