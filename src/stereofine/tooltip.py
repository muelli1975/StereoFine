"""Hints share the same activation and dismissal rules as the other forms."""
from .ui_standard import ControlHint


def attach_tooltip(widget, text, *, enabled=lambda: True):
    return ControlHint(widget, text, enabled).hide
