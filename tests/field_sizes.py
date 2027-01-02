"""Compare stock Windows/Tk and CustomTkinter widget geometry outside the application."""
from ui_display import scale, u
import sys
import subprocess
import json

def input_edges(root, dpi):
    from PIL import ImageGrab
    from stereofine import ui_ctk, ui_standard
    from stereofine.slider_wheel import CenteredSlider, bind_slider_wheel
    import time

    root.attributes("-topmost", True)
    for cls in (ui_ctk.CTkEntry, ui_ctk.CTkComboBox):
        field = cls(root, width=120, height=28, fg_color=ui_standard.BASE,
                    border_color=ui_standard.EDGE)
        field.place(x=20, y=12)
        entry = field._entry
        root.focus_force()
        root.update()
        initial = field.winfo_geometry(), entry.winfo_geometry()
        for phase in ("idle", "hover", "focus", "disabled", "blur"):
            if phase == "hover":
                entry.event_generate("<Enter>")
            elif phase == "focus":
                entry.focus_force()
            elif phase == "disabled":
                field.configure(state="disabled")
            elif phase == "blur":
                root.focus_force()
                field.configure(state="normal")
            root.update()
            time.sleep(.08)
            root.update()
            assert initial == (field.winfo_geometry(), entry.winfo_geometry())
            x, y = field.winfo_rootx(), field.winfo_rooty()
            w, h = field.winfo_width(), field.winfo_height()
            image = ImageGrab.grab((x, y, x+w, y+h))
            expected = (198, 169, 94) if phase == "focus" else (51, 51, 51)
            for a,b,da,db in ((0,h//2,1,0),(w-1,h//2,-1,0),(w//2,0,0,1),(w//2,h-1,0,-1)):
                pair = [image.getpixel((a+i*da,b+i*db))[:3] for i in range(2)]
                assert pair[0] == expected and pair[1] not in ((198,169,94),(51,51,51)), (
                    dpi, cls.__name__, phase, a, b, pair)
        field.destroy()

    ticks = []
    slider = CenteredSlider(root, from_=-2, to=2, number_of_steps=400)
    slider.place(x=20, y=12)
    root.update()
    bind_slider_wheel(slider, lambda: True, ticks.append)
    for delta in (60, 60, -120, 240, -240, 30, 30, 30, 30):
        slider._canvas.event_generate("<MouseWheel>", state=1, delta=delta)
    assert ticks == [1, -1, 2, -2, 1], ticks
    print("INPUT EDGES AND SHIFT WHEEL", dpi, ticks, flush=True)
    slider.destroy()


def sample(dpi):
    import tkinter as tk
    from tkinter import ttk, font
    import customtkinter as ctk
    root = ctk.CTk()
    root.geometry("860x630+12+12")
    labels = ["Deutsch", "English"]
    widgets = [
        ttk.Combobox(root, values=labels, state="readonly"),
        ttk.Menubutton(root, text=labels[0]),
        ttk.Entry(root),
        ttk.Button(root, text="Start"),
        ctk.CTkOptionMenu(root, values=labels),
        ctk.CTkEntry(root),
        ctk.CTkButton(root, text="Start"),
        ctk.CTkCheckBox(root, text="Metadaten"),
        ctk.CTkOptionMenu(root, values=labels, width=96, height=28),
    ]
    widgets[0].current(0)
    for i, widget in enumerate(widgets):
        widget.grid(row=i, column=0, padx=8, pady=4, sticky="w")
    root.update()
    assert u.GetDpiForWindow(root.winfo_id()) == dpi
    measurements = []
    for value in labels:
        widgets[0].set(value)
        widgets[1].configure(text=value)
        widgets[4].set(value)
        widgets[8].set(value)
        root.update()
        measurements.append([[w.winfo_width(), w.winfo_height()] for w in widgets])
    texts = labels + ["000", "100", "1234567890", "18446744073709551615", "23,976", "3840 × 2160", "1536 × 640 (2.40:1)", "Benutzerdefiniert", "Aktuelles Verfahren", "Berechnung · NVIDIA", "F1 · Bedienhilfe", "Auftrag anhängen", "Alles abbrechen", "✓ Angehängt"]
    widths = {}
    for px in (12, 13, 14, 16):
        face = font.Font(root, family="Segoe UI",size=-round(px*dpi/96))
        widths[px] = [face.measure(t) for t in texts]
    print("SIZES",json.dumps(dict(dpi=dpi,theme=ttk.Style().theme_use(),tk=root.tk.call("info","patchlevel"),
          labels=labels,widgets=[type(w).__name__ for w in widgets],geometry=measurements,
          checkbox=[widgets[7].cget("checkbox_width"),widgets[7].cget("checkbox_height"),widgets[7].cget("corner_radius")],
          texts=texts,widths=widths)),flush=True)
    assert measurements[0][-1] == measurements[1][-1] == [dpi, round(28*dpi/96)]
    input_edges(root, dpi)
    root.destroy()

if __name__ == "__main__":
    if len(sys.argv)>1:
        sample(int(sys.argv[1]))
    else:
        try:
            for dpi in (96,120,144):
                scale(dpi)
                subprocess.run([sys.executable,__file__,str(dpi)],check=True)
        finally:
            scale(96)
