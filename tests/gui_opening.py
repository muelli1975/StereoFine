"""First opaque layout and first rendered client of the actual StereoFine guide."""
from pathlib import Path
import tempfile
from unittest.mock import patch
import customtkinter as ctk
from stereofine import gui, controls_guide
from stereofine.settings import load_settings
from stereofine.controls_guide import ControlsGuide
try:
    from .tk_opening import observe_tk
except ImportError:
    from tk_opening import observe_tk


def layout(win):
    content = win.content
    canvas = content._parent_canvas
    return (content._scrollbar.winfo_ismapped(), canvas.winfo_width(), canvas.winfo_height(),
            content._parent_frame.winfo_width(), content.winfo_reqheight())


def run():
    with tempfile.TemporaryDirectory() as temp, patch.object(gui, 'save_settings'), \
            patch.object(gui, 'load_settings', lambda: load_settings(Path(temp)/'settings.json')), \
            patch.object(controls_guide, 'work_area', return_value=(0, 0, 1920, 1040)):
        app = gui.StereoFineApp()
        errors = []
        app.report_callback_exception = lambda *exc: errors.append(exc)
        try:
            app.geometry('960x680+15+15')
            app.update()
            for scale in (1, 1.25, 1.5):
                ctk.set_widget_scaling(scale)
                ctk.set_window_scaling(scale)
                for lang in ('de', 'en'):
                    app.settings.language = lang
                    app._rebuild_for_language()
                    app.update()
                    for index in range(2):
                        print(scale, lang, index, flush=True)
                        with observe_tk(app, ControlsGuide, static=True, layout=layout):
                            app.show_shortcuts_help()
                        win = app._shortcut_help_window
                        bar, _, height, _, needed = layout(win)
                        assert bool(bar) == (needed > height+2), layout(win)
                        app._close_shortcuts_help()
                        app.update()
            if errors:
                raise AssertionError(errors)
        finally:
            app.worker.cancel_all()
            app.measurement_worker.cancel_all()
            app.destroy()


if __name__ == '__main__':
    run()
