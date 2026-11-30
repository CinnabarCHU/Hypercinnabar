# Core-board photographic evidence

`manifest.csv` indexes 593 independently distributed, color board PDFs by site and printed core label. Each contains one embedded DeviceRGB JPEG. The PDF, original compressed camera image, and reduced preview have separate digests. The previews have a 250 × 320 px bounding box and retain the source color, board and ruler. For quantitative color work, use the original compressed optical image or verified decoded regions.

`vcd_links.csv` relates original printed VCD pages to these publisher companion files. It retains the form header, printed photo identifier, matched color file, basis, graphical registration and source links as separate fields. Page numbering starts at one. Two optical boards appear on IRCore846 page 41. The source descriptions for some cores consist only of notes or secondary entries; see `core_photo_gaps.csv` and `vcd_secondary_records.csv`. The two cases with differing identities are retained. IRCore845 page 29 pairs form 844C19H with board 845A29X. On IRCore846 page 30 the form reads 846B30X while the damaged or differently printed initial character on the board reads 346B30X. A match of the published photographic image with the separate 846B30X file is recorded. Core numbers, page positions and source versions can therefore be queried separately.

The photographic registration in `build.py` compares scale-invariant image features in each proposed color board and the optical portion of the publisher scan. The similarity transform uses RANSAC. At least twelve inliers, a 22% inlier rate, a six-percent convex-hull area and median error ≤1.7 registration-scale pixels were required. 577 links passed this conservative geometric check. The remaining sixteen retain label-based association; the numerical diagnostics are supplied for all links. The geometric transform uses the downsampled color photograph and the clipped scan at the stated scale. Its pixel coordinates are independent from the native region coordinates.

## Recovering the unscaled optical data

    python sources/fetch.py --dest /path/to/originals --id 844A1H
    python sources/photos/extract.py 844A1H /path/to/originals/844A1H.pdf board.jpg
    python sources/photos/extract.py 844A1H /path/to/originals/844A1H.pdf ruler.png --roi 844A1H.L00.printed_ruler.01

The first extraction writes the original compressed JPEG bytes. The second writes the region as lossless RGB PNG after checking the SHA-256 of the decoded RGB samples. The checksummed region data use native pixel coordinates, zero-based origin at top left, with right and bottom exclusive. The PNG decoder's rendered appearance or color-management display settings do not change the stored raw sample sequence. The measured board spectra, instrument calibration and the colors of the live samples are separate sources or quantities.

`regions.csv.gz` distinguishes sediment candidate pixels, liner envelopes, the ruler, board background, and specifically adjudicated non-sediment. `lanes.csv.gz`, `qa.csv.gz`, `reviewed_exclusions.csv.gz` and `roi_rgb_checksums.csv.gz` specify the recorded evidence and precision. Delineations are candidates except where explicit review is recorded. 592 boards have a sediment candidate; 848B8H has none. The original ruler and background remain available as distinct native-pixel samples. The thumbnails support browsing.

For preservation and independent review, `photos.csv.gz` and `vcd_page_identities.csv.gz` retain earlier lineage and interpretation. Rebuild the preview registry and registration using `python sources/photos/build.py ODP138_Sources_Core_Plates.zip /path/to/originals`. This optional acquisition-stage program uses PyMuPDF, Pillow, NumPy and OpenCV. Normal report compilation and queries use the released manifests and assets.
