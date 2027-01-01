from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .config import ASPECT_RATIOS, normalize_aspect_code
from .resources import settings_path
from .output_naming import validate_sbs_suffix

SETTINGS_SCHEMA_VERSION = 2
_SESSION_LOOK_FIELDS = {"look_enabled", "look_preset_id", "look_path", "look_strength"}


@dataclass
class AppSettings:
    schema_version: int = SETTINGS_SCHEMA_VERSION
    language: str = "de"
    last_input_location: str = ""
    use_input_output_subfolder: bool = True
    custom_output_folder: str = ""
    default_aspect: str = "original"
    analysis_method: str = "AKAZE"
    color_match_enabled: bool = True
    append_deviation_to_filename: bool = False
    gray_anaglyph: bool = False
    save_cross: bool = False
    save_anaglyph: bool = True
    use_custom_sbs_suffix: bool = False
    sbs_suffix: str = "_cs"
    look_enabled: bool = False
    look_preset_id: str = ""
    look_path: str = ""
    look_strength: float = 1.0
    last_lut_location: str = ""
    show_deviation_points: bool = False
    photos: dict | None = None

    def normalize(self) -> "AppSettings":
        self.schema_version = SETTINGS_SCHEMA_VERSION
        if self.language not in {"de", "en"}:
            self.language = "de"
        self.default_aspect = normalize_aspect_code(self.default_aspect)
        if self.default_aspect not in ASPECT_RATIOS:
            self.default_aspect = "original"
        self.analysis_method = str(self.analysis_method or "AKAZE").upper()
        if self.analysis_method not in {"AKAZE", "SIFT"}:
            self.analysis_method = "AKAZE"
        self.use_input_output_subfolder = bool(self.use_input_output_subfolder)
        self.color_match_enabled = bool(self.color_match_enabled)
        self.append_deviation_to_filename = bool(self.append_deviation_to_filename)
        self.gray_anaglyph = bool(self.gray_anaglyph)
        self.save_cross = bool(self.save_cross)
        self.save_anaglyph = bool(self.save_anaglyph)
        self.use_custom_sbs_suffix = bool(self.use_custom_sbs_suffix)
        from .state import LookState
        look = LookState(self.look_enabled, self.look_preset_id,
                         self.look_path, self.look_strength).normalize()
        self.look_enabled, self.look_preset_id = look.enabled, look.preset_id
        self.look_path, self.look_strength = look.path, look.strength
        self.show_deviation_points = bool(self.show_deviation_points)
        try:
            self.sbs_suffix = validate_sbs_suffix(self.sbs_suffix)
        except ValueError:
            self.sbs_suffix = "_cs"
        return self

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppSettings":
        values = {
            field: data.get(field, getattr(cls(), field))
            for field in cls.__dataclass_fields__
            if field not in _SESSION_LOOK_FIELDS
        }
        # Earlier builds kept the mandatory standard as the inactive custom
        # default. Use COSIMA there; retain active or other custom choices.
        if (data.get("schema_version", 1) != SETTINGS_SCHEMA_VERSION
                and not values["use_custom_sbs_suffix"] and data.get("sbs_suffix") == "_sbs"):
            values["sbs_suffix"] = "_cs"
        # Read the former preference once. Explicit profiles always win.
        from .photo_profiles import Photos
        if values["photos"]:
            try:
                profile = Photos(**values["photos"])
            except (TypeError, ValueError):
                values["photos"] = None
            else:
                values["save_anaglyph"] = profile.enabled
                values["use_custom_sbs_suffix"] = profile.sbs_suffix != "_sbs"
                if values["use_custom_sbs_suffix"]:
                    values["sbs_suffix"] = profile.sbs_suffix
        elif data.get("tiff_sbs") is True:
            values["photos"] = Photos(sbs="tif16", enabled=bool(values["save_anaglyph"])).dump()
        return cls(**values).normalize()

    def to_dict(self) -> dict[str, Any]:
        result = {name: value for name, value in asdict(self.normalize()).items()
                  if name not in _SESSION_LOOK_FIELDS}
        if self.photos:
            # Keep the inactive custom suffix for the next time it is enabled.
            profile = result["photos"]
            profile["enabled"] = result.pop("save_anaglyph")
            profile["sbs_suffix"] = self.sbs_suffix if result.pop("use_custom_sbs_suffix") else "_sbs"
        return result

    def restored_defaults(self) -> "AppSettings":
        """Reset parameters while retaining language and dialog/output choices."""
        fresh = AppSettings()
        for name in ("language", "last_input_location", "last_lut_location",
                     "custom_output_folder", "use_input_output_subfolder"):
            setattr(fresh, name, getattr(self, name))
        return fresh


def load_settings(path: Path | None = None) -> AppSettings:
    path = path or settings_path()
    if not path.exists():
        return AppSettings()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("settings root must be an object")
        return AppSettings.from_dict(data)
    except Exception:
        # A corrupt preference file must never prevent StereoFine from starting.
        return AppSettings()


def save_settings(settings: AppSettings, path: Path | None = None) -> Path:
    path = path or settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(settings.to_dict(), ensure_ascii=False, indent=2) + "\n"
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
    return path

