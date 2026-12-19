# StereoFine 1.5 development checklist

## Browsing and near/far markers

- [x] Measure time from the navigation keypress to the visible preview in 1.3 and 1.4 using the same series. Include rapid forward browsing, reversing direction, and large stereo pairs. Record the median and 95th percentile and identify when decoding or preview rendering repeats. Use the results to guide changes to preloading.
- [x] Reuse current near/far marker coordinates when showing the overlay. Keep a pending or running measurement for the same source and crop when visibility changes. When older sidecars lack current marker evidence, save the refreshed evidence in the existing sidecar once available. A current result with zero confirmed markers also counts as complete.
- [x] Accept an already completed measurement for the outgoing image before switching away if its source and crop still match. Verify that returning to the image reuses the saved result and that a queued result for a different crop cannot overwrite current data.
- [x] Preserve valid near/far values if a refresh requested only for marker positions fails. When the measured crop has changed, continue to require a valid measurement for that crop.
- [x] Simplify the legacy path for a missing reference crop width. Recover the width from the geometry already available while preparing the normal preview, using the saved measurement offsets. Check that the exact width and displayed near/far values match the current reconstruction for older sidecars. Keep the marker version check because older coordinates were selected under different confirmation rules.

## Measurement quality

- [x] Validate the revised disparity review rules, including quiet handling of weak contrast by itself and a clear warning when the evidence suggests a materially unreliable result.
- [x] Compare RootSIFT and XFeat against the current SIFT/AKAZE alignment on controlled pairs and real stereo photographs. Measure residual vertical error after rendering, especially at the edges, and CPU time. Review the results before choosing an alignment change for 1.5.

## Windows test build scope

AKAZE remains the default alignment method and SIFT remains the alternative. The comparison did not justify adding RootSIFT or XFeat to the application. The controlled disparity review passed on Windows, Linux and macOS. A full before/after review of the original 150 field pairs remains outstanding.

### Browsing measurements

Local Linux/Tk test using Page Down and Page Up until the target preview reached Tk. Six distinct JPEGs per size (brightness variants of the bundled stereo photograph), saved alignment, and older sidecars without a reference width. The same sidecars were restored before each version. The route crossed the six images twice in each direction without a pause between completed switches. Each cell gives median / P95 in milliseconds over ten switches. These are development-machine measurements.

| SBS input | Direction | 1.3 | 1.4 maintenance | 1.5 test |
| --- | --- | ---: | ---: | ---: |
| 2400 × 820 | Forward | 680 / 805 | 483 / 714 | 236 / 536 |
| 2400 × 820 | Backward | 598 / 682 | 329 / 504 | 123 / 135 |
| 6314 × 2160 | Forward | 2229 / 2590 | 2061 / 2684 | 1702 / 1855 |
| 6314 × 2160 | Backward | 1782 / 1956 | 1682 / 1826 | 149 / 1717 |

On the large series, full renders fell from 24 to 13 across the measured route and initial load. Previously prepared images can be revisited quickly within the 160 MiB history budget. Large pairs that need decoding and rendering can still take over a second.
