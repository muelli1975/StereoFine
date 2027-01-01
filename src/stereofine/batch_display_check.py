"""Exercise the visible batch status in a freshly unpacked portable test build."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import time

from PIL import Image

from . import gui
from .batch import batch_worker_count
from .resources import start_image_bytes
from .sources import discover_stereo_file_sources


def check_batch_display(destination: Path):
    app = gui.StereoFineApp()

    if app.settings.language == "en":
        gui.ctk.set_widget_scaling(1.25)

    def wait_until(predicate, sample=lambda: None):
        deadline = time.monotonic() + 180
        while not predicate():
            app.update()
            sample()
            if time.monotonic() > deadline:
                raise TimeoutError("Timed out waiting for packaged batch UI")
            time.sleep(.01)

    try:
        # Keep a slow first source ahead of quicker genuine stereo pairs.
        with tempfile.TemporaryDirectory(prefix="stereofine-batch-check-") as directory:
            root = Path(directory)
            with Image.open(BytesIO(start_image_bytes())) as master:
                for index, width in enumerate((3200, 640, 680, 720, 760, 800)):
                    height = round(width * master.height / master.width)
                    master.resize((width, height)).save(root / f"scene{index}.jpg", quality=94)
            sources = discover_stereo_file_sources(root)
            assert len(sources) == 6
            app._set_source_collection(sources, 0, batch=True)
            wait_until(lambda: app.busy_state == "idle" and app.current is not None)
            width, height = (1100, 700) if app.settings.language == "de" else (1280, 800)
            app.geometry(f"{width}x{height}")
            app.update()
            label = app._status_line_widgets["input"]
            assert label.winfo_viewable()
            displayed_image = app.preview_label._label.cget('image')
            assert displayed_image and int(app.tk.call('image', 'width', str(displayed_image))) > 1
            parallel = batch_worker_count(app.current.loaded_pair) > 1
            runs = []
            for analysis_only in (True, False):
                app.analysis_only.set(analysis_only)
                app._on_batch_mode_option_changed()
                app.start_processing()
                assert app.current_job_kind == "batch"
                key = "batch_analyzed" if analysis_only else "batch_finished"
                initial = app._t(key, done=0, total=6, active=0)
                assert label.cget("text").splitlines()[0] == initial
                seen = []
                first_completed_early = []

                def sample():
                    if app.current_job_kind != "batch":
                        return
                    line = label.cget("text").splitlines()[0]
                    if not seen or seen[-1] != line:
                        seen.append(line)
                    if analysis_only and app._batch_progress_index == 1 and app._batch_progress_state is None:
                        if line and not line.startswith("0/"):
                            first_completed_early.append(line)

                wait_until(lambda: app.busy_state == "idle", sample)
                expected = {app._t(key, done=d, total=6, active=a): (d, a)
                            for d in range(7) for a in range(7)}
                assert seen and all(s in expected for s in seen), seen
                assert any(expected[s][1] > 0 for s in seen), seen
                assert any(expected[s][0] > 0 for s in seen), seen
                if analysis_only:
                    if parallel:
                        assert first_completed_early, ("Later completion missing before first preview", seen)
                    report = (root / "stereofine_analysis.txt").read_text(encoding="utf-8")
                    assert all(s.base_name in report for s in sources)
                else:
                    output = root / "output" / "sbs"
                    for source in sources:
                        with Image.open(output / f"{source.base_name}_sbs.jpg") as exported:
                            exported.verify()
                runs.append(dict(mode=key, displayed=seen, later_pair_first=first_completed_early[:1]))
            destination.write_text(json.dumps(dict(ok=True, language=app.settings.language,
                                                   window=[width, height], runs=runs)), encoding="utf-8")
    finally:
        app.destroy()
