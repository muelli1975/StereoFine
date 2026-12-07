# StereoFine 1.5 development checklist

## Browsing and near/far markers

- [ ] Measure time from the navigation keypress to the visible preview in 1.3 and 1.4 using the same series. Include rapid forward browsing, reversing direction, and large stereo pairs. Record the median and 95th percentile and identify when decoding or preview rendering repeats. Use the results to guide changes to preloading.
- [ ] Reuse current near/far marker coordinates when showing the overlay. Keep a pending or running measurement for the same source and crop when visibility changes. When older sidecars lack current marker evidence, save the refreshed evidence in the existing sidecar once available. A current result with zero confirmed markers also counts as complete.
- [ ] Accept an already completed measurement for the outgoing image before switching away if its source and crop still match. Verify that returning to the image reuses the saved result and that a queued result for a different crop cannot overwrite current data.
- [ ] Preserve valid near/far values if a refresh requested only for marker positions fails. When the measured crop has changed, continue to require a valid measurement for that crop.
- [ ] Simplify the legacy path for a missing reference crop width. Recover the width from the geometry already available while preparing the normal preview, using the saved measurement offsets. Check that the exact width and displayed near/far values match the current reconstruction for older sidecars. Keep the marker version check because older coordinates were selected under different confirmation rules.

## Measurement quality

- [ ] Validate the revised disparity review rules, including quiet handling of weak contrast by itself and a clear warning when the evidence suggests a materially unreliable result.
- [ ] Compare RootSIFT and XFeat against the current SIFT/AKAZE alignment on controlled pairs and real stereo photographs. Measure residual vertical error after rendering, especially at the edges, and CPU time. Review the results before choosing an alignment change for 1.5.
