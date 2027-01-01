"""One Tab stop per visible, enabled group of CustomTkinter radio buttons."""
import tkinter as tk

from .ui_ctk import reveal
from .ui_standard import LIGHT


def bind_radio_group(buttons, variable):
    buttons = tuple(buttons)

    def available():
        return [b for b in buttons if b.winfo_viewable() and b.cget("state") != "disabled"]

    def target():
        active = available()
        value = variable.get()
        return next((b for b in active if b.cget("value") == value), active[0] if active else None)

    def press(event):
        # Keep modified arrows and both halves of a key stroke out of image shortcuts.
        if event.state & (1 | 4 | 8 | 0x20000):
            return "break"
        active = available()
        if event.widget in active:
            step = {"Up": -1, "Left": -1, "Down": 1, "Right": 1}.get(event.keysym, 0)
            choice = active[(active.index(event.widget) + step) % len(active)]
            tk.Misc.focus_set(choice)
            if choice.cget("value") != variable.get():
                choice.invoke()
        return "break"

    def paint(button):
        canvas = button._canvas
        canvas.delete("radio_focus")
        if button.focus_get() is button:
            canvas.create_rectangle(0, 0, canvas.winfo_width()-1, canvas.winfo_height()-1,
                                    outline=LIGHT, dash=(3, 2), tags="radio_focus")

    def focus(event):
        if event.type == tk.EventType.FocusIn:
            reveal(event.widget)
        paint(event.widget)

    def follow_click(button):
        if button.focus_get() in buttons and button in available():
            tk.Misc.focus_set(button)

    for button in buttons:
        take = button.register(lambda path, b=button: int(target() is b))
        button.tk.call(button._w, "configure", "-takefocus", take)
        # CTk delegates mouse bindings to its canvas and label. Key events
        # belong to the enclosing frame, which is the actual traversal target.
        button.bind("<Button-1>", lambda e, b=button: follow_click(b), add="+")
        tk.Misc.bind(button._canvas, "<Configure>", lambda e, b=button: paint(b), add="+")
        for seq in ("<FocusIn>", "<FocusOut>"):
            tk.Misc.bind(button, seq, focus, add="+")
        for key in ("Left", "Right", "Up", "Down", "space", "Return", "KP_Enter"):
            tk.Misc.bind(button, f"<KeyPress-{key}>", press, add="+")
            tk.Misc.bind(button, f"<KeyRelease-{key}>", lambda e: "break", add="+")
