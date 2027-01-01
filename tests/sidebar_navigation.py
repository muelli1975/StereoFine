"""X11 keyboard and wheel coverage for the full StereoFine sidebar."""
import sys
import tempfile
import tkinter as tk
import time
from pathlib import Path
from unittest.mock import patch

import customtkinter as ctk
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from stereofine import gui
from tests.desktop_cleanup import close_ctk
from stereofine.session import browse_source, source_from_selected_stereo_file
from stereofine.settings import AppSettings


def controls(root):
    for w in root.winfo_children():
        if not w.winfo_ismapped():
            continue
        if isinstance(w, ctk.CTkRadioButton):
            if w.cget("state") != "disabled" and w.cget("variable").get() == w.cget("value"):
                yield w
        elif isinstance(w, (ctk.CTkButton, ctk.CTkOptionMenu, ctk.CTkCheckBox, ctk.CTkEntry, ctk.CTkComboBox,
                          ctk.CTkSlider, ctk.CTkSegmentedButton)):
            state = (next(child.cget("state") for child in w.winfo_children()
                          if isinstance(child, ctk.CTkButton))
                     if isinstance(w, ctk.CTkSegmentedButton) else w.cget("state"))
            if state != "disabled":
                if isinstance(w,ctk.CTkSegmentedButton):
                    yield from (b for b in w.winfo_children() if isinstance(b,ctk.CTkButton))
                else:
                    yield w
        else:
            yield from controls(w)


def visible(w):
    x = w.winfo_rootx() - canvas.winfo_rootx()
    y = w.winfo_rooty() - canvas.winfo_rooty()
    return (min(x,y) >= -1 and x+w.winfo_width() <= canvas.winfo_width()+1
            and y+w.winfo_height() <= canvas.winfo_height()+1)


def verify(mode, language):
    # Start at the opposite end for each direction. An edge stop can
    # otherwise hide wheel events accidentally routed from a fixed bar.
    for num, start in ((5, 0), (4, 1)):
        canvas.yview_moveto(start)
        app.update()
        before = canvas.yview()
        for rule in (app.header_separator, app.status_separator):
            assert rule.winfo_viewable() and rule.winfo_width() > 150
            rule.event_generate(f"<Button-{num}>")
            app.update()
            assert canvas.yview() == before, (mode, language, rule, num)
        if before != (0., 1.):
            canvas.event_generate(f"<Button-{num}>")
            app.update()
            assert (canvas.yview()[0] - before[0]) * (num - 4.5) > 0
    expected = set(controls(app.sidebar))
    assert len(expected) >= 15
    label = lambda w: (w.__class__.__name__, str(w), getattr(w, "_text", ""))
    def missing(seen):
        return [label(w) for w in expected - seen]
    for num in (5,4):
        canvas.yview_moveto(0 if num==5 else 1)
        app.update()
        seen = set()
        for _ in range(500):
            seen.update(w for w in expected if visible(w))
            before = canvas.yview()
            canvas.event_generate(f"<Button-{num}>")
            app.update()
            if canvas.yview() == before:
                break
        assert canvas.yview()[num-4] == num-4
        assert seen == expected, ("wheel", num, missing(seen))
    # Sliders are covered by the wheel traversal and have no Tab stop.
    sliders = {w for w in expected if isinstance(w,ctk.CTkSlider)}
    print("WHEEL", mode, language, len(expected), "including sliders", len(sliders))
    expected -= sliders
    for key in ("<Tab>","<Shift-Tab>"):
        app.tk.call("focus", "-force", app.language_menu)
        order = []
        app.update()
        seen = set()
        clipped = []
        for _ in range(200):
            tk.Misc.event_generate(app.focus_get(), key)
            app.update()
            w = app.focus_get()
            if w in order:
                print("Focus trap", key, [str(a) for a in order], str(w), flush=True)
                errors.append(("cycle",mode,language,key))
                break
            order.append(w)
            if w == app.language_menu:
                break
            while w is not None and w not in expected:
                w = w.master
            if w is not None:
                if not visible(w):
                    clipped.append(label(w))
                seen.add(w)
        else:
            raise AssertionError("Focus cycle did not close")
        print("SIDEBAR", mode, language, key, len(seen), len(expected),
              "unreachable", missing(seen), "clipped", clipped, flush=True)
        if seen != expected or clipped:
            errors.append((mode,language,key))


errors = []
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "Stereo Test.jpg"
    with Image.open(gui.asset_path("stereofine.jpg")) as master:
        master.resize((1200,round(master.height*1200/master.width))).save(path)
    source = source_from_selected_stereo_file(path)
    for lang in ("de", "en"):
        with patch.object(gui,"load_settings",return_value=AppSettings(language=lang)), \
                patch.object(gui,"save_settings"), patch.object(gui,"play_ready_sound"):
            app = gui.StereoFineApp()
            try:
                app.update()
                app.sources = [source]
                app.source_index = 0
                app.current = browse_source(source)
                app._sync_vars_from_current()
                app._refresh_control_states()
                app._refresh_preview()
                app.update()
                canvas = app.sidebar._parent_canvas
                for factor in (1,1.25,1.5):
                    app.tk.call("tk","scaling",factor*96/72)
                    ctk.set_widget_scaling(factor)
                    ctk.set_window_scaling(factor)
                    app.geometry("1400x860")
                    app.update()
                    verify(factor,lang)
                    app.show_shortcuts_help()
                    app.update()
                    guide = app._shortcut_help_window
                    pitches = []
                    for key, action in guide.rows:
                        assert key.winfo_rootx() + key.winfo_width() + round(16 * factor) - 1 <= action.winfo_rootx()
                        assert key.winfo_rooty() == action.winfo_rooty()
                        row = key.grid_info()['row']
                        pitches.append(key.master.grid_bbox(0, row, 1, row)[3])
                        for label in (key, action):
                            assert label.winfo_height() >= label._label.winfo_reqheight()
                            assert label.winfo_width() >= label._label.winfo_reqwidth()
                    print('F1 METRICS', factor, lang, len(pitches), min(pitches), max(pitches), flush=True)
                    assert abs(min(pitches) - 30 * factor) <= 1
                    app._close_shortcuts_help()
                    app.update()
            finally:
                close_ctk(app)
assert not errors, errors
