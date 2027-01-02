"""Hidden native GUI checks for the 1.3 input and colour workflow."""
from __future__ import annotations

import _tkinter
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch
import tkinter as tk

import cv2
import numpy as np
from PIL import Image

import stereofine.gui as gui
from stereofine.inspection import measured_deviation
from stereofine.looks import builtin_looks
from stereofine.processing import ProcessingOptions, process_source
from stereofine.settings import load_settings
from stereofine.sources import source_from_pair
from stereofine.view_controls import overlay_text



def check_opening(window, icon_path):
    """Check the opening frame and repeat after CTk's delayed icon timer."""
    import sys
    if sys.platform != 'win32':
        return
    import ctypes
    from ctypes import wintypes
    import tkinter as tk

    user = ctypes.windll.user32
    gdi = ctypes.windll.gdi32
    class IconInfo(ctypes.Structure):
        _fields_ = [('icon', wintypes.BOOL), ('x', wintypes.DWORD), ('y', wintypes.DWORD),
                    ('mask', wintypes.HBITMAP), ('color', wintypes.HBITMAP)]
    user.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user.SendMessageW.restype = ctypes.c_ssize_t
    user.GetIconInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(IconInfo)]
    gdi.GetBitmapBits.argtypes = [wintypes.HBITMAP, wintypes.LONG, ctypes.c_void_p]
    gdi.DeleteObject.argtypes = [wintypes.HANDLE]

    def pixels(widget, size):
        frame = int(str(widget.tk.call('wm', 'frame', widget)), 0)
        handle = user.SendMessageW(frame, 0x7f, size, 0)  # WM_GETICON
        info = IconInfo()
        assert handle and user.GetIconInfo(handle, ctypes.byref(info)), 'Missing window icon'
        try:
            count = gdi.GetBitmapBits(info.color, 0, None)
            assert count > 0
            bits = ctypes.create_string_buffer(count)
            assert gdi.GetBitmapBits(info.color, count, bits) == count
            return bits.raw
        finally:
            gdi.DeleteObject(info.color)
            gdi.DeleteObject(info.mask)

    window.update_idletasks()
    first_geometry = window.geometry()
    first_icons = [pixels(window, i) for i in (0, 1)]
    reference = tk.Toplevel(window.master)
    reference.withdraw()
    try:
        reference.attributes('-alpha', 0)
        reference.iconbitmap(str(icon_path))
        reference.deiconify()
        reference.update_idletasks()
        assert first_icons == [pixels(reference, i) for i in (0, 1)], 'Wrong opening icon'
    finally:
        reference.destroy()
    elapsed = tk.BooleanVar(window, False)
    window.after(350, lambda: elapsed.set(True))
    window.wait_variable(elapsed)
    assert window.geometry() == first_geometry, (window.geometry(), first_geometry)
    assert [pixels(window, i) for i in (0, 1)] == first_icons, 'Icon changed after opening'


def pump(app, predicate=lambda: True, timeout=45):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        # A withdrawn Aqua window can keep feeding events to Tcl's update.
        for _ in range(32):
            if not app.tk.dooneevent(_tkinter.ALL_EVENTS | _tkinter.DONT_WAIT):
                break
        if predicate(): return
        time.sleep(.01)
    raise TimeoutError(f'GUI timeout: {app.busy_state}, {app.current_job_kind}')


def check_visible_shortcuts(app):
    app.deiconify()
    pump(app, lambda: app.preview_label._label.winfo_ismapped())
    app.preview_frame.focus_force()
    pump(app, lambda: app.focus_get() is app.preview_frame)

    def key(sequence):
        app.preview_frame.event_generate(sequence)
        pump(app)

    def tap_c():
        key('<KeyPress-c>')
        key('<KeyRelease-c>')
        pump(app, lambda: 'c' not in app._shortcut_keys_down)

    def wheel(direction, *, widget=None, delta=None, shift=True):
        widget = app.look_slider._canvas if widget is None else widget
        platform = app.tk.call('tk', 'windowingsystem')
        state = 0x0001 if shift else 0
        if platform == 'x11':
            button = 4 if direction > 0 else 5
            widget.event_generate(f'<Button-{button}>', state=state)
        else:
            notch = 120 if platform == 'win32' else 1
            widget.event_generate('<MouseWheel>', delta=direction * (delta or notch), state=state)
        pump(app)

    if not app.look_enabled.get():
        tap_c()
    app._on_look_selected('Blue House')
    app._on_look_strength(43)
    manual_before = asdict(app.current.state.manual)
    key('<KeyPress-c>')
    key('<KeyPress-Right>')
    key('<KeyRelease-Right>')
    key('<KeyRelease-c>')
    pump(app, lambda: 'c' not in app._shortcut_keys_down)
    assert app.current.state.look.enabled and app.current.state.look.preset_id == 'blue_ice'
    assert app.current.state.look.strength == .43 and not app.look_menu.is_open
    assert app._look_notice and app._look_notice_text() == 'LUT: Blue Ice · 43 %'
    tap_c()
    assert not app.current.state.look.enabled
    assert app._look_notice and app._look_notice_text() == app._t('look_notice_off')
    wheel(1)
    assert app.current.state.look.strength == .43
    key('<KeyPress-c>')
    key('<KeyPress-Left>')
    key('<KeyRelease-Left>')
    assert app.current.state.look.enabled and app.current.state.look.preset_id == 'blue_ice'
    assert app.current.state.look.strength == .43
    assert app._look_notice and app._look_notice_text() == 'LUT: Blue Ice · 43 %'
    key('<KeyRelease-c>')
    pump(app, lambda: 'c' not in app._shortcut_keys_down)
    assert app.current.state.look.enabled

    tap_c()
    assert not app.current.state.look.enabled
    key('<KeyPress-c>')
    key('<KeyPress-Right>')
    key('<KeyRelease-Right>')
    assert app.current.state.look.enabled and app.current.state.look.preset_id == 'blue_ice'
    key('<KeyPress-Left>')
    key('<KeyRelease-Left>')
    assert app.current.state.look.preset_id == 'blue_house'
    key('<KeyPress-Right>')
    key('<KeyRelease-Right>')
    key('<KeyRelease-c>')
    pump(app, lambda: 'c' not in app._shortcut_keys_down)
    assert app.current.state.look.enabled and app.current.state.look.preset_id == 'blue_ice'
    assert app.current.state.look.strength == .43
    assert app._look_notice and app._look_notice_text() == 'LUT: Blue Ice · 43 %'
    assert asdict(app.current.state.manual) == manual_before

    key('<KeyPress-c>')
    key('<KeyPress-Up>')
    key('<KeyRelease-Up>')
    assert app.current.state.look.strength == .48
    assert app._look_notice and app._look_notice_text() == 'LUT: Blue Ice · 48 %'
    key('<KeyPress-Down>')
    key('<KeyRelease-Down>')
    key('<KeyRelease-c>')
    pump(app, lambda: 'c' not in app._shortcut_keys_down)
    assert app.current.state.look.enabled and app.current.state.look.strength == .43
    assert app._look_notice and app._look_notice_text() == 'LUT: Blue Ice · 43 %'
    assert asdict(app.current.state.manual) == manual_before

    wheel(1, widget=app.look_strength_label._label)
    wheel(1, shift=False)
    assert app.current.state.look.strength == .43
    if sys.platform == 'win32':
        wheel(1, delta=60)
        wheel(1, shift=False)
        wheel(1, delta=60)
        assert app.current.state.look.strength == .43
        wheel(1, delta=60)
    else:
        wheel(1)
    assert app.current.state.look.strength == .48
    wheel(-1)
    assert app.current.state.look.strength == .43
    assert app.focus_get() is app.preview_frame

    app.preview_mode.set('Graustufen')
    app._on_preview_mode_changed()
    key('<KeyPress-x>')
    key('<KeyRelease-x>')
    assert app.preview_mode.get() == 'Kreuzblick'
    key('<KeyPress-x>')
    key('<KeyRelease-x>')
    assert app.preview_mode.get() == 'Graustufen'
    app.preview_mode.set('Farbig')
    app._on_preview_mode_changed()

    exposure, value = app._exposure_slider, app._exposure_text
    assert app._exposure_entry.cget('fg_color') == '#181818'
    assert app._exposure_entry.cget('border_color') == '#333333'
    assert app._exposure_entry.cget('text_color') == '#f2f2f2'
    app._set_exposure(.4)
    assert abs(exposure.get() - .4) < .001
    assert value.get() in ('+0.40', '+0,40')
    track = exposure._canvas
    assert track.itemcget('centered_progress', 'state') == 'normal'
    start, _top, end, _bottom = tk.Canvas.coords(track, 'centered_progress')
    rail = track.bbox('inner_parts')
    assert abs(start - (rail[0] + rail[2])/2) < 1 and end > start
    assert app._flush_state_save()
    saved_photo = json.loads(app.current.source.sidecar_path.read_text('utf-8'))['photo']
    assert saved_photo == {'exposure': .4}
    wheel(1, widget=exposure._canvas, shift=False)
    assert app.current.state.exposure == .4
    wheel(1, widget=exposure._canvas)
    assert app.current.state.exposure == .5
    wheel(-1, widget=exposure._canvas)
    assert app.current.state.exposure == .4

    entry = app._exposure_entry._entry
    app._set_exposure(0)
    entry.focus_force()
    pump(app, lambda: app.focus_get() is entry)
    manual = asdict(app.current.state.manual)
    for typed, sequence, expected in (
        ('0,50', '<KeyPress-Up>', .51),
        ('0.50', '<KeyPress-Down>', .49),
        ('', '<KeyPress-Up>', .49),
        ('nan', '<KeyPress-Down>', .49),
        ('2,00', '<KeyPress-Up>', 2.0),
        ('-2,00', '<KeyPress-Down>', -2.0),
    ):
        value.set(typed)
        entry.event_generate(sequence)
        pump(app)
        assert app.current.state.exposure == expected, (typed, sequence, expected)
        assert abs(exposure.get() - expected) < .001
        assert float(value.get().replace(',', '.')) == expected
        assert app.focus_get() is entry
        assert asdict(app.current.state.manual) == manual

    value.set('0,90')
    entry.event_generate('<KeyPress-Escape>')
    pump(app)
    assert app.focus_get() is not entry
    assert app.current.state.exposure == -2.0
    assert float(value.get().replace(',', '.')) == -2.0

    for sequence in ('<KeyPress-Return>', '<KeyPress-Tab>', '<Shift-KeyPress-Tab>'):
        entry.focus_force()
        pump(app, lambda: app.focus_get() is entry)
        value.set('0,37')
        entry.event_generate(sequence)
        pump(app)
        assert app.focus_get() is not entry, sequence
        assert app.current.state.exposure == .37, sequence

    entry.focus_force()
    pump(app, lambda: app.focus_get() is entry)
    value.set('0,42')
    app.preview_label._label.event_generate('<ButtonPress-1>')
    pump(app, lambda: app.focus_get() is not entry)
    assert app.current.state.exposure == .42

    entry.focus_force()
    pump(app, lambda: app.focus_get() is entry)
    value.set('0,43')
    seen = []
    app._image_control_command(lambda: seen.append(app.current.state.exposure))()
    assert seen == [.43]
    assert app.focus_get() is not entry

    def reset_slider(slider):
        canvas = slider._canvas
        x, y = canvas.winfo_width() * 3 // 4, canvas.winfo_height() // 2
        for offset in (0, 80):
            canvas.event_generate('<ButtonPress-1>', x=x, y=y, time=500 + offset)
            canvas.event_generate('<ButtonRelease-1>', x=x, y=y, time=520 + offset)
        pump(app)

    reset_slider(exposure)
    assert app.current.state.exposure == 0
    assert track.itemcget('centered_progress', 'state') == 'hidden'
    reset_slider(app.look_slider)
    assert app.current.state.look.strength == 1.0
    app._on_look_strength(43)
    app.preview_frame.focus_force()

    click_time = 1000

    def double_click():
        nonlocal click_time
        click_time += 1000
        label = app.preview_label._label
        x, y = label.winfo_width() // 2, label.winfo_height() // 2
        for offset in (0, 80):
            label.event_generate('<ButtonPress-1>', x=x, y=y, time=click_time + offset)
            label.event_generate('<ButtonRelease-1>', x=x, y=y, time=click_time + offset + 20)
        pump(app)

    def zoom():
        before = app._view_source_box
        app._zoom_inspection(2)
        assert app._inspection_view.active and app._view_source_box != before
        pump(app, lambda: app._detail_texture_cache is not None
             and app._detail_texture_cache[0] == app._detail_texture_signature())

    zoom()
    key('<Control-KeyPress-0>')
    assert not app._inspection_view.active
    zoom()
    double_click()
    assert not app._inspection_view.active

    zoom()
    app._measure_tool_var.set(True)
    app._toggle_point_measurement()
    double_click()
    assert app._inspection_view.active and len(app._point_measurements) == 2
    key('<Escape>')
    assert app._inspection_view.active and not app._measure_tool_var.get()

    key('<KeyPress-z>')
    pump(app, lambda: app.detail_active)
    double_click()
    assert app._inspection_view.active and app.detail_active
    key('<KeyRelease-z>')
    pump(app, lambda: not app.detail_active)

    app.toggle_fullscreen()
    assert app.fullscreen
    key('<Escape>')
    assert app.fullscreen and not app._inspection_view.active
    key('<Escape>')
    assert not app.fullscreen

    key('<KeyPress-F1>')
    key('<KeyRelease-F1>')
    window = app._shortcut_help_window
    assert window is not None
    pump(app, lambda: window.winfo_viewable())
    check_opening(window, gui.asset_path("stereofine.ico"))
    if sys.platform == 'win32':
        from tests.gui_final_update import windows_theme

        assert windows_theme(window) == 1
    help_label = app.help_footer_label._text_label
    help_label.event_generate('<Button-1>')
    pump(app, lambda: app._shortcut_help_window is None)
    help_label.event_generate('<Button-1>')
    window = app._shortcut_help_window
    assert window is not None
    pump(app, lambda: window.winfo_viewable())
    help_label.event_generate('<Button-1>')
    pump(app, lambda: app._shortcut_help_window is None)

    assert app._flush_state_save()
    sidecar = app.current.source.sidecar_path
    previous = sidecar.read_bytes()
    previous_geometry = app.current.state.geometry
    app.preview_frame.focus_force()
    pump(app, lambda: app.focus_get() is app.preview_frame)
    def release_h():
        key('<KeyRelease-h>')
        pump(app, lambda: 'h' not in app._shortcut_keys_down)

    def press_h_without_preview_shift():
        before = app._preview_ctk_image.cget('light_image')
        with patch('stereofine.geometry_controls.overlay_text', wraps=overlay_text) as draw:
            app.preview_frame.event_generate('<KeyPress-h>')
        draft = app._geometry_draft
        assert draft is not None and draft.preview is None
        after = app._preview_ctk_image.cget('light_image')
        assert before.size == after.size and before.height > 80
        np.testing.assert_array_equal(np.asarray(before)[80:], np.asarray(after)[80:])
        assert draw.call_args.args[2].replace('\n', ' · ') == 'Enter applies · Esc or H discards'
        return draft

    draft = press_h_without_preview_shift()
    key('<KeyPress-h>')
    assert app._geometry_draft is draft
    release_h()
    key('<KeyPress-Right>')
    key('<KeyRelease-Right>')
    assert draft.adjustment != previous_geometry
    key('<KeyPress-h>')
    release_h()
    assert app._geometry_draft is None and app.current.state.geometry == previous_geometry
    assert sidecar.read_bytes() == previous

    app._zoom_inspection(1.5)
    previous_scale = app._inspection_view.scale
    assert previous_scale is not None
    draft = press_h_without_preview_shift()
    release_h()
    key('<KeyPress-Right>')
    key('<KeyRelease-Right>')
    key('<KeyPress-Up>')
    key('<KeyRelease-Up>')
    assert draft.adjustment.roll_tenths == previous_geometry.roll_tenths + 1
    assert draft.adjustment.perspective == previous_geometry.perspective + 1
    pump(app, lambda: draft.preview is not None and draft.redraw is None)
    assert draft.mode == 'Farbig' and draft.preview.left.shape == draft.preview.right.shape
    key('<KeyPress-x>')
    key('<KeyRelease-x>')
    assert draft.mode == 'Kreuzblick' and draft.image.width == 2 * draft.preview.left.shape[1]
    key('<KeyPress-x>')
    key('<KeyRelease-x>')
    key('<Escape>')
    assert app._geometry_draft is None
    assert sidecar.read_bytes() == previous and app._inspection_view.scale == previous_scale

    key('<KeyPress-h>')
    release_h()
    key('<KeyPress-Up>')
    key('<KeyRelease-Up>')
    adjustment = app._geometry_draft.adjustment
    app.preview_frame.event_generate('<Return>')
    status = app._status_line_widgets['near_far']
    assert status.cget('text') == app._t('status_calculating')
    pump(app, lambda: app.busy_state == 'idle')
    assert status.cget('text') != app._t('status_calculating')
    assert app._geometry_draft is None and app.current.state.geometry == adjustment
    assert app._inspection_view.scale == previous_scale
    assert json.loads(sidecar.read_text('utf-8'))['geometry'] == asdict(adjustment)

    previous = sidecar.read_bytes()
    key('<KeyPress-h>')
    release_h()
    key('<Control-KeyPress-r>')
    key('<KeyRelease-r>')
    assert not app._geometry_draft.adjustment.active
    assert app.current.state.geometry == adjustment
    key('<Escape>')
    assert sidecar.read_bytes() == previous

    app.current.state.framing.crop_zoom_index = 1
    app._schedule_state_save()
    app.preview_frame.event_generate('<Control-KeyPress-r>')
    assert app.current_job_kind == 'analysis'
    assert status.cget('text') == app._t('status_calculating')
    key('<KeyRelease-r>')
    pump(app, lambda: app.busy_state == 'idle')
    assert status.cget('text') != app._t('status_calculating')
    assert not app.current.state.geometry.active
    assert app.current.state.framing.crop_zoom_index == 0
    assert app._inspection_view.scale == previous_scale
    assert 'geometry' not in json.loads(sidecar.read_text('utf-8'))


def check_favorite_filter(app, first, middle, last):
    label = app.favorite_filter_label
    assert app.help_footer_label.role == 'normal'
    assert app.help_footer_label.winfo_width() >= round(112 * app._get_window_scaling()) - 1
    assert label.winfo_rooty() == app.help_footer_label.winfo_rooty()
    assert label.winfo_rootx() >= app.help_footer_label.winfo_rootx() + app.help_footer_label.winfo_width()
    assert label.winfo_rootx() + label.winfo_width() <= app.sidebar_bottom.winfo_rootx() + app.sidebar_bottom.winfo_width()
    for source in (first, last):
        app._load_source_index(app.sources.index(source))
        pump(app, lambda: app.busy_state == 'idle' and app.current.source == source)
        if not app.current.state.favorite:
            app._on_favorite_clicked()
    app.previous_source()
    pump(app, lambda: app.busy_state == 'idle' and app.current.source == middle)
    assert not app.current.state.favorite
    label._label.event_generate('<Button-1>')
    pump(app, lambda: app.busy_state == 'idle' and app.current.source == last)
    assert label.cget('text_color') == gui.GOLD_LIGHT
    assert app.sources == [first, middle, last] and not app.favorites_only.get()
    assert app.next_button.cget('state') == 'disabled'
    app._drop_prefetch()
    app._browse_history.clear()
    app.previous_source()
    assert app.busy_state == 'load'
    assert label.cget('text_color') == gui.GOLD_LIGHT
    assert label.cget('cursor') == ''
    label._label.event_generate('<Button-1>')
    assert app._favorite_indices == {0, 2}
    pump(app, lambda: app.busy_state == 'idle' and app.current.source == first)
    assert label.cget('text_color') == gui.GOLD_LIGHT
    app._folder_feedback = 'Folder settings applied'
    app._render_status()
    label._label.event_generate('<Button-1>')
    pump(app)
    assert app.sidecar_status_label.cget('text') == 'Folder settings applied'
    app.next_source()
    pump(app, lambda: app.busy_state == 'idle' and app.current.source == middle)


def main():
    messages=[];errors=[];settings_writes=[]
    gui.save_settings=lambda value: settings_writes.append(asdict(value))
    gui.messagebox.showerror=lambda _title,text: messages.append(str(text))
    gui.messagebox.showwarning=lambda _title,text: messages.append(str(text))
    gui.messagebox.showinfo=lambda _title,text: messages.append(str(text))
    root=Path(__file__).resolve().parents[1]
    output=root/'build/checks-13';output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='sf13-controls-') as td:
        folder=Path(td)
        settings_path=folder/'settings.json'
        settings_path.write_text(json.dumps({
            'color_match_enabled': False,
            'look_enabled': False,
            'look_preset_id': 'delta100',
            'look_strength': .42,
        }), encoding='utf-8')
        gui.load_settings=lambda: load_settings(settings_path)
        rng=np.random.default_rng(313)
        left=cv2.GaussianBlur(rng.integers(0,256,(640,1024,3),np.uint8),(5,5),0)
        for _ in range(70):
            x,y=rng.integers([10,10],[1010,630])
            cv2.circle(left,(int(x),int(y)),int(rng.integers(2,8)),
                       tuple(int(v) for v in rng.integers(0,256,3)),-1)
        right=cv2.warpAffine(left,np.float32([[1,0,8],[0,1,0]]),(1024,640),
                             borderMode=cv2.BORDER_REFLECT)
        for name,pixels in [('scene_l.png',left),('scene_r.png',right)]:
            Image.fromarray(pixels).save(folder/name)
        source=source_from_pair(folder/'scene_l.png',folder/'scene_r.png',folder)
        app=gui.StereoFineApp()
        app.withdraw()  # never show a test window on the user's desktop
        app.report_callback_exception=lambda *exc: errors.append(repr(exc))
        try:
            pump(app)
            assert app.current is None
            assert app._preview_pil is not None and app._preview_ctk_image is not None
            assert app.save_series_input_button.cget('state') == 'disabled'
            assert app.look_choice.get() == app.look_menu.cget('values')[0] == 'Analog sanft'
            assert not app.look_enabled.get()
            assert app.look_strength.get() == 100
            app._set_source_collection([source],0,batch=False)
            pump(app,lambda: app.busy_state=='idle' and app.current is not None)
            pump(app,lambda: app._detail_texture_cache is not None)
            assert app.deviation_points_box.cget('text')=='Nah-/Fernpunkte anzeigen'
            assert int(app.deviation_points_box.grid_info()['row']) < int(app.grid_spacing_menu.grid_info()['row'])
            assert int(app.defaults_button.grid_info()['row']) > int(app.grid_spacing_menu.grid_info()['row'])
            assert len(builtin_looks()) == 50
            assert app.look_menu.cget('values')[:2] == ['Analog sanft', 'Farbnegativ lebendig']
            assert app.look_menu.cget('values')[-2:] == ['Sam Kolder', 'Import (.cube, .png)']
            assert app.look_choice.get() == app.look_menu.cget('values')[0]
            assert not app.current.state.look.enabled
            app._cycle_look(-1)
            assert app.current.state.look.enabled and app.current.state.look.preset_id == builtin_looks()[0]['id']
            app._cycle_look(-1)
            assert app.current.state.look.preset_id == builtin_looks()[-1]['id']
            app._cycle_look(1)
            assert app.current.state.look.preset_id == builtin_looks()[0]['id']
            app._cycle_look(1)
            assert app.current.state.look.preset_id == builtin_looks()[1]['id']
            app._cycle_look(-1)
            assert app.current.state.look.preset_id == builtin_looks()[0]['id']
            app.look_checkbox.toggle()

            app.look_checkbox.toggle()
            app._on_look_selected('Blue House')
            app._on_look_strength(43)
            pump(app,lambda: app.busy_state == 'idle' and app._detail_texture_cache is not None and
                 app._detail_texture_cache[0]==app._detail_texture_signature())
            assert app.current.state.look.enabled and app.current.state.look.strength==.43
            assert app.look_slider.cget('state')=='normal'
            pump(app, lambda: app._look_settings_job is None)
            assert app._flush_state_save()
            sidecar_before = source.sidecar_path.read_bytes()
            look_before = asdict(app.current.state.look)
            writes_before = len(settings_writes)
            menu = app.look_menu
            def open_looks():
                menu = app.look_menu
                if app.tk.call('tk', 'windowingsystem') == 'x11':
                    menu._open_dropdown_menu()
                else:
                    # Exercise the actual commands without blocking the GUI thread in TrackPopupMenu.
                    assert menu._begin()
                assert menu.is_open

            def highlight(label):
                group = next(group for group in menu.groups
                             if label in [group.entrycget(i, 'label') for i in range(group.index('end') + 1)])
                group.activate(label)
                group.event_generate('<<MenuSelect>>')
                return group

            open_looks()
            native = menu._dropdown_menu
            assert [native.entrycget(i, 'label') for i in range(len(menu.groups))] == [
                'Farbfilm & Kameralooks', 'Schwarzweiß & Tonung', 'Kino-Looks',
                'Nacht & Effekte', 'Retro & Labor', 'Licht & Stimmung',
            ]
            assert native.entrycget('end', 'label') == 'Import (.cube, .png)'
            labels = [group.entrycget(i, 'label') for group in menu.groups
                      for i in range(group.index('end') + 1)]
            assert labels == menu.cget('values')[:-1]
            assert labels[labels.index('Cyanotypie') + 1] == 'Kino klassisch'
            highlight('Matrix')
            pump(app, lambda: getattr(app._look_hover_state, 'preset_id', None) == 'matrix')
            assert app._look_hover_state.preset_id == 'matrix'
            assert asdict(app.current.state.look) == look_before
            assert source.sidecar_path.read_bytes() == sidecar_before
            assert len(settings_writes) == writes_before
            app._on_escape()
            assert app._look_hover_state is None and not menu.is_open
            open_looks()
            highlight('Matrix')
            menu.close_menu()
            assert app._look_hover_job is None
            open_looks()
            highlight('Matrix').invoke('Matrix')
            assert app.current.state.look.preset_id == 'matrix'
            open_looks()
            highlight('Blue House')
            pump(app, lambda: getattr(app._look_hover_state, 'preset_id', None) == 'blue_house')
            with patch('stereofine.look_controls.filedialog.askopenfilename', return_value='') as choose_file:
                native.invoke('end')
            choose_file.assert_called_once()
            assert app._look_hover_state is None, app._look_hover_state
            assert app.current.state.look.preset_id == 'matrix', app.current.state.look
            assert app._flush_state_save()
            assert json.loads(source.sidecar_path.read_text('utf-8'))['look']['preset_id'] == 'matrix'
            geometry=(asdict(app.current.state.framing),asdict(app.current.state.manual),
                      asdict(app.current.state.floating_window))
            app._zoom_inspection(2)
            pump(app,lambda: app._inspection_view.active and app._view_source_box is not None)
            scale=app._inspection_view.scale;center=app._inspection_view.center
            app._on_detail_press();pump(app,lambda: app.detail_active)
            app._end_detail_preview();pump(app)
            assert app._inspection_view.active and app._inspection_view.scale==scale
            assert app._inspection_view.center==center
            assert geometry==(asdict(app.current.state.framing),asdict(app.current.state.manual),
                              asdict(app.current.state.floating_window))

            app._measure_tool_var.set(True);app._toggle_point_measurement()
            box=app._view_source_box
            x=(box[0]+box[2])/2;y=(box[1]+box[3])/2
            for index, px in enumerate((x,x+10)):
                dw,dh=app._preview_display_size
                label=app.preview_label._label
                event=SimpleNamespace(x_root=label.winfo_rootx()+(label.winfo_width()-dw)/2+
                    (px-box[0])/(box[2]-box[0])*dw,
                    y_root=label.winfo_rooty()+(label.winfo_height()-dh)/2+(y-box[1])/(box[3]-box[1])*dh)
                if index == 0:
                    app._on_view_measure_click(event)
                else:
                    app._on_view_double_click(event)
            assert len(app._point_measurements)==2
            measured=measured_deviation(*app._point_measurements,app._view_native_size[0])
            assert abs(measured-10000/1024)<1e-6,measured
            app._on_escape()
            assert not app._measure_tool_var.get() and app._inspection_view.active
            app._on_view_double_click(None);pump(app)
            assert not app._inspection_view.active
            wheel = SimpleNamespace(x_root=app.preview_frame.winfo_rootx(),
                                    y_root=app.preview_frame.winfo_rooty())
            app._on_view_wheel(wheel, 1)
            assert app._inspection_view.active and not app._fit_notice
            with patch.object(app, 'after', wraps=app.after) as schedule:
                app._on_view_wheel(wheel, -1)
                assert any(call.args == (1000, app._clear_fit_notice) for call in schedule.call_args_list)
            fit_job = app._fit_notice_job
            assert app._fit_notice and fit_job is not None
            app._on_view_wheel(wheel, -1)
            assert app._fit_notice and app._fit_notice_job == fit_job
            app._on_view_wheel(wheel, 1)
            assert app._inspection_view.active and not app._fit_notice
            app._on_view_wheel(wheel, -1)
            assert app._fit_notice
            pump(app, lambda: not app._fit_notice, timeout=3)
            assert not app._inspection_view.active
            assert app._flush_state_save()
            saved=json.loads(source.sidecar_path.read_text('utf-8'))
            assert saved['look']['strength']==.43

            app.show_deviation_points.set(True);app._on_deviation_option_changed()
            app.start_processing()
            pump(app,lambda: app.busy_state=='idle' and app.current.state.alignment.valid,timeout=90)
            assert app.current.state.disparity.endpoints.get('coordinate_system')=='aligned_master'
            pump(app)
            app._preview_ctk_image._light_image.save(output/'near-far-preview.png')

            help_sizes = {}
            for language in ('de','en'):
                app.settings.language=language;app._rebuild_for_language();pump(app)
                assert app._t('help_heading')==('Bedienhilfe' if language=='de' else 'Controls')
                assert app.save_series_input_button.cget('text') == (
                    'Als Ordnerausrichtung speichern' if language == 'de' else 'Save as folder orientation')
                assert app._t('series_input_saved') == (
                    'Ordnerausrichtung gespeichert.' if language == 'de' else 'Folder orientation saved.')
                assert int(app.save_series_input_button.grid_info()['row']) == int(app.swap_eyes_box.grid_info()['row']) + 1
                if language == 'en':
                    assert list(app.look_menu.section_headers.values()) == [
                        'Color Film & Camera Looks', 'Monochrome & Toning', 'Cinema Looks',
                        'Night & Effects', 'Retro & Lab', 'Light & Mood',
                    ]
                    assert app.look_menu.cget('values')[39] == 'Fall Colors'
                    assert app.look_menu.cget('values')[42] == 'Rose Gold'
                with patch('stereofine.controls_guide.work_area', return_value=(0, 0, 1920, 1040)):
                    app.show_shortcuts_help()
                window=app._shortcut_help_window;window.withdraw();pump(app)
                assert window.winfo_exists()
                assert len(window.groups) == 6
                labels = {label.cget('text') for label in window.actions}
                if language == 'de':
                    assert {
                        'Übernehmen und neu justieren', 'Verwerfen',
                        'Ansicht einpassen',
                        'Ansicht einpassen (bei Ansichtszoom, außerhalb des Messmodus)',
                        'Menü, Hilfe oder Messmodus schließen. Sonst bei Zoom die Ansicht einpassen '
                        'oder bei eingepasster Ansicht das Vollbild verlassen.',
                        'Kontextmenü öffnen (Disparitätsmesser bei Anaglyphen)',
                        'LUT ein-/ausschalten', 'LUT einschalten, dann durch Looks blättern',
                        'LUT-Stärke um 5 Prozentpunkte ändern',
                        'Bildbearbeitungsregler über Schiene oder Griff verstellen',
                        'Bildbearbeitungsregler auf Standardwert zurücksetzen',
                    } <= labels
                else:
                    assert {
                        'Apply and realign', 'Discard',
                        'Fit view',
                        'Fit view (when zoomed, outside measurement mode)',
                        'Close the menu, help or measurement mode. Otherwise fit the zoomed view, '
                        'or exit fullscreen if already fitted.',
                        'Open context menu (disparity meter in anaglyph views)',
                        'Toggle LUT', 'Enable LUT, then browse looks',
                        'Adjust LUT strength by 5 percentage points',
                        'Adjust the image editing slider over its track or handle',
                        'Reset an image editing slider to its default',
                    } <= labels
                width, height = window.initial_window_size
                assert window.initial_content_height + 100*window.scale <= height
                help_sizes[language] = [width, height, window.initial_columns]
                app._on_escape();assert app._shortcut_help_window is None

            for name,pixels in [('second_l.png',left),('second_r.png',right)]:
                Image.fromarray(pixels).save(folder/name)
            other = source_from_pair(folder/'second_l.png',folder/'second_r.png',folder)
            assert app._flush_state_save()
            inactive_look = replace(app._current_look_option(), enabled=False)
            app.deiconify()
            app.update_idletasks()
            with patch.object(app, '_current_look_option', return_value=inactive_look):
                app.show_folder_settings()
            dialog = app._folder_dialog
            pump(app, lambda: dialog.cancel_button.winfo_viewable() and dialog.apply_button.winfo_viewable())
            check_opening(dialog, gui.asset_path("stereofine.ico"))
            from stereofine.dialog_buttons import DialogButton
            assert all(isinstance(b, DialogButton) for b in (dialog.cancel_button, dialog.apply_button))
            assert dialog.cancel_button.winfo_x() + dialog.cancel_button.winfo_width() <= dialog.apply_button.winfo_x()
            look_label = dialog.checkboxes[1].master.grid_slaves(row=3, column=1)[0]
            assert look_label.cget('text') == app._t('folder_off')
            dialog.cancel()
            app.withdraw()
            app._set_exposure(.4)
            app.show_folder_settings()
            dialog = app._folder_dialog
            assert len(dialog.sources) == 2
            assert set(dialog.selection) == {'aspect', 'look', 'color', 'exposure'}
            assert not any(value.get() for value in dialog.selection.values())
            assert str(dialog.apply_button.cget('state')) == 'disabled'
            dialog.update_idletasks()
            button_row = dialog.apply_button.master
            initial_button_y = button_row.winfo_y()
            initial_dialog_height = dialog.winfo_reqheight()
            assert initial_button_y > 0
            assert dialog.progress.cget('fg_color') == '#181818'
            dialog.selection['look'].set(True)
            dialog.selection['exposure'].set(True)
            dialog._changed()
            assert str(dialog.apply_button.cget('state')) == 'normal'
            dialog.start()
            dialog.update_idletasks()
            assert button_row.winfo_y() == initial_button_y
            assert dialog.winfo_reqheight() == initial_dialog_height
            assert dialog.progress.cget('fg_color') == '#333333'
            assert str(dialog.cancel_button.cget('state')) == 'normal'
            pump(app, lambda: app.busy_state == 'idle' and app._folder_dialog is None)
            saved_other = json.loads(other.sidecar_path.read_text('utf-8'))
            assert set(saved_other) == {'schema_version', 'source', 'look', 'photo'}
            assert saved_other['photo'] == {'exposure': .4}
            assert saved_other['look']['preset_id'] == 'matrix', (saved_other, dialog.look, app.current.state.look)
            assert app.current.source == source and app.current.state.alignment.valid
            assert app._folder_feedback

            app.settings.custom_output_folder=str(folder/'chosen-output')
            app.settings.use_input_output_subfolder=False
            app.use_input_subfolder.set(False)
            before_defaults = source.sidecar_path.read_bytes()
            with patch('stereofine.app_dialogs.askyesno', return_value=True):
                app.restore_program_defaults();pump(app)
            assert app.settings.custom_output_folder==str(folder/'chosen-output')
            assert not app.use_input_subfolder.get()
            assert app.current.state.look.enabled and app.current.state.look.preset_id == 'matrix'
            assert app.look_slider.cget('state')=='normal'
            assert not app.current.state.color.enabled and app.settings.color_match_enabled
            assert not app.settings.look_enabled and source.sidecar_path.read_bytes() == before_defaults
            assert not app.show_deviation_points.get()
            assert app._effective_sbs_suffix() == '_sbs'
            assert not hasattr(app, 'custom_sbs_suffix_box')
            app.look_checkbox.toggle()
            assert not app.look_enabled.get() and app.look_menu.cget('state') == 'disabled'
            app.look_menu._open_dropdown_menu()
            assert not app.look_enabled.get() and not app.look_menu.is_open
            app.look_checkbox.toggle()
            open_looks()
            app.look_checkbox.toggle()
            assert not app.look_enabled.get() and not app.look_menu.is_open
            app.look_checkbox.toggle()

            for name, pixels in [('third_l.png', left), ('third_r.png', right)]:
                Image.fromarray(pixels).save(folder/name)
            third = source_from_pair(folder/'third_l.png', folder/'third_r.png', folder)
            app.left_orientation.set('180'); app.right_orientation.set('180')
            app._on_input_transform_changed()
            app._set_source_collection([source, other, third], 0, batch=True)
            pump(app, lambda: app.busy_state == 'idle' and app.current.source == source)
            series_path = source.sidecar_path.with_name('orientation.json')
            assert not series_path.exists()
            app.show_folder_settings()
            dialog = app._folder_dialog
            dialog.selection['look'].set(True)
            dialog._changed()
            dialog.start()
            pump(app, lambda: app.busy_state == 'idle' and app._folder_dialog is None)
            assert not series_path.exists()
            assert json.loads(other.sidecar_path.read_text('utf-8')) == saved_other
            first_prefetch, second_prefetch = app._prefetched
            assert first_prefetch.source == other and second_prefetch.source == third
            _, _, prepared, first_bytes = first_prefetch.future.result(timeout=15)
            _, _, second_prepared, second_bytes = second_prefetch.future.result(timeout=15)
            assert prepared.fitted_frame is not None and second_prepared.fitted_frame is not None
            assert first_bytes + second_bytes <= app._browse_history.retained_bytes <= app._browse_history.budget
            with patch.object(app.worker, 'start', side_effect=AssertionError('warm browse started a worker')):
                app.next_source()
            assert app.busy_state == 'idle' and app.current is prepared.session
            assert second_prefetch in app._prefetched
            assert second_bytes <= app._browse_history.retained_bytes <= app._browse_history.budget
            np.testing.assert_array_equal(np.asarray(app._preview_pil), np.asarray(prepared.fitted_frame.image))
            assert app.left_orientation.get() == app.right_orientation.get() == '180'
            assert app.current.state.look.preset_id == 'matrix'
            with patch.object(app.worker, 'start', side_effect=AssertionError('warm return started a worker')):
                app.previous_source()
                assert app.busy_state == 'idle' and app.current.source == source
                app.next_source()
                assert app.busy_state == 'idle' and app.current.source == other
            np.testing.assert_array_equal(np.asarray(app._preview_pil), np.asarray(prepared.fitted_frame.image))
            batch_options = ProcessingOptions(defaults=app._source_defaults(other), save_sidecar=False)
            inherited = process_source(other, batch_options).state.input_transform
            assert inherited.left_orientation == inherited.right_orientation == '180'

            app.left_orientation.set('0'); app.right_orientation.set('0')
            app._on_input_transform_changed()
            assert app._flush_state_save()
            explicit = process_source(other, batch_options).state.input_transform
            assert explicit.left_orientation == explicit.right_orientation == '0'
            assert app._source_defaults(third).left_orientation == '0'
            # The preceding folder operation gave the third image an explicit look.
            # Remove that fixture field to exercise browsing with no saved look.
            third_settings = json.loads(third.sidecar_path.read_text('utf-8'))
            third_settings.pop('look')
            third.sidecar_path.write_text(json.dumps(third_settings), encoding='utf-8')
            with patch('stereofine.app_dialogs.askyesno', return_value=True):
                app.restore_program_defaults()
            pump(app)
            assert not app.settings.look_enabled and app.settings.look_preset_id == ''
            previous_look = asdict(app.current.state.look)
            assert previous_look['enabled'] and previous_look['preset_id'] == 'matrix'
            app.next_source()
            pump(app, lambda: app.busy_state == 'idle' and app.current.source == third)
            assert asdict(app.current.state.look) == previous_look
            assert not json.loads(third.sidecar_path.read_text('utf-8')).get('look')
            assert app.left_orientation.get() == app.right_orientation.get() == '0'
            app.previous_source()
            pump(app, lambda: app.busy_state == 'idle' and app.current.source == other)
            assert asdict(app.current.state.look) == previous_look
            app._set_source_collection([source, other, third], 2, batch=True)
            pump(app, lambda: app.busy_state == 'idle' and app.current.source == third)
            assert not app.current.state.look.enabled and app.current.state.look.preset_id == ''
            assert app.current.state.look.strength == 1.0
            assert app.look_choice.get() == app.look_menu.cget('values')[0]
            app.previous_source()
            pump(app, lambda: app.busy_state == 'idle' and app.current.source == other)
            assert app.left_orientation.get() == app.right_orientation.get() == '0'
            app.left_orientation.set('180'); app.right_orientation.set('180')
            app._on_input_transform_changed()
            assert app.left_orientation.get() == app.right_orientation.get() == '180'
            assert app._flush_state_save()
            saved_orientation = json.loads(other.sidecar_path.read_text('utf-8'))
            assert saved_orientation['input_state']['left_orientation'] == '180'
            assert 'input_override' not in saved_orientation
            assert not series_path.exists()
            assert app.save_series_input_button.cget('state') == 'normal'
            button = app.save_series_input_button
            size = button.winfo_width(), button.winfo_height()
            status = app._folder_feedback
            button.invoke()
            assert button.cget('text') == app._t('series_input_saved')
            button.invoke()
            assert button.cget('text') == app._t('save_series_input')
            pump(app, lambda: button.cget('text') == app._t('series_input_saved'), timeout=2)
            assert size == (button.winfo_width(), button.winfo_height())
            assert app._folder_feedback == status
            pump(app, lambda: button.cget('text') == app._t('save_series_input'), timeout=4)
            with patch.object(gui, 'save_series_input', side_effect=OSError('read only')), \
                    patch.object(gui.messagebox, 'showerror') as error:
                button.invoke()
                error.assert_called_once()
                assert button.cget('text') == app._t('save_series_input')
            saved_series = series_path.read_bytes()
            assert json.loads(saved_series)['input_state']['left_orientation'] == '180'
            app.left_orientation.set('0'); app.right_orientation.set('0')
            app._on_input_transform_changed()
            assert app._flush_state_save()
            batch_options = ProcessingOptions(defaults=app._source_defaults(third), save_sidecar=False)
            persisted = process_source(third, batch_options).state.input_transform
            assert persisted.left_orientation == persisted.right_orientation == '180'
            app.next_source()
            pump(app, lambda: app.busy_state == 'idle' and app.current.source == third)
            assert app.left_orientation.get() == app.right_orientation.get() == '180'
            app.previous_source()
            pump(app, lambda: app.busy_state == 'idle' and app.current.source == other)
            assert app.left_orientation.get() == app.right_orientation.get() == '0'
            assert series_path.read_bytes() == saved_series
            check_visible_shortcuts(app)
            check_favorite_filter(app, source, other, third)
            assert not messages,messages
            assert not errors,errors
            report=dict(loading=True,look_strength_sidecar=True,zoom_preserves_crop=True,
                        z_restores_view=True,measurement_zoom_invariant=True,escape_priority=True,
                        near_far_evidence=True,help_languages=['de','en'],defaults_keep_destination=True,
                        hover_preview=True,folder_apply=True,field_activation=True,help_sizes=help_sizes,
                        series_orientation=True,defaults_keep_image=True,folder_buttons_stable=True,
                        visible_shortcuts=True,favorite_navigation=True,windows_help_titlebar=sys.platform == 'win32',
                        callback_errors=errors)
            (output/'gui-controls.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
            print(json.dumps(report))
        finally:
            app.worker.cancel_all();app.measurement_worker.cancel_all();app.destroy()


if __name__=='__main__':main()
