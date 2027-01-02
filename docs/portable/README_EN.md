# StereoFine 1.6

[Deutsch](README_DE.md)

Align, crop and colour-match stereo pairs. Single images and batches use the same output settings.

## Requirements and startup

Extract the entire package into a writable folder. On Windows, run `StereoFine.exe`. On macOS open the app in the extracted folder. On Linux run `./StereoFine`.

## First steps

1. Use **Left/Right** to select one image from a stereo pair, or **Full-SBS/MPO** to open a stereo file.
2. Choose **Start alignment**. StereoFine analyzes the geometry, determines near point, far point and total deviation, and frames the detected near point slightly behind the stereo window by default.
3. Check the result in the anaglyph preview and fine-tune it with the keyboard if required.
4. Choose the SBS format in **Output options**. Anaglyph and cross-eye exports are optional and independent of the preview. Choose **Apply**, then **Save**.

Choosing **Start alignment** again recalculates geometry and near-point framing, clears manual horizontal/vertical nudges, and keeps the selected crop, aspect ratio and crop position. Saving and batch processing retain saved fine adjustments.

The same processing core is available for complete folders through batch processing.

## Controls

### Automatic alignment

StereoFine uses a conservative model hierarchy:

- **AKAZE** is the fast default feature method.
- **SIFT** is available as a slower manual alternative.
- To compare two point filters, StereoFine detects features again using the selected method at up to 1,200 pixels per view. This check can change which correction is applied.
- A symmetric affine correction handles vertical shift, rotation and relative scale differences.
- A controlled **Vergence/Trapezoid correction** is accepted only when it actually performs better than the simpler model on independent validation points.
- **Y-Polish** can correct remaining vertical residuals, but is likewise used only when it provides a measurable additional benefit.

Geometry analysis uses a maximum width of 3000 px. All selected geometric corrections — affine alignment, Vergence/Trapezoid correction and Y-Polish — are composed into a single mapping. Each half-image is then resampled only once with high-quality Lanczos interpolation, avoiding cumulative interpolation loss from a chain of successive warps.

### Deviation, near point and far point

After alignment, StereoFine measures horizontal disparity using StereoSGBM in SGBM mode at up to 1,500 pixels per view. It starts with the 1st and 99th percentiles (P1/P99). For uncertain estimates it can check the near and far points separately against patches at the original resolution. A verified far point can be used even if the near point remains uncertain. Before narrowing the range, StereoFine checks the far point again at a reduced analysis width. A narrower range retains an uncertainty warning because it may miss part of the scene depth.

A question mark next to N or F identifies the uncertain point. A difference of less than 1‰ between measurements alone does not trigger a review warning, even across a color boundary. Missing reliable points or a potentially incomplete depth range still warrant review.

New automatic analyses apply the 3‰ stereo-window back reserve to the final half-image width after overlap, aspect-ratio cropping and crop zoom. Integer-pixel rounding and the independent final measurement can yield near-point values other than −3‰. Existing saved framing and manual edits are retained; Start recalculates automatic framing.

Automatic stereo-window framing is followed by a measurement of the finished selected crop. The displayed deviation and confidence refer to that crop. Earlier saved pre-framing measurements are refreshed without changing saved framing or fine adjustments. Manual alignment nudges retain the measured span and translate its endpoints; aspect, crop zoom and crop movement trigger a new measurement.

The width limits apply per view. Additional point checks compare local 17x17 brightness windows in the analysis image; native near-point recovery and conditional two-ended confirmation use 41x41 windows at original spatial resolution. These are measurement neighbourhoods, not independently warped image tiles or export crops. The measurement-window guide explains these checks and separates them from the larger-window research pilot.

The traffic light is practical guidance:

- **green:** up to 33‰ total deviation
- **orange:** above 33‰ up to 40‰
- **red:** above 40‰
- **gray:** measurement unavailable or considered uncertain

These colors are a working aid, not a hard physiological boundary.

### Automatic near-point framing

With a reliable measurement, StereoFine targets **3‰ behind the stereo window** for the detected near point. The measurement in the final crop may differ. Check the markers in scenes with repeating patterns.

`Ctrl+R` restores exactly this automatic state: automatic alignment including the 3‰ near-point framing. Later manual adjustments are discarded.

### Floating Window

Floating Window masks provide a convenient way to correct stereo-window violations without changing the depth or parallax of the scene itself. Adjustable side masks and tilted masks at the top or bottom can bring the perceived stereo-window edge forward where needed — especially when foreground objects intersect an image border. StereoFine lets these masks be adjusted directly in the preview and applies them consistently to the final stereo output.

Left, right, top and bottom values are stored per image in the `.sfin` sidecar.

### Symmetric color matching

New installations start with the Original aspect ratio and symmetric color matching enabled. Saved preferences and per-image adjustments retain their chosen values. Color matching can be switched off at any time. It does not force one view to match the other. Instead, robust percentile curves move both half-images toward a shared target state. It remains completely outside geometry and deviation analysis.

Pairs that already match well should remain practically unchanged. The function can be enabled or disabled at any time.

### `.sfin` sidecars

StereoFine stores the reproducible state of an image pair in a small `.sfin` file inside the `_stereofine` subfolder of the input folder. It contains only technically useful state and parameters, including:

- source and validity fingerprint
- automatic correction and analysis basis
- deviation, near point and far point
- automatic near-point framing
- manual X/Y adjustment
- crop and aspect ratio
- Floating Window
- color matching
- favorite state

The analysis report shows the values needed for stereoscopic quality control. Additional analysis and uncertainty details are stored in the sidecar. A valid sidecar can be reused in later batch runs. Changed source files or relevant pipeline versions invalidate only the calculations that need to be recomputed.

### Batch processing

StereoFine can automatically process separate pairs or folders containing Full-SBS/MPO files. Single-image and batch work use the same core.

### Analysis only · Text report

StereoFine analyzes the complete folder, creates or updates sidecars and writes `stereofine_analysis.txt`. No images are exported.

The report is a compact aligned text table containing only file, traffic light, total deviation, near point, far point, mean vertical error, vergence and rotation. The note “Estimate uncertain – please check!” is added only when the disparity estimate is genuinely uncertain.

### Export favorites only

A practical review workflow is:

1. Browse a folder in StereoFine.
2. Fine-tune individual pairs when necessary and mark favorites.
3. Later run the complete folder with **Export favorites only** enabled.

Saved `.sfin` states are reused. Non-favorites may still be analyzed, but produce no image output.

### Exposure and LUT looks

**Exposure** adjusts both views of the current pair by −2 to +2 EV. Hold **Shift** while scrolling over the slider to adjust exposure or LUT strength. Hold **C** and use **Left/Right** to cycle through LUTs or **Up/Down** to adjust LUT strength in five-percentage-point steps.

Below symmetric colour matching, **Apply LUT** enables the selected look. Strength ranges from 0 to 100%. **Import (.cube, .png)** loads a custom 3D Cube file or square 8/16-bit HaldCLUT PNG. The per-image `.sfin` stores selection, strength and the custom file path; custom LUT files must remain available at that path. Both views receive the same look, before floating-window masks and anaglyph conversion.

Hover over a look to preview it, click to apply it, or press Esc to keep the previous selection. Use Cross-view to judge colours. Enable the corresponding checkbox to use the LUT or the custom SBS suffix.

**Apply to folder…** lists the input folder and the number of recognised stereo images. Select any combination of aspect ratio, LUT including strength, symmetric colour matching and exposure. StereoFine writes those choices to the image settings files. The dialog shows progress, and cancelling keeps completed updates. Individual image settings take precedence over program defaults. Missing settings follow the current defaults.

Under **Alignment**, **Save as folder orientation** stores the current image's rotation, mirroring and view order as the folder default in `_stereofine/orientation.json`. An image with its own orientation keeps it.

Without a saved folder default, browsing to an image without its own orientation uses the orientation of the last displayed image in the same folder. Batch processing uses the current image's orientation as that fallback.

When browsing, StereoFine gives priority to the next pair, followed by the last pair viewed, the second pair ahead and older images. History and preloading share up to 10% of available memory at each image change, capped at 1 GiB. If available memory is unknown, the shared limit is 320 MiB. **Start** reuses the loaded originals when the file check detects no changes.

The aligned pair has a separate cache limit calculated by the same rule. StereoFine checks whether both full-quality views fit before keeping them for reuse. Concurrent batch export jobs share this allowance. If space is insufficient, StereoFine reapplies the correction when needed. The originals and ongoing processing require additional memory.

View zoom only changes the preview. Crop zoom determines the exported image area. N/F labels use the same values and formatting as the status display. The markers show the corresponding image evidence, with a question mark when its location is uncertain. View and measurement annotations stay in the preview.

Look sources and terms: [CREDITS](Source/assets/luts/CREDITS.md).

## Input and output

The settings apply to individual pairs and batches. Each output type has a separate subfolder in the output folder.

| Output | Folder | Formats | Default |
| --- | --- | --- | --- |
| SBS | `sbs/` | JPEG 90 or 95 (4:4:4), 8- or 16-bit PNG and TIFF, AVIF, standard or lossless WebP | JPEG 95 |
| Anaglyph, color or grayscale | `anaglyph/` | JPEG 90 or 95, 16-bit PNG or TIFF | JPEG 90 |
| Cross-eye | `cross/` | Same choices as SBS, selected separately | JPEG 90 |

Select a 16-bit format explicitly for 16 bits per channel. This cannot add detail to 8-bit originals. Use **File names** to change the `_sbs`, `_anaglyph` and `_cross` suffixes separately.

**Deviation in file name** adds total deviation rounded to whole parts per thousand before the suffix, for example `photo_027_sbs.jpg`. The number is omitted if no valid measurement is available. Uncertainty is indicated in the application and analysis report only. Saving replaces existing images with the same name.

### Supported input

Officially supported:

- JPEG/JPG, including JPS
- PNG, including PNS
- TIFF/TIF
- static WebP and BMP
- SDR HEIC/HEIF, including tagged stereo and Spatial Photos
- MPO
- Full-SBS in the supported still-image containers
- separate Left/Right pairs using `*_l` / `*_r`
- separate pairs in `l` and `r` subfolders

JPS/PNS use the existing JPEG/PNG readers. Open packed images through **Full-SBS/MPO** and verify the view assignment; use **Swap L/R** when required. The extension does not automatically choose a layout or view order. Other arrangements such as Over/Under are not added by this extension.

Open tagged stereo HEIF through **Full-SBS/MPO**; the container’s stereo group identifies the left and right views. Untagged files use only the primary image, interpreted as Full-SBS through that entry point, or as one view in a separate Left/Right pair. HDR, ambiguous stereo groups, unequal HEIF view sizes and unsupported SDR colour descriptions are rejected. HEIF with an ICC profile is converted to sRGB; sRGB/unspecified SDR is accepted without an additional converter. The new HEIF/WebP/BMP paths use 8-bit RGB and discard alpha like the existing PNG path; animated WebP is rejected. Convert RAW to JPEG, PNG or TIFF first.

16-bit PNG and 16-bit TIFF are not reduced to 8 bit immediately when loaded. StereoFine creates separate 8-bit proxies for feature/disparity analysis and preview. Final JPEG output is deliberately 8 bit.

### Metadata

Where possible, StereoFine copies metadata using the bundled ExifTool. Preview, Orientation and MPF/MPO container metadata are not copied into ordinary SBS/anaglyph JPEG files. If only metadata copying fails, a successfully written image remains valid and StereoFine shows a warning.

## Settings and data

Personal settings are stored in `settings.json`. The input folder contains `_stereofine/` with the `.sfin` files and, where used, `orientation.json`. Back up this folder with the originals. The analysis report is written alongside the input.

## Keyboard shortcuts

### Navigation

- `Page Up` / `Page Down` – previous / next image
- `Space` – start alignment or batch
- `Enter` – save current image
- `F` – toggle favorite

### Manual alignment

- Arrow keys – shift horizontally/vertically by 1 px
- `Shift` + Arrow – 5 px
- `Ctrl` + Arrow – 10 px
- `Ctrl+R` – reset manual edits and realign if a horizon or perspective correction was removed
- `H` – correct horizon and perspective. Use `←/→` for the horizon and `↑/↓` for perspective. `Enter` applies the correction and realigns the pair. Press `Esc` or press `H` again to discard the draft.

### Crop

- `Alt` + Arrow – move crop
- `Ctrl+Shift+↑/↓` – crop zoom

### Floating Window

- `S` – link/separate Left/Right
- hold `L`, `R`, `T` or `B` + `←/→` – change the selected edge by 1‰

### Preview

- `A` – cycle Color, Grayscale and Cross-view previews
- `X` – switch between cross-view and the last anaglyph preview
- `G` – cycle grid
- `Shift+G` – grid off
- hold `Z` – native 100% view; `Z` + Arrow keys pans with fine taps and smooth acceleration when held, like the measurement cross
- hold `M` – show measurement cross
- `M` + Arrow keys – move measurement cross
- `F11` – fullscreen
- `D` – toggle near/far points (also under Preview)
- `Ctrl` + Mouse wheel – view zoom around the pointer
- `Ctrl+Plus/Minus` – keyboard view zoom
- Middle-button drag – pan magnified view
- `Ctrl+0` or double-click the magnified view - fit image
- Right click – context menu with disparity meter, in anaglyph previews only
- Two left clicks in measurement mode – set start and end
- `F1` – Controls guide
- `Esc` - close the menu, help or measurement mode first, then fit a magnified view, then leave fullscreen

## Troubleshooting

If output is missing, check the destination path and free space first.

## Licenses and sources

The original program code and documentation use the [MIT license](LICENSE.txt). Third-party components and models retain their respective terms.

See `licenses/` for notices.

[Project page](https://github.com/muelli1975/StereoFine)
