"""User-facing disposition of an otherwise unchanged disparity measurement."""
from __future__ import annotations

from .config import DEVIATION_GREEN_MAX_PERMILLE, DEVIATION_ORANGE_MAX_PERMILLE


def classify_deviation(span: float) -> tuple[str, str]:
    if span <= DEVIATION_GREEN_MAX_PERMILLE:
        return "ok", "green"
    if span <= DEVIATION_ORANGE_MAX_PERMILLE:
        return "warning", "orange"
    return "bad", "red"


def _material_difference(span: float, difference: float) -> bool:
    # A sub-per-mille change alone is too small to warrant review, even
    # across a color boundary. Evidence gaps are handled independently.
    return abs(difference) >= 1.0 and (
        abs(difference) > 5.0 or classify_deviation(span + difference) != classify_deviation(span))


def needs_disparity_review(result: dict) -> bool:
    """Distinguish weak endpoint verification from contradictory evidence."""
    reasons = set(result.get("uncertain_reasons") or ())
    if not reasons:
        return result.get("status") == "uncertain"
    soft = {"far_edge_unconfirmed", "near_edge_unconfirmed", "far_edge_outside_estimate"}
    if reasons - soft or "low_valid_area_warning" in (result.get("warning_reasons") or ()):
        return True

    near = result.get("near_confirmation")
    far = result.get("far_confirmation")
    if not near or not far or near.get("unsupported_extreme") or far.get("unsupported_extreme"):
        return True
    if not near.get("confirmed") and not far.get("confirmed"):
        return True

    span = result["deviation_permille"]
    audit = result.get("range_recovery") or {}
    if not audit.get("accepted"):
        if audit.get("reason") in {"control_endpoints_disagree", "unresolved_original_far_support"}:
            return True
        verified = audit.get("verified_far_permille")
        if verified is not None:
            # Use the same significance rule in both directions. Do not
            # replace an unverified extreme with a narrower range.
            difference = result["low_edge_permille"] - verified
            if _material_difference(span, difference):
                return True
    if "far_edge_outside_estimate" in reasons:
        # The far verifier works in reflected coordinates with positive
        # disparity for a farther point. Consider only spatially supported evidence.
        supported = far.get("maximum_supported_px")
        width = result.get("analysis_width")
        if supported is None or not width:
            return True
        extension = max(0.0, result["low_edge_permille"] + supported * 1000 / width)
        if _material_difference(span, extension):
            return True

    # A wider, independently sampled dense tail can matter near a traffic
    # boundary when one endpoint is unresolved. The 1.4 span stays intact.
    outer = result.get("deviation_permille_0_5_99_5")
    if reasons & {"near_edge_unconfirmed", "far_edge_unconfirmed"} and outer is not None:
        if outer - span >= 1.0 and classify_deviation(outer) != classify_deviation(span):
            return True
    return False
