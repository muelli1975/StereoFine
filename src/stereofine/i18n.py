from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from .controls_help import HELP_TEXT_DE, HELP_TEXT_EN

Language = str

TEXTS: dict[str, dict[str, str]] = {
    "de": {
        "subtitle": "Stereofotos ausrichten und feinjustieren",
        "language": "Sprache",
        "fullscreen": "Vollbild",
        "windowed": "Fensteransicht",
        "input": "Eingabe",
        "single_edit": "Einzelbildbearbeitung",
        "batch_processing": "Stapelverarbeitung",
        "batch_pair_tooltip": "Bei getrennten L- und R-Unterordnern den gemeinsamen Oberordner auswählen.",
        "left_right": "Links/Rechts",
        "full_sbs_mpo": "Full-SBS/MPO",
        "analysis_only": "Nur Analyse · Textbericht",
        "favorites_only": "Nur Favoriten ausgeben",
        "favorite_filter": "★ Nur Favoriten anzeigen",
        "favorite_filter_empty": "In diesem Ordner sind keine Favoriten markiert.",
        "alignment": "Ausrichtung",
        "left": "Links",
        "right": "Rechts",
        "mirror": "Spiegeln",
        "swap_eyes": "Links/Rechts tauschen",
        "analysis_method": "Analyseverfahren",
        "image_output": "Bild und Ausgabe",
        "aspect_ratio": "Seitenverhältnis",
        "color_match": "Symmetrische Farbangleichung",
        "detail_loading": "100-%-Ansicht wird vorbereitet …",
        "tiff_tooltip": "Speichert das SBS-Bild als verlustfrei komprimiertes TIFF. Die Farbtiefe wird entsprechend der Eingabe mit 8 oder 16 Bit pro Kanal erhalten.",
        "state_save_warning": "⚠ Einstellungen nicht gespeichert!\nBitte Schreibrechte prüfen.",
        "state_save_failed": "Die aktuellen Einstellungen konnten nicht gespeichert werden. Die Änderungen bleiben erhalten.\n\n{text}",
        "settings_save_failed": "Die Voreinstellungen konnten nicht gespeichert werden. Die aktuelle Sitzung bleibt nutzbar.\n\n{text}",
        "close_unsaved": "Die Bildanpassungen konnten nicht gespeichert werden. Änderungen verwerfen und StereoFine schließen?\n\n{text}",
        "deviation_filename": "Deviation im Dateinamen",
        "gray_anaglyph": "Graustufen-Anaglyphen",
        "save_anaglyph": "Anaglyphen speichern",
        "custom_sbs_suffix": "Eigene SBS-Endung",
        "invalid_sbs_suffix": "Der SBS-Dateinamenszusatz darf höchstens 80 Zeichen lang sein und keine für Dateinamen unzulässigen Zeichen enthalten. Punkt und Leerzeichen sind am Ende nicht erlaubt.",
        "save_cross": "Kreuzblick speichern",
        "preview_cross": "Kreuzblick",
        "output": "Ausgabe",
        "use_input_subfolder": "Unterordner im Eingabeordner verwenden",
        "custom_output_folder": "Eigener Ausgabeordner",
        "choose": "Auswählen …",
        "preview": "Vorschau",
        "preview_color": "Farbig",
        "preview_gray": "Graustufen",
        "grid": "Gitter",
        "grid_off": "Aus",
        "grid_white": "Weiß",
        "grid_black": "Schwarz",
        "grid_spacing": "Gitterabstand",
        "grid_hint": "G schaltet Farbe und Raster durch · Shift+G aus",
        "settings_none": "Einstellungen: –",
        "previous": "◀ Vorheriges",
        "next": "Nächstes ▶",
        "start_single": "Justage starten",
        "start_analysis": "Ordner analysieren",
        "start_favorites": "Favoriten ausgeben",
        "start_batch": "Alle justieren",
        "cancel": "Abbrechen",
        "cancelling": "Abbruch läuft…",
        "save": "Speichern",
        "help_footer": "F1 · Bedienhilfe",
        "look_apply": "LUT anwenden",
        "look_strength": "Stärke: {value} %",
        "exposure": "Belichtung",
        "exposure_tooltip": "Belichtung beider Halbbilder von −2 bis +2 EV.",
        "look_notice": "LUT: {name} · {value} %",
        "look_notice_off": "LUT aus",
        "geometry_notice": "Horizont {roll}° · Perspektive {perspective}",
        "geometry_apply_hint": "Eingabetaste übernimmt",
        "geometry_discard_hint": "Esc oder H verwirft",
        "look_group_film": "Farbfilm & Kameralooks",
        "look_group_monochrome": "Schwarzweiß & Tonung",
        "look_group_cinema": "Kino-Looks",
        "look_group_night": "Nacht & Effekte",
        "look_group_retro": "Retro & Labor",
        "look_group_mood": "Licht & Stimmung",
        "look_import": "LUT importieren (.cube, .png)",
        "look_load_failed": "Die LUT konnte nicht geladen werden:\n\n{text}",
        "program_defaults": "Standardeinstellungen",
        "show_deviation_points": "Nah-/Fernpunkte anzeigen",
        "deviation_meter": "Disparitätsmesser",
        "measure_choose_start": "Startpunkt wählen",
        "measure_choose_end": "Endpunkt wählen",
        "view_zoom": "Ansicht: {value} %",
        "view_fitted": "Ansicht: Eingepasst",
        "output_folder_dialog": "Ausgabeordner auswählen",
        "single_pair_dialog": "Linkes oder rechtes Bild auswählen",
        "single_stereo_dialog": "Full-SBS/MPO-Datei auswählen",
        "batch_pair_dialog": "Links/Rechts-Bildordner auswählen",
        "batch_stereo_dialog": "Full-SBS/MPO-Bildordner auswählen",
        "no_pair_files": "Im gewählten Ordner wurden keine unterstützten Links/Rechts-Bildpaare gefunden.",
        "no_stereo_files": "Im gewählten Ordner wurden keine unterstützten Full-SBS/MPO-Dateien gefunden.",
        "select_output_folder": "Bitte einen Ausgabeordner auswählen.",
        "internal_preview_error": "Interner Fehler: Analyse lieferte kein Vorschaubild.",
        "preview_error": "Vorschaufehler:\n{text}",
        "start_image_error": "Startbild konnte nicht geladen werden:\n{text}",
        "processing_failed_count": "Verarbeitung beendet, aber {count} Fehler sind aufgetreten.\n\n{details}",
        "metadata_warnings": "Bildausgabe abgeschlossen, aber Metadaten konnten nicht vollständig übernommen werden.\n\n{details}",
        "saved": "Gespeichert.",
        "analysis_complete": "Analyse abgeschlossen. {images} analysiert.\nBericht: {report}",
        "favorites_complete": "Favoriten-Ausgabe abgeschlossen. {images} ausgegeben.",
        "batch_complete": "Stapelverarbeitung abgeschlossen. {images} ausgegeben.",
        "nonfavorites_skipped": "{images} nicht ausgegeben.",
        "processing_cancelled": "Verarbeitung abgebrochen.",
        "processing_failed": "Verarbeitung fehlgeschlagen:\n\n{text}",
        "close_busy": "Eine Verarbeitung läuft noch. Wirklich beenden?",
        "help_title": "StereoFine – Bedienhilfe",
        "help_heading": "Bedienhilfe",
        "help_text": HELP_TEXT_DE,
        "status_ready": "Bereit",
        "status_analysis": "Analyse",
        "status_deviation_open": "Deviation offen",
        "status_calculating": "Berechne …",
        "status_not_analyzed": "Nicht analysiert",
        "status_active": "aktiv",
        "status_alignment_review": "⚠ Höhenversatz",
        "status_uncertain": "⚠ Einschätzung unsicher – bitte mit M prüfen!",
        "status_input": "Eingabe",
        "batch_analyzed": "{done}/{total} analysiert · {active} aktiv",
        "batch_finished": "{done}/{total} erledigt · {active} aktiv",
        "status_batch_preview": "Batch: {count} · Vorschau {index}/{count}",
        "loading": "Lädt…",
        "alignment_running": "Justage läuft…",
        "analysis_running": "Analyse läuft…",
        "batch_running": "Stapel läuft…",
        "batch_progress": "Stapel {index}/{total}…",
        "analysis_progress": "Analyse {index}/{total}…",
        "saving": "Speichert…",
        "completed_short": "Abgeschlossen",
        "progress_analyzed": "Analysiert",
        "progress_exported": "Exportiert",
        "unknown_error": "Unbekannter Fehler",
        "status_model": "Modell",
        "status_vertical_error": "Mittlerer Höhenfehler",
        "status_vertical_shift": "Höhenverschiebung",
        "status_rotation": "Rotation",
        "status_vergence": "Vergenz (Trapezkorrektur)",
        "status_total_deviation": "Gesamtdeviation",
        "status_near": "Nahpunkt",
        "status_far": "Fernpunkt",
        "status_floating": "Schwebendes Scheinfenster",
        "status_lr": "Links / Rechts",
        "status_tb": "Oben / Unten",
        "traffic_green": "grün",
        "traffic_orange": "orange",
        "traffic_red": "rot",
        "traffic_gray": "unsicher",
        "sidecar_new": "Einstellungen: Neu",
        "sidecar_loaded": "Einstellungen: Geladen",
        "sidecar_stale": "Einstellungen: Quelle geändert",
        "sidecar_invalid": "Einstellungen: Ungültig",
        "report_title": "Analysebericht",
        "report_created": "Erstellt",
        "report_input": "Eingabe",
        "report_width": "Deviation-Analysebreite: Max. {width} px",
        "report_file": "Datei",
        "report_traffic": "Ampel",
        "report_note": "Anmerkung",
        "report_vergence": "Vergenz",
        "yes": "ja",
        "no": "nein",
        "status_unavailable": "nicht verfügbar",
        "error": "Fehler",
        "unknown": "–",
    },
    "en": {
        "subtitle": "Align and fine-tune stereo photos",
        "language": "Language",
        "fullscreen": "Fullscreen",
        "windowed": "Windowed",
        "input": "Input",
        "single_edit": "Single image",
        "batch_processing": "Batch processing",
        "batch_pair_tooltip": "For separate L and R subfolders, choose their common parent folder.",
        "left_right": "Left/Right",
        "full_sbs_mpo": "Full-SBS/MPO",
        "analysis_only": "Analysis only · Text report",
        "favorites_only": "Export favorites only",
        "favorite_filter": "★ Show favorites only",
        "favorite_filter_empty": "No images in this folder are marked as favorites.",
        "alignment": "Alignment",
        "left": "Left",
        "right": "Right",
        "mirror": "Mirror",
        "swap_eyes": "Swap Left/Right",
        "analysis_method": "Analysis method",
        "image_output": "Image and output",
        "aspect_ratio": "Aspect ratio",
        "color_match": "Symmetric color matching",
        "detail_loading": "Preparing 100% view …",
        "tiff_tooltip": "Saves the SBS image as a losslessly compressed TIFF. The input bit depth is retained automatically at 8 or 16 bits per channel.",
        "state_save_warning": "⚠ Settings could not be saved!\nPlease check write permissions.",
        "state_save_failed": "The current settings could not be saved. Your changes have been retained.\n\n{text}",
        "settings_save_failed": "The preferences could not be saved. You can continue working in this session.\n\n{text}",
        "close_unsaved": "The image adjustments could not be saved. Discard the changes and close StereoFine?\n\n{text}",
        "deviation_filename": "Deviation in filename",
        "gray_anaglyph": "Grayscale anaglyphs",
        "save_anaglyph": "Save anaglyphs",
        "custom_sbs_suffix": "Custom SBS suffix",
        "invalid_sbs_suffix": "The SBS filename suffix must contain at most 80 characters and no characters forbidden in filenames. It must not end in a dot or space.",
        "save_cross": "Save cross-view",
        "preview_cross": "Cross-view",
        "output": "Output",
        "use_input_subfolder": "Use subfolder in input folder",
        "custom_output_folder": "Custom output folder",
        "choose": "Choose",
        "preview": "Preview",
        "preview_color": "Color",
        "preview_gray": "Grayscale",
        "grid": "Grid",
        "grid_off": "Off",
        "grid_white": "White",
        "grid_black": "Black",
        "grid_spacing": "Grid spacing",
        "grid_hint": "G cycles color and spacing · Shift+G off",
        "settings_none": "Settings: –",
        "previous": "◀ Previous",
        "next": "Next ▶",
        "start_single": "Start alignment",
        "start_analysis": "Analyze folder",
        "start_favorites": "Export favorites",
        "start_batch": "Align all",
        "cancel": "Cancel",
        "cancelling": "Cancelling…",
        "save": "Save",
        "help_footer": "F1 · Controls",
        "look_apply": "Apply LUT",
        "look_strength": "Strength: {value} %",
        "exposure": "Exposure",
        "exposure_tooltip": "Adjust exposure for both views from −2 to +2 EV.",
        "look_notice": "LUT: {name} · {value} %",
        "look_notice_off": "LUT off",
        "geometry_notice": "Horizon {roll}° · Perspective {perspective}",
        "geometry_apply_hint": "Enter applies",
        "geometry_discard_hint": "Esc or H discards",
        "look_group_film": "Color Film & Camera Looks",
        "look_group_monochrome": "Monochrome & Toning",
        "look_group_cinema": "Cinema Looks",
        "look_group_night": "Night & Effects",
        "look_group_retro": "Retro & Lab",
        "look_group_mood": "Light & Mood",
        "look_import": "Import LUT (.cube, .png)",
        "look_load_failed": "The LUT could not be loaded:\n\n{text}",
        "program_defaults": "Restore defaults",
        "show_deviation_points": "Show near/far points",
        "deviation_meter": "Disparity meter",
        "measure_choose_start": "Choose start point",
        "measure_choose_end": "Choose end point",
        "view_zoom": "View: {value} %",
        "view_fitted": "View: Fitted",
        "output_folder_dialog": "Choose custom output folder",
        "single_pair_dialog": "Choose left or right image",
        "single_stereo_dialog": "Choose Full-SBS/MPO file",
        "batch_pair_dialog": "Choose Left/Right image folder",
        "batch_stereo_dialog": "Choose Full-SBS/MPO image folder",
        "no_pair_files": "No supported Left/Right image pairs were found in the selected folder.",
        "no_stereo_files": "No supported Full-SBS/MPO files were found in the selected folder.",
        "select_output_folder": "Please choose an output folder.",
        "internal_preview_error": "Internal error: Analysis returned no preview image.",
        "preview_error": "Preview error:\n{text}",
        "start_image_error": "Start image could not be loaded:\n{text}",
        "processing_failed_count": "Processing finished, but {count} errors occurred.\n\n{details}",
        "metadata_warnings": "Image export completed, but metadata could not be copied completely.\n\n{details}",
        "saved": "Saved.",
        "analysis_complete": "Analysis complete. {images} analyzed.\nReport: {report}",
        "favorites_complete": "Favorite export complete. {images} exported.",
        "batch_complete": "Batch processing complete. {images} exported.",
        "nonfavorites_skipped": "{images} not exported.",
        "processing_cancelled": "Processing cancelled.",
        "processing_failed": "Processing failed:\n\n{text}",
        "close_busy": "Processing is still running. Quit anyway?",
        "help_title": "StereoFine – Controls",
        "help_heading": "Controls",
        "help_text": HELP_TEXT_EN,
        "status_ready": "Ready",
        "status_analysis": "Analysis",
        "status_deviation_open": "Deviation pending",
        "status_calculating": "Calculating …",
        "status_not_analyzed": "Not analyzed",
        "status_active": "active",
        "status_alignment_review": "⚠ Vertical mismatch",
        "status_uncertain": "⚠ Estimate uncertain – please check with M!",
        "status_input": "Input",
        "batch_analyzed": "{done}/{total} analyzed · {active} active",
        "batch_finished": "{done}/{total} done · {active} active",
        "status_batch_preview": "Batch: {count} · Preview {index}/{count}",
        "loading": "Loading…",
        "alignment_running": "Alignment running…",
        "analysis_running": "Analysis running…",
        "batch_running": "Batch running…",
        "batch_progress": "Batch {index}/{total}…",
        "analysis_progress": "Analysis {index}/{total}…",
        "saving": "Saving…",
        "progress_analyzed": "Analyzed",
        "progress_exported": "Exported",
        "unknown_error": "Unknown error",
        "status_model": "Model",
        "status_vertical_error": "Mean vertical error",
        "status_vertical_shift": "Vertical shift",
        "status_rotation": "Rotation",
        "status_vergence": "Vergence (trapezoid correction)",
        "status_total_deviation": "Total deviation",
        "status_near": "Near point",
        "status_far": "Far point",
        "status_floating": "Floating Window",
        "status_lr": "Left / Right",
        "status_tb": "Top / Bottom",
        "traffic_green": "green",
        "traffic_orange": "orange",
        "traffic_red": "red",
        "traffic_gray": "uncertain",
        "sidecar_new": "Settings: New",
        "sidecar_loaded": "Settings: Loaded",
        "sidecar_stale": "Settings: Source changed",
        "sidecar_invalid": "Settings: Invalid",
        "report_title": "Analysis report",
        "report_created": "Created",
        "report_input": "Input",
        "report_width": "Deviation analysis width: Max. {width} px",
        "report_file": "File",
        "report_traffic": "Traffic light",
        "report_note": "Note",
        "report_vergence": "Vergence",
        "yes": "yes",
        "no": "no",
        "status_unavailable": "unavailable",
        "error": "Error",
        "unknown": "–",
    },
}

# Internal core messages stay independent from the GUI language.  Translate only
# at presentation boundaries so algorithms, sidecars and tests remain canonical.
DIAGNOSTIC_TRANSLATIONS: dict[str, dict[str, str]] = {
    "de": {
        "nearer_surface_unresolved": "mögliche nähere Fläche nicht eindeutig zuordenbar",
        "near_control_unconfirmed": "zusätzliche Nahpunktkontrolle nicht bestätigt",
        "low_valid_area": "zu wenig gültige Disparitätsfläche",
        "low_edge_cluster_missing": "niedriger Disparitätsrand nicht als Cluster sichtbar – Perzentilwert verwendet",
        "high_edge_cluster_missing": "hoher Disparitätsrand nicht als Cluster sichtbar – Perzentilwert verwendet",
        "disparity_range_unreliable": "Disparitätsspanne zu klein oder nicht belastbar",
        "outer_range_wider": "Grenzbereich P0,5/P99,5 deutlich größer als P1/P99",
        "inner_range_narrower": "innerer Bereich P2/P98 deutlich kleiner als P1/P99",
        "low_valid_area_warning": "geringe gültige Disparitätsfläche",
    },
    "en": {
        "nearer_surface_unresolved": "possible closer surface has ambiguous matches",
        "near_control_unconfirmed": "additional near-point check unconfirmed",
        "low_valid_area": "too little valid disparity area",
        "low_edge_cluster_missing": "low disparity edge not visible as a cluster – percentile used",
        "high_edge_cluster_missing": "high disparity edge not visible as a cluster – percentile used",
        "disparity_range_unreliable": "disparity range too small or unreliable",
        "outer_range_wider": "outer P0.5/P99.5 range clearly larger than P1/P99",
        "inner_range_narrower": "inner P2/P98 range clearly smaller than P1/P99",
        "low_valid_area_warning": "low valid disparity area",
        # Legacy localized presentation strings accepted when older sidecars are read.
        "zu wenig gültige Disparitätsfläche": "too little valid disparity area",
        "niedriger Disparitätsrand nicht als Cluster sichtbar – Perzentilwert verwendet": "low disparity edge not visible as a cluster – percentile used",
        "hoher Disparitätsrand nicht als Cluster sichtbar – Perzentilwert verwendet": "high disparity edge not visible as a cluster – percentile used",
        "Disparitätsspanne zu klein oder nicht belastbar": "disparity range too small or unreliable",
        "Grenzbereich P0,5/P99,5 deutlich größer als P1/P99": "outer P0.5/P99.5 range clearly larger than P1/P99",
        "innerer Bereich P2/P98 deutlich kleiner als P1/P99": "inner P2/P98 range clearly smaller than P1/P99",
        "geringe gültige Disparitätsfläche": "low valid disparity area",
        "Ausschnitt geändert.": "Crop changed.",
        "Ausschnitt verschoben.": "Crop moved.",
        "Seitenverhältnis geändert.": "Aspect ratio changed.",
        "Vertikale Feinjustage geändert.": "Vertical fine adjustment changed.",
        "Eingabeausrichtung geändert.": "Input orientation changed.",
        "Nach Eingabeänderung neu analysieren.": "Re-analyze after changing the input.",
        "Nahpunkt nicht belastbar verfügbar.": "Near point is not reliably available.",
        "Zu wenig belastbare Disparitätsdaten.": "Too little reliable disparity data.",
        "Nah-/Fernpunkt unsicher – manuelle Kontrolle empfohlen.": "Near/far point uncertain – manual check recommended.",
        "Deviation im grünen Bereich.": "Deviation within the green range.",
        "Deviation erhöht – Kontrolle empfohlen.": "Deviation elevated – check recommended.",
        "Deviation zu hoch – Korrektur/Scheinfenster prüfen.": "Deviation too high – check correction/window placement.",
    },
}

CORE_MESSAGE_TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "Zu wenige Inlier für LMS-Affine-Schätzung.": "Too few inliers for LMS affine estimation.",
        "LMS-Schätzung ist geometrisch unplausibel; automatische Korrektur abgebrochen.": "LMS estimate is geometrically implausible; automatic correction aborted.",
        "Zu wenige gültige Punkte für Trapez-Least-Squares-Fit.": "Too few valid points for the trapezoid least-squares fit.",
        "OpenCV ist nicht installiert oder konnte nicht geladen werden.": "OpenCV is not installed or could not be loaded.",
        "SIFT ist in dieser OpenCV-Version nicht verfügbar.": "SIFT is not available in this OpenCV version.",
        "Zu wenige Merkmale für eine zuverlässige Analyse gefunden.": "Too few features found for a reliable analysis.",
        "Zu wenige stabile Übereinstimmungen nach dem Matching gefunden.": "Too few stable matches found after feature matching.",
        "y-RANSAC konnte keine stabile Inlier-Gruppe bestimmen.": "y-RANSAC could not determine a stable inlier group.",
        "Zu wenige Inlier für eine stabile Analyse gefunden (y-RANSAC).": "Too few inliers found for a stable analysis (y-RANSAC).",
        "Anaglyphen-Eingaben müssen uint8-RGB-Bilder sein.": "Anaglyph inputs must be uint8 RGB images.",
        "block_rows muss mindestens 1 sein.": "block_rows must be at least 1.",
        "Für Bildausgabe ist ein Ausgabeordner erforderlich.": "An output folder is required for image export.",
        "Interner Fehler: Masterbild für Ausgabe nicht verfügbar.": "Internal error: Master image is not available for export.",
        "max_samples muss mindestens 1 sein.": "max_samples must be at least 1.",
        "Mindestens ein Perzentil wird benötigt.": "At least one percentile is required.",
        "Perzentile müssen strikt steigend zwischen 0 und 100 liegen.": "Percentiles must be strictly increasing between 0 and 100.",
        "Farbangleich-Stärke muss zwischen 0 und 1 liegen.": "Color-matching strength must be between 0 and 1.",
        "Kein vollständiges Bildpaar.": "No complete stereo pair.",
        "Analysebild zu klein.": "Analysis image is too small.",
        "Zu wenig belastbare Disparitätsdaten.": "Too little reliable disparity data.",
        "Nahpunkt nicht belastbar verfügbar.": "Near point is not reliably available.",
        "Die Halbbilder besitzen keinen gemeinsamen gültigen Bildbereich.": "The views have no common valid image area.",
        "Full-SBS-Datei ist zu schmal.": "Full-SBS file is too narrow.",
        "Full-SBS-Datei enthält keine zwei gültigen Halbbilder.": "Full-SBS file does not contain two valid views.",
        "MPO-Datei enthält kein zweites Halbbild.": "MPO file does not contain a second view.",
        "Stereo-HEIF über Full-SBS/MPO/HEIF öffnen; es ist kein einzelnes Halbbild.": "Open stereo HEIF through Full-SBS/MPO; it is not a single view.",
        "Animierte Bilder werden nicht als Stereofoto unterstützt.": "Animated images are not supported as stereo photos.",
        "Keine gültige Metadatenquelle.": "No valid metadata source.",
        "Zieldatei existiert nicht.": "Target file does not exist.",
        "ExifTool nicht gefunden.": "ExifTool not found.",
        "ExifTool meldete einen Fehler.": "ExifTool reported an error.",
        "Kein passendes Links/Rechts-Bildpaar gefunden. Erwartet werden l/r-Unterordner oder Dateien mit _l/_r im selben Ordner.": "No matching Left/Right image pair found. Expected: l/r subfolders or files using _l/_r in the same folder.",
        "Quelldatei stimmt nicht mit Sidecar überein.": "Source file does not match the sidecar.",
        "Die Quelldatei wurde seit dem Laden verändert. Bitte das Bild erneut öffnen, bevor es gespeichert wird.": "The source file has changed since it was loaded. Please reopen the image before saving it.",
        "Kein vollständiges Bildpaar für Deviation-Analyse.": "No complete stereo pair for deviation analysis.",
        "Unbekanntes Sidecar-Schema.": "Unknown sidecar schema.",
    }
}

CORE_PREFIX_TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "Gleicher Dateistamm – bitte Quelldateien eindeutig umbenennen: ": "Duplicate filename stem – please give the source files unique names: ",
        "Mehrere Quellen verwenden denselben Ergebnisnamen. Bitte Quelldateien eindeutig umbenennen: ": "Multiple sources use the same output name. Please give the source files unique names: ",
        "Die Einstellungsdatei gehört zu anderen Quelldateien. Bitte Quelldateien eindeutig umbenennen: ": "The settings file belongs to different source files. Please give the source files unique names: ",
        "Die Ausgabe würde eine Eingabedatei ersetzen. Bitte einen getrennten Ausgabeordner wählen: ": "The output would replace an input file. Please choose a separate output folder: ",
        "Verschiedene Bilder würden dieselbe Ausgabedatei erzeugen. Bitte Dateinamen oder Ausgabeziel ändern: ": "Different images would produce the same output file. Please change their filenames or output destination: ",
        "Trapez-Fit nicht stabil genug: ": "Trapezoid fit not stable enough: ",
        "Unbekanntes Analyseverfahren: ": "Unknown analysis method: ",
        "Linkes und rechtes Bild müssen gleich groß sein: ": "Left and right images must have the same size: ",
        "RGB-Bild mit Form HxWx3 erwartet, erhalten: ": "Expected an HxWx3 RGB image, received: ",
        "Nicht unterstützte Bittiefe für Farbangleich: ": "Unsupported bit depth for color matching: ",
        "Halbbilder haben unterschiedliche Größen: ": "Views have different sizes: ",
        "RGB-Bild HxWx3 erwartet, erhalten: ": "Expected an HxWx3 RGB image, received: ",
        "Halbbilder haben unterschiedliche Datentypen: ": "Views have different data types: ",
        "Ungültige Farbangleich-Parameter: ": "Invalid color-matching parameters: ",
        "Unbekannte Farbangleich-Methode: ": "Unknown color-matching method: ",
        "OpenCV nicht verfügbar: ": "OpenCV unavailable: ",
        "Nicht unterstützte Ausgabebittiefe: ": "Unsupported output bit depth: ",
        "Ausgabedatei wurde nicht korrekt geschrieben: ": "Output file was not written correctly: ",
        "Unbekannter Ausgabemodus: ": "Unknown output mode: ",
        "Bild konnte nicht gelesen werden: ": "Image could not be read: ",
        "Unerwartete Bildform: ": "Unexpected image shape: ",
        "Unerwartete Kanalzahl: ": "Unexpected channel count: ",
        "Nicht unterstützte oder beschädigte Bilddatei: ": "Unsupported or damaged image file: ",
        "Nicht unterstütztes Bildformat: ": "Unsupported image format: ",
        "Nicht unterstützte Bittiefe: ": "Unsupported bit depth: ",
        "MPO-Datei konnte nicht geladen werden: ": "MPO file could not be loaded: ",
        "HEIF-Datei konnte nicht geladen werden: ": "HEIF file could not be loaded: ",
        "Metadaten SBS: ": "SBS metadata: ",
        "Metadaten Anaglyphe: ": "Anaglyph metadata: ",
        "Neu berechnen: ": "Recompute: ",
        "Unbekannte Stereoquelle: ": "Unknown stereo source: ",
        "Ungültige Ordnerausrichtung: ": "Invalid folder orientation: ",
    }
}


@dataclass(frozen=True)
class Translator:
    language: Language = "de"

    def t(self, key: str, **values: object) -> str:
        language = self.language if self.language in TEXTS else "de"
        template = TEXTS[language].get(key, TEXTS["de"].get(key, key))
        return template.format(**values) if values else template

    def image_count(self, count: int) -> str:
        if self.language == "en":
            return f"{count} image" if count == 1 else f"{count} images"
        return f"{count} Bild" if count == 1 else f"{count} Bilder"

    def nonfavorite_count(self, count: int) -> str:
        if self.language == "en":
            return f"{count} non-favorite image" if count == 1 else f"{count} non-favorite images"
        return f"{count} nicht favorisiertes Bild" if count == 1 else f"{count} nicht favorisierte Bilder"

    def diagnostic(self, text: str) -> str:
        if not text:
            return text
        return DIAGNOSTIC_TRANSLATIONS.get(self.language, {}).get(text, text)

    def message(self, text: str) -> str:
        """Translate a user-facing core message without localizing core state."""
        if not text:
            return text
        if "; " in text:
            return "; ".join(self.message(part) for part in text.split("; "))
        diagnostics = DIAGNOSTIC_TRANSLATIONS.get(self.language, {})
        if text in diagnostics:
            return diagnostics[text]
        if self.language == "de":
            return text
        exact = CORE_MESSAGE_TRANSLATIONS.get(self.language, {})
        if text in exact:
            return exact[text]
        for prefix, translated_prefix in CORE_PREFIX_TRANSLATIONS.get(self.language, {}).items():
            if text.startswith(prefix):
                remainder = text[len(prefix):]
                return translated_prefix + self.message(remainder)
        return text


def language_label(code: str) -> str:
    return {"de": "Deutsch", "en": "English"}.get(code, "Deutsch")


def language_code(label: str) -> str:
    return {"Deutsch": "de", "English": "en"}.get(label, "de")


def format_exposure(value: float, language: str) -> str:
    formatted = f'{value:+.2f}' if value else '0'
    return formatted.replace('.', ',') if language == 'de' else formatted


def aspect_label(code: str, language: str) -> str:
    code = {"Maximal": "maximum", "Maximum": "maximum", "Original": "original"}.get(code, code)
    if code == "maximum":
        return "Maximal" if language == "de" else "Maximum"
    if code == "original":
        return "Original"
    return code


def aspect_code(label: str) -> str:
    return {"Maximal": "maximum", "Maximum": "maximum", "Original": "original"}.get(label, label)


def orientation_label(code: str, language: str) -> str:
    code = {
        "0°": "0", "180°": "180", "90° rechts": "90_cw", "90° links": "90_ccw",
        "90° right": "90_cw", "90° left": "90_ccw",
    }.get(code, code)
    labels = {
        "de": {"0": "0°", "180": "180°", "90_cw": "90° rechts", "90_ccw": "90° links"},
        "en": {"0": "0°", "180": "180°", "90_cw": "90° right", "90_ccw": "90° left"},
    }
    return labels.get(language, labels["de"]).get(code, code)


def orientation_code(label: str) -> str:
    return {
        "0°": "0", "180°": "180",
        "90° rechts": "90_cw", "90° links": "90_ccw",
        "90° right": "90_cw", "90° left": "90_ccw",
    }.get(label, label)


def grid_spacing_label(code: str, language: str) -> str:
    if language == "en":
        return {
            "25 Promille": "25 ‰",
            "50 Promille": "50 ‰",
            "100 Promille": "100 ‰",
            "Drittel-Raster": "Rule of thirds",
        }.get(code, code)
    return code


def grid_spacing_code(label: str) -> str:
    return {
        "25 ‰": "25 Promille",
        "50 ‰": "50 Promille",
        "100 ‰": "100 Promille",
        "Rule of thirds": "Drittel-Raster",
    }.get(label, label)



TEXTS['de'].update({
    'look_tooltip': 'Mit LUTs lassen sich Filmsimulationen und Filmlooks anwenden. Sie verändern Farben, Helligkeit und Kontrast. Halte C und blättere mit ←/→ durch die Looks. Mit X wechselst du zur Farbkontrolle in den Kreuzblick und zurück.',
    'folder_apply': 'Für Ordner übernehmen…',
    'folder_commit': 'Übernehmen',
    'folder_count': '{count} erkannte Stereobilder',
    'folder_on': 'Ein', 'folder_off': 'Aus',
    'folder_scope': 'Markierte Werte ersetzen die entsprechenden Einstellungen im Ordner.',
    'series_input_tooltip': 'Speichert die aktuelle Ausrichtung als Vorgabe für Bilder in diesem Ordner ohne eigene Ausrichtung.',
    'folder_apply_tooltip': 'Überträgt ausgewählte Einstellungen des aktuellen Bilds auf die Bilder im Ordner.',
    'folder_progress': 'Einstellungen übernehmen: {index} von {total} Bildern',
    'folder_done': 'Ordner: {updated} geändert · {unchanged} unverändert · {failed} Fehler',
    'folder_cancelled': 'Abgebrochen.',
    'folder_error_log': 'Fehlerdetails: logs/stereofine.log',
    'folder_no_images': 'Keine passenden Stereobilder im aktuellen Ordner gefunden.',
    'save_series_input': 'Als Ordnerausrichtung speichern',
    'series_input_saved': 'Ordnerausrichtung gespeichert.',
})
TEXTS['en'].update({
    'look_tooltip': 'LUTs apply film simulations and film looks. They change colour, brightness and contrast. Hold C and press ←/→ to browse looks. Press X to switch to cross-view to judge colours and press it again to return.',
    'folder_apply': 'Apply to folder…',
    'folder_commit': 'Apply',
    'folder_count': '{count} recognised stereo images',
    'folder_on': 'On', 'folder_off': 'Off',
    'folder_scope': 'Checked values replace the corresponding settings in the folder.',
    'series_input_tooltip': 'Save the current orientation as the default for images in this folder without their own orientation.',
    'folder_apply_tooltip': 'Copy selected settings from the current image to the images in this folder.',
    'folder_progress': 'Applying settings: {index} of {total} images',
    'folder_done': 'Folder: {updated} updated · {unchanged} unchanged · {failed} errors',
    'folder_cancelled': 'Cancelled.',
    'folder_error_log': 'Error details: logs/stereofine.log',
    'folder_no_images': 'No matching stereo images found in the current folder.',
    'save_series_input': 'Save as folder orientation',
    'series_input_saved': 'Folder orientation saved.',
})
