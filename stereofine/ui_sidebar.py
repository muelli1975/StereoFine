"""X11 scrolling for the fixed-header sidebars, UI standard 0.4."""


def install(window):
    if window.tk.call("tk", "windowingsystem") != "x11":
        return

    def scroll(event):
        # Local editors and sliders get the event first and can consume it.
        canvas = window.sidebar._parent_canvas
        if not str(event.widget).startswith(str(canvas) + ".") and event.widget != canvas:
            return
        if canvas.yview() != (0.0, 1.0):
            canvas.yview_scroll(1 if event.num == 5 else -1, "units")
        return "break"

    window.bind("<Button-4>", scroll, add="+")
    window.bind("<Button-5>", scroll, add="+")
