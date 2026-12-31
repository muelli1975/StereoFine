"""Close only the isolated Tk interpreter owned by a finished GUI test."""


def close_ctk(root):
    # Tcl timers can otherwise fire after Tk removes their Python commands
    # when the next language fixture starts processing events.
    try:
        for timer in root.tk.splitlist(root.tk.call("after", "info")):
            root.tk.call("after", "cancel", timer)
    finally:
        root.destroy()
