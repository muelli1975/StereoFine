from __future__ import annotations

from .titlebar import restyle_tk_titlebar as restore_dark_titlebar

# Shared Stereo-Tool design standard, August 2026.
APP_BG = "#111111"
SECONDARY_BG = "#181818"
PANEL_BG = "#202020"
HOVER_BG = "#282828"
BORDER = "#333333"
TEXT_PRIMARY = "#f2f2f2"
TEXT_SECONDARY = "#b8b8b8"
TEXT_DISABLED = "#727272"
GOLD_DARK = "#9c7c38"
GOLD_LIGHT = "#c6a95e"
PREVIEW_BG = "#000000"

PANEL_RADIUS = 0
CONTROL_RADIUS = 0

FONT_FAMILY = "Segoe UI"


def preview_border_px(displayed_image_width: int) -> int:
    """Shared preview-border rule from the Stereo-Tool design standard."""
    width = max(0, int(displayed_image_width))
    return max(16, round(width * 0.030) + 2)


def preview_size(image_size, viewport):
    """Fit in physical display pixels, reserving the complete black surround."""
    iw, ih = image_size
    w, h = (max(1, int(n)) for n in viewport)
    # A monotone search avoids rounding oscillations around the 3% boundary.
    low, high = 0., min(w/iw, h/ih)
    for _ in range(40):
        factor = (low + high)/2
        size = (max(1, round(iw*factor)), max(1, round(ih*factor)))
        border = preview_border_px(size[0])
        if size[0] + 2*border <= w and size[1] + 2*border <= h:
            low = factor
        else:
            high = factor
    size = (max(1, round(iw*low)), max(1, round(ih*low)))
    border = preview_border_px(size[0])
    return size, border


TRAFFIC_GREEN = "#3fa34d"
TRAFFIC_ORANGE = "#d89000"
TRAFFIC_RED = "#d24a43"
TRAFFIC_GRAY = "#727272"
