"""Native widget-state, text-entry and output-option integration checks."""
from copy import deepcopy
from pathlib import Path
import time

import customtkinter as ctk
import numpy as np
from PIL import ImageGrab

from stereofine.output_naming import suffix_labels
from stereofine.theme import TEXT_DISABLED


def check_export_options(app, checks, language):
    assert app.save_anaglyph.get()
    dialog = app._open_photos()
    assert dialog.ana_box.cget('text') == 'Anaglyph'
    assert dialog.enabled.get() and not dialog.flags['cross'].get()
    assert all(not hasattr(app, key) for key in ('sbs_suffix_menu', 'custom_sbs_suffix_box', 'deviation_filename_box'))
    field = dialog.entries['sbs_suffix']
    assert field.cget('values') == ['_sbs', *suffix_labels(language)]
    assert field.get() == app._effective_sbs_suffix() == '_sbs'
    dialog.mode.set(dialog.modes[1])
    dialog.ana_box.invoke()
    assert dialog.mode.cget('state') == 'disabled' and dialog.mode.get() == dialog.modes[1]
    assert dialog.mode.cget('text_color_disabled') == TEXT_DISABLED
    dialog.apply()
    assert not app.save_anaglyph.get() and app.gray_anaglyph.get()
    for index, expected in enumerate(('_sbs', '_s', '_cs', '-lr', '')):
        dialog = app._open_photos()
        field = dialog.entries['sbs_suffix']
        old = app._effective_sbs_suffix()
        field._dropdown_menu.invoke(index)
        assert app._effective_sbs_suffix() == old
        dialog.apply()
        assert app._effective_sbs_suffix() == expected
        assert type(app.settings).from_dict(app.settings.to_dict()).photos['sbs_suffix'] == expected
    dialog = app._open_photos()
    field = dialog.entries['sbs_suffix']
    entry = field._entry
    entry.focus_force()
    app.update()
    before = deepcopy(app.current.state)
    field.set('')
    for key in 'afgszmlrtb':
        entry.event_generate('<KeyPress-'+key+'>')
        entry.event_generate('<KeyRelease-'+key+'>')
    app.update()
    assert field.get() == 'afgszmlrtb' and app.current.state == before
    field.set('bad?')
    dialog.apply()
    assert dialog.winfo_exists() and app._effective_sbs_suffix() == ''
    field.set('_mein_sbs')
    dialog.apply()
    app.update()
    assert app.settings.sbs_suffix == '_mein_sbs'
    dialog = app._open_photos()
    dialog.reset()
    assert app._effective_sbs_suffix() == '_mein_sbs'
    dialog.cancel()
    app.update()
    assert app._effective_sbs_suffix() == '_mein_sbs'

    def assert_image_keys_work():
        app.update()
        focused = app.focus_get()
        assert focused is not None and focused is not entry, str(focused)
        before_x = app.current.state.manual.delta_x_px
        focused.event_generate('<KeyPress-Right>')
        focused.event_generate('<KeyRelease-Right>')
        app.update()
        assert app.current.state.manual.delta_x_px == before_x+1

    assert_image_keys_work()
    # Exercise the real source-loading worker, not a test-only session swap.
    source = app.current.source
    app._set_source_collection([source], 0, batch=False)
    deadline = time.monotonic()+30
    while app.busy_state != 'idle' and time.monotonic() < deadline:
        app.update()
        time.sleep(.01)
    assert app.busy_state == 'idle'
    assert app.current.source == source
    first_loaded = np.asarray(app._preview_pil).copy()
    deadline = time.monotonic()+.4
    while time.monotonic() < deadline:
        app.update()
        np.testing.assert_array_equal(np.asarray(app._preview_pil), first_loaded)
        time.sleep(.01)
    assert_image_keys_work()
    for busy in ('save', 'batch', 'analysis', 'idle'):
        app.busy_state = busy
        app._refresh_control_states()
        assert app.photos_button.cget('state') == ('normal' if busy == 'idle' else 'disabled')
        assert app.settings.sbs_suffix == '_mein_sbs'
    for scale in (1., 1.5, 2.):
        ctk.set_widget_scaling(scale)
        ctk.set_window_scaling(scale)
        app.update()
        assert app.photos_button.winfo_x()+app.photos_button.winfo_width() <= app.sidebar.winfo_width()+2
    ctk.set_widget_scaling(1.)
    ctk.set_window_scaling(1.)
    app.save_anaglyph.set(False)
    app._persist_settings()
    app.sidebar._parent_canvas.yview_moveto(.65)
    app.update()
    Path('build').mkdir(exist_ok=True)
    ImageGrab.grab().save(f'build/gui-tiff-detail-output-{language}.png')
    dialog = app._open_photos()
    dialog.reset()
    dialog.apply()
    app._reset_keyboard_modes()
    checks.append(dict(language=language, optional_anaglyph_retains_grayscale=True,
                       custom_suffix_preserved=True, text_entry_never_edits_image=True,
                       apply_cancel_restore_image_keys=True,
                       invalid_suffix_rejected=True,
                       source_loading_restores_image_keys=True,
                       first_loaded_frame_is_stable=True,
                       disabled_colors_match_shared_palette=True, output_options_dpi_checked=True))
