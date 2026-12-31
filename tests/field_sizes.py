"""Compare stock Windows/Tk and CustomTkinter widget geometry outside the application."""
from ui_display import scale, u
import sys
import subprocess
import json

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
