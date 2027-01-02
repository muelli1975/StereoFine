"""Validate competing corrections on separately detected, spatially distributed matches."""
from __future__ import annotations

import numpy as np

from .alignment import _assess_spatial_holdout, _grid_zone_indices, resize_pair_for_analysis
from .alignment_refinement import corrected_point_residuals, patch_correlations


def validation_points(left, right, geometry, create_detector, norm):
    import cv2

    # This scale controls filter selection, not dense disparity. Increasing it
    # to 1500 changed the spatial vote and worsened native edge residuals on
    # a real pair. Keep it independent of the disparity analysis width.
    a, b, scale = resize_pair_for_analysis(left, right, 1200)
    mask = None
    if geometry is not None and geometry.active:
        from .manual_geometry import prepare_geometry_analysis
        a, b, mask = prepare_geometry_analysis(a, b, geometry)
    # Reuse the exact detector choice and descriptor norm from the main fit.
    detector = create_detector()
    ka, da = detector.detectAndCompute(a, mask)
    kb, db = detector.detectAndCompute(b, mask)
    empty = np.empty((0, 2), dtype=float)
    if da is None or db is None or min(len(da), len(db)) < 2:
        return empty, empty, a.shape, scale
    matcher = cv2.BFMatcher(norm)

    def reliable_matches(source, target):
        pairs = matcher.knnMatch(source, target, k=2)
        return {m.queryIdx: m.trainIdx for pair in pairs if len(pair) == 2
                for m, n in [pair] if m.distance < .75 * n.distance}

    forward = reliable_matches(da, db)
    reverse = reliable_matches(db, da)
    pairs = [(ka[i].pt, kb[j].pt) for i, j in forward.items() if reverse.get(j) == i]
    if not pairs:
        return empty, empty, a.shape, scale
    p, q = np.asarray(pairs, dtype=float).transpose(1, 0, 2)
    scores = patch_correlations(a, b, p, q)
    keep = np.flatnonzero(scores >= .90)
    keep = keep[np.argsort(-scores[keep], kind="stable")]
    cells = np.floor(((p[keep] + q[keep]) / 2) / 12)
    _, first = np.unique(cells, axis=0, return_index=True)
    return p[keep[first]], q[keep[first]], a.shape, scale


def _summary(errors):
    if not len(errors):
        return {}
    median, p90, p95 = np.percentile(errors, [50, 90, 95])
    return dict(mean_abs=float(np.minimum(errors, p95).mean()), median_abs=float(median),
                p90_abs=float(p90), p95_abs=float(p95), max_abs=float(errors.max()))


def _regions(errors, zones, grid):
    return {"zones": [dict(label=str(i), count=int(np.sum(zones == i)),
                           **_summary(errors[zones == i])) for i in range(grid * grid)]}


def _confirmed(points, before, after, shape, scale, warned):
    base, candidate = _summary(before), _summary(after)
    if not base:
        return False
    for grid in (3, 5):
        zones = _grid_zone_indices(points, shape, grid)
        if grid == 3:
            for i in warned:
                local = zones == i
                if local.sum() < 6:
                    return False
                old, new = np.median(before[local]), np.median(after[local])
                if new > 1.5 or new >= old:
                    return False
        gate = _assess_spatial_holdout(base, candidate, _regions(before, zones, grid),
                                       _regions(after, zones, grid), scale,
                                       region_quality_floor_analysis=(.5, 1.5))
        if not gate["accepted"]:
            return False
    h, w = shape[:2]
    x, y = points.T
    for x0, y0, size in ((0, 0, .2), (.8, 0, .2), (0, .8, .2), (.8, .8, .2), (.9, .9, .1)):
        local = (x >= x0*w) & (x < (x0+size)*w) & (y >= y0*h) & (y < (y0+size)*h)
        if local.sum() >= 6:
            old, new = _summary(before[local]), _summary(after[local])
            for key, floor in (("mean_abs", .5), ("p90_abs", 1.5)):
                if new[key] > max(old[key] + max(.1/scale, .1*old[key]), floor/scale):
                    return False
    return True


def native_validation_points(left, right, geometry, points):
    """Remeasure existing control matches; never fit a correction here."""
    import cv2
    from .native_subpixel import map_pixel_centers, refine_native_correspondences

    p, q, shape, _ = points
    if left.shape[:2] != right.shape[:2]:
        return p[:0], q[:0], shape, 1.
    a, b, scale = resize_pair_for_analysis(left, right, left.shape[1])
    p, q = (map_pixel_centers(v, shape, a.shape) for v in (p, q))
    if geometry is not None and geometry.active:
        from .manual_geometry import prepare_geometry_analysis
        a, b, mask = prepare_geometry_analysis(a, b, geometry)
        # Keep the tracking windows and their pyramid support off synthetic borders.
        mask = cv2.erode(mask, np.ones((49, 49), dtype=np.uint8))
        lp, rp = np.rint(p).astype(int), np.rint(q).astype(int)
        inside = (mask[lp[:, 1], lp[:, 0]] != 0) & (mask[rp[:, 1], rp[:, 0]] != 0)
        p, q = p[inside], q[inside]
    q, keep, _ = refine_native_correspondences(a, b, p, q)
    return p[keep], q[keep], a.shape, scale


def _check_points(baseline, candidate, points, *, check_edge):
    p, q, shape, scale = points
    mid = (p + q) / 2
    fold = np.floor(mid / 64).astype(np.int64).sum(axis=1) % 2
    errors = [np.abs(corrected_point_residuals(r["correction"], p, q, shape, scale)) / scale
              for r in (baseline, candidate)]
    if not all(np.isfinite(values).all() for values in errors):
        return False, False
    warned = baseline["review_zones"] if baseline["alignment_needs_review"] else ()
    accepted = True
    edge_gain = check_edge
    h, w = shape[:2]
    x, y = mid.T
    edge = (x < .2*w) | (x >= .8*w) | (y < .2*h) | (y >= .8*h)
    for i in (0, 1):
        keep = fold == i
        before, after = (values[keep] for values in errors)
        accepted &= _confirmed(mid[keep], before, after, shape, scale, warned)
        if edge_gain:
            local = edge[keep]
            # Require a populated rim and a gain above localisation noise.
            if local.sum() < 24:
                edge_gain = False
            else:
                old, new = (np.percentile(values[local], 95) for values in (before, after))
                edge_gain = old - new >= max(.1 / scale, .15 * old)
    return accepted, edge_gain


def improves_alignment(baseline, candidate, probe, native_probe=None):
    if candidate["alignment_needs_review"]:
        return False
    points = probe()
    if not len(points[0]):
        return False
    accepted, edge_gain = _check_points(baseline, candidate, points, check_edge=native_probe is not None)
    if accepted or not edge_gain:
        return accepted
    # A coarse edge gain can request a more precise measurement but cannot
    # override a regional veto. Require both the gain and the full set of
    # spatial checks on the independently remeasured original-image patches.
    import cv2
    try:
        native = native_probe(points)
    except (cv2.error, MemoryError):
        return False
    if not len(native[0]):
        return False
    accepted, edge_gain = _check_points(baseline, candidate, native, check_edge=True)
    return accepted and edge_gain
