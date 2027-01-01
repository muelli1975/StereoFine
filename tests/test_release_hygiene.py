from __future__ import annotations

import ast
import unittest
from pathlib import Path

from PIL import Image

from stereofine.config import APP_VERSION
from stereofine.sidecar import SidecarDocument


ROOT = Path(__file__).resolve().parents[1]


class ReleaseHygieneTests(unittest.TestCase):
    def test_release_version_agrees_with_windows_metadata(self):
        self.assertEqual(APP_VERSION, '1.6')
        text = (ROOT/'version_info.txt').read_text(encoding='utf-8')
        for field in ['FileVersion', 'ProductVersion']:
            self.assertIn(f"StringStruct('{field}', '{APP_VERSION}')", text)
        self.assertIn('flags=0x0,', text)

    def test_release_files_exist(self):
        required = [
            "LICENSE.txt",
            "README.md",
            "README_DE.md",
            "docs/portable/README_EN.md",
            "THIRD_PARTY_NOTICES.md",
            "BUILD_WINDOWS.md",
            "docs/releases/1.5.md",
            "StereoFine.spec",
            "version_info.txt",
            "build_windows.ps1",
            "assets/stereofine.ico",
            "assets/stereofine.jpg",
            "assets/ready.wav",
            "licenses/Tcl-8.6-LICENSE.txt",
            "licenses/Tk-8.6-LICENSE.txt",
        ]
        for relative in required:
            self.assertTrue((ROOT / relative).is_file(), relative)

    def test_source_snapshot_contains_no_user_settings(self):
        # Runtime settings and per-image sidecars are created during real use; a
        # release source snapshot must not ship local state accidentally created
        # while validating the bundled start/reference image.
        self.assertFalse((ROOT / "settings.json").exists())
        self.assertFalse((ROOT / "assets" / "_stereofine").exists())
        self.assertEqual(list((ROOT / "assets").rglob("*.sfin")), [])

    def test_release_master_is_expected_asset(self):
        with Image.open(ROOT / "assets/stereofine.jpg") as image:
            self.assertEqual(image.size, (6314, 2160))

    def test_new_sidecar_does_not_write_obsolete_window_fields(self):
        payload = SidecarDocument().to_dict()
        text = repr(payload)
        self.assertNotIn("window_position_percent", text)
        self.assertNotIn("window_back_permille", text)

    def test_runtime_contains_no_release_todos_or_dev_version(self):
        runtime_files = [ROOT / "StereoFine.py", *sorted((ROOT / "src/stereofine").glob("*.py"))]
        for path in runtime_files:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("1.0-dev", text, path.name)
            self.assertNotIn("TODO", text, path.name)
            self.assertNotIn("FIXME", text, path.name)

    def test_build_script_tcl_tk_license_fallback_is_nonfatal(self):
        build_script = (ROOT / "build_windows.ps1").read_text(encoding="utf-8")
        self.assertIn("using the bundled official", build_script.lower())
        self.assertNotIn('throw "Required runtime license file not found:', build_script)

    def test_build_tool_is_pinned(self):
        build_requirements = (ROOT / "requirements-build.txt").read_text(encoding="utf-8")
        self.assertIn("pyinstaller==6.22.2", build_requirements.lower())

    def test_ci_prepares_platform_exiftool_packages(self):
        workflow = (ROOT / ".github" / "workflows" / "build-release.yml").read_text(encoding="utf-8")
        self.assertIn("EXIFTOOL_VERSION:", workflow)
        self.assertIn("sourceforge.net/projects/exiftool/files/exiftool-${version}_64.zip/download", workflow)
        self.assertIn("Image-ExifTool-${VERSION}.tar.gz", workflow)
        self.assertIn("portable-tools/exiftool", workflow)
        self.assertIn("portable-tools/lib", workflow)

    def test_public_gui_keeps_sbs_with_independent_optional_outputs(self):
        gui_source = (ROOT / "src/stereofine" / "gui.py").read_text(encoding="utf-8")
        batch_source = (ROOT / "src/stereofine" / "batch.py").read_text(encoding="utf-8")
        self.assertNotIn("self.output_mode =", gui_source)
        self.assertNotIn("output_mode:", batch_source)
        self.assertIn('output_mode="both" if options.save_anaglyph else "sbs"', batch_source)
        for readme in ("README.md", "README_DE.md", "docs/portable/README_EN.md"):
            text = (ROOT / readme).read_text(encoding="utf-8")
            self.assertNotIn("selected output mode", text.lower(), readme)
            self.assertNotIn("je nach einstellung entstehen", text.lower(), readme)
            self.assertNotIn("- SBS + anaglyph", text, readme)
            self.assertNotIn("- SBS + Anaglyphe", text, readme)
        build_text = (ROOT / "BUILD_WINDOWS.md").read_text(encoding="utf-8").lower()
        self.assertNotIn("selected sbs/anaglyph", build_text)
        self.assertIn("export choices work independently of preview mode", build_text)

    def test_gui_contains_recovered_responsiveness_and_scroll_contract(self):
        gui_source = (ROOT / "src/stereofine" / "gui.py").read_text(encoding="utf-8")
        self.assertNotIn('_bind_sidebar_mousewheel', gui_source)
        self.assertNotIn('_on_sidebar_mousewheel', gui_source)
        metadata_source = (ROOT / 'src/stereofine' / 'metadata.py').read_text(encoding='utf-8')
        self.assertIn('("exiftool.exe", "exiftool")', metadata_source)
        self.assertIn("_save_series_input", gui_source)
        self.assertIn("_schedule_status_refresh", gui_source)
        self.assertIn("PREVIEW_RESIZE_DEBOUNCE_MS = 150", gui_source)
        self.assertIn("self._refresh_preview(rebuild_base=True)", gui_source)
        self.assertIn('self.current_job_kind == "batch" and self._preview_left_current is None', gui_source)
        self.assertIn("ACTIVITY_SPINNER_SIZE = 36", gui_source)
        self.assertIn("ACTIVITY_SPINNER_PERIOD_SEC = 1.0", gui_source)
        self.assertIn("ACTIVITY_MIN_VISIBLE_MS = 200", gui_source)
        self.assertIn("_ensure_status_widgets", gui_source)
        self.assertIn("border_reserve = preview_border_px(width)", gui_source)
        self.assertIn("width - border_reserve * 2", gui_source)
        self.assertNotIn("CTkScrollableFrame(window", gui_source)

    def test_f_shortcut_toggles_existing_favorite_action(self):
        gui_source = (ROOT / "src/stereofine" / "gui.py").read_text(encoding="utf-8")
        i18n_source = (ROOT / "src/stereofine" / "controls_help.py").read_text(encoding="utf-8")
        self.assertIn('bind_all("<f>", self._on_f)', gui_source)
        self.assertIn('bind_all("<F>", self._on_f)', gui_source)
        self.assertIn('bind_all("<KeyRelease-f>", lambda e: self._release_shortcut_key("f"))', gui_source)
        self.assertIn('bind_all("<KeyRelease-F>", lambda e: self._release_shortcut_key("f"))', gui_source)
        self.assertIn('def _on_f(self, event=None):', gui_source)
        self.assertIn('_claim_shortcut_key("f", event)', gui_source)
        self.assertIn('return self._on_favorite_clicked(event)', gui_source)
        self.assertRegex(i18n_source, r'F\s{2,}Favorit setzen/entfernen')
        self.assertRegex(i18n_source, r'F\s{2,}Toggle favorite')
        self.assertIn('`F` – toggle favorite', (ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertIn('`F` – toggle favorite', (ROOT / "docs/portable/README_EN.md").read_text(encoding="utf-8"))
        self.assertIn('`F` – Favorit setzen/entfernen', (ROOT / "README_DE.md").read_text(encoding="utf-8"))

    def test_release_ui_regressions_are_explicitly_guarded(self):
        gui_source = (ROOT / "src/stereofine" / "gui.py").read_text(encoding="utf-8")
        i18n_source = (ROOT / "src/stereofine" / "i18n.py").read_text(encoding="utf-8")
        batch_source = (ROOT / "src/stereofine" / "batch.py").read_text(encoding="utf-8")
        self.assertIn('"start_batch": "Alle justieren"', i18n_source)
        self.assertIn('"start_batch": "Align all"', i18n_source)
        # StereoFine deliberately uses one compact primary-action slot: start in
        # idle, cancel while a worker is active. No second cancel row may return.
        self.assertNotIn("cancel_button", gui_source)
        self.assertIn("def _on_primary_action", gui_source)
        self.assertIn('text=self._t("cancel")', gui_source)
        self.assertIn("_set_start_button_cancel", gui_source)
        self.assertIn("_shortcut_keys_down", gui_source)
        self.assertIn('bind_all("<KeyRelease-F1>"', gui_source)
        self.assertIn('_claim_shortcut_key("ctrl-r"', gui_source)
        self.assertIn("_render_activity_spinner_frame", gui_source)
        self.assertIn("_update_grid_control_state", gui_source)
        self.assertIn("BATCH_PREVIEW_MAX_WIDTH = 960", batch_source)
        self.assertIn("processed.loaded_pair = None", batch_source)

    def test_panel_and_control_edges_follow_standard_010(self):
        # Verify the assigned values. An obsolete comment must not pass the check.
        folder = ROOT / "src/stereofine"
        tree = ast.parse((folder / "theme.py").read_text(encoding="utf-8"))
        for name in ("PANEL_RADIUS", "CONTROL_RADIUS"):
            values = [ast.literal_eval(node.value) for node in tree.body
                      if isinstance(node, ast.Assign) and any(
                          isinstance(t, ast.Name) and t.id == name for t in node.targets)]
            self.assertEqual(values, [0], name)
        for filename, count in (("controls_guide.py", 2), ("folder_dialog.py", 1)):
            tree = ast.parse((folder / filename).read_text(encoding="utf-8"))
            edges = [item.value for node in ast.walk(tree) if isinstance(node, ast.Call)
                     and isinstance(node.func, ast.Attribute) and node.func.attr == "CTkFrame"
                     for item in node.keywords if item.arg == "corner_radius"]
            shared = [v for v in edges if isinstance(v, ast.Name) and v.id == "PANEL_RADIUS"]
            self.assertEqual(len(shared), count, filename)
            self.assertTrue(all(v in shared or ast.literal_eval(v) == 0 for v in edges))

    def test_theme_matches_splattricia_family_reference(self):
        theme = (ROOT / "src/stereofine" / "theme.py").read_text(encoding="utf-8")
        expected = {
            'APP_BG = "#111111"',
            'SECONDARY_BG = "#181818"',
            'PANEL_BG = "#202020"',
            'HOVER_BG = "#282828"',
            'BORDER = "#333333"',
            'TEXT_PRIMARY = "#f2f2f2"',
            'TEXT_SECONDARY = "#b8b8b8"',
            'TEXT_DISABLED = "#727272"',
            'GOLD_DARK = "#9c7c38"',
            'GOLD_LIGHT = "#c6a95e"',
        }
        for line in expected:
            self.assertIn(line, theme)
        from stereofine import ui_standard
        self.assertEqual(ui_standard.colors("danger")[1], "#7f3939")
        self.assertEqual(ui_standard.colors("danger", hover=True)[:2], ("#944545", "#944545"))


if __name__ == "__main__":
    unittest.main()

