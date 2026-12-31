"""Classify probe records before replaying safe targets in an ordinary ZIP."""


def menu_plan(app, source, check_actions, check_menu_targets):
    raw = source["menus"]
    if not raw or not isinstance(raw, list):
        raise ValueError("missing menu observations")
    probe = source["probe"]
    fields = probe["fields"]
    if all(isinstance(item, dict) for item in raw):
        # This validates the probe, not the independently launched application.
        check_actions(app, source)
        fields = fields + probe.get("covered_fields", [])
        if len(fields) != len(raw) or len({field[0] for field in fields}) != len(fields):
            raise ValueError("selector inventory mismatch")
        for i, (field, item) in enumerate(zip(fields, raw)):
            if type(item["index"]) is not int or item["index"] != i or item["path"] != field[0]:
                raise ValueError("wrong field order")
    elif all(isinstance(item, list) and len(item) == 3 for item in raw):
        # Historical records give only a position. Do not infer widget state.
        check_menu_targets(source)
        return [(i, fields[i], None, _defer(app, probe, i, fields[i])) for i, _, _ in raw]
    else:
        raise ValueError("inconsistent menu evidence")
    result = []
    for i, (field, item) in enumerate(zip(fields, raw)):
        state = item.get("enabled", True)
        if type(state) is not bool or bool(item["popup"]) != state:
            raise ValueError("invalid menu state")
        why = _defer(app, probe, i, field)
        x, y, w, h = field[-1]
        if w <= 0 or h <= 0:
            raise ValueError("invalid dimensions")
        if not why and list(item["bounds"]) != [x, y, x+w, y+h]:
            raise ValueError("unexpected displacement of a fixed selector")
        result.append((i, field, state, why))
    return result


def _defer(app, probe, index, field):
    if "ctkscrollableframe" in field[0].lower():
        return "scrollable sidebar"
    if app == "TransCora":
        if index == 7:
            return "requires a frame-rate mode change"
        if "settings_scroll" in probe and 2 <= index <= 8:
            return "scrollable settings"
    return None


def popup_status(region, visible, work, enabled):
    """Require a stable menu at this field, not a tooltip or unrelated dialog."""
    if enabled is False:
        return not visible
    if len(visible) != 1:
        return False
    kind, (x, y, width, height) = visible[0]
    left, top, right, bottom = region
    return (kind in ("#32768", "TkTopLevel") and width > 10 and height > 10
            and work[0] <= x < x+width <= work[2]
            and work[1] <= y < y+height <= work[3]
            and x < right and left < x+width
            and y <= bottom + 12 and top <= y+height + 12)
