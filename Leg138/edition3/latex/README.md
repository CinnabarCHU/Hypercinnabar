# Ocean Drilling Program Leg 138 · Publication source

The cover, navigation, publisher-order leaves, reading editions, table panels, core matrices and photograph contacts are set from UTF-8 XeLaTeX. The source covers the Scientific Prospectus, Preliminary Report, Initial Reports and Scientific Results. Each source-format leaf has a PDF outline entry and a clickable footer with the official PDF and one-based page. The printed folio is reported when identified. Search by a document ID and PDF leaf in `page_map.csv`.

## Build the publication

Install Python 3 and a standard XeLaTeX distribution with `graphicx`, `xcolor` and `xdvipdfmx`. The release includes its fonts and figure assets. Extract the whole ZIP, then run this from the folder containing this README.

```sh
python build.py --output ODP138_Modern.pdf
```

On a normal TeX Live installation these commands require no network, OCR engine, database, extra typefaces or original scans. Pass `--work-dir build` to keep the XeLaTeX log. The script validates the figure hashes, sets the reproducible clock and normalizes the fixed-width PDF trailer identifier to the digest of the output. Identical source, renderer, compiler and PDF driver versions are required for byte-identical output. `verify_pdf.py PATH.pdf` additionally checks all original-to-modern leaf links, PDF outline targets and figure rectangles. This optional verification needs PyMuPDF.

## Edit the sources

- `main.tex` loads the shared macros in `layout.tex` and the editable book order in `generated/book.tex`.
- `generated/IR11.tex` is the Site 846 chapter. Each `BeginLeaf` begins an output leaf. `PlaceText` places literal text at a baseline, with face, size, orientation and horizontal compensation. Source geometry locates each table column and each original position of a caption or legend. `Art` places registered vector objects and thumbnails. `CroppedArt` can suppress the numerical renderer’s duplicate bottom caption after its words have been typeset at their print position.
- `smears/` contains one entirely editable typeset grid per published smear-slide page. The native text and ruling macros preserve row and column registration, interpreted editorial cells and the footnotes recorded in each grid.
- `../plots/` contains figure code, source-point and interval tables, generation instructions, comparisons and the frozen vector results. `../graphics/code/` contains the separate printed-geometry recovery workflow. A rerendering of printed marks preserves the graphic witness. Numerical reconstruction requires the underlying data and is identified separately in `placements.csv`.
- `fonts/` contains the bundled Noto Serif and Sans families, a small number of symbol/math fallbacks, and their licenses. In the source-layout view the modern type is fitted to the published line advance. Checked reading text uses conventional, unconstrained modern spacing.
- `page_map.csv`, `table_map.csv`, `placements.csv` and `asset_dependencies.csv` connect the document, printed leaf, numerical table, figure role, source hash and actual physical output page. The separately released colour boards are linked back to the full-resolution publisher objects. Their thumbnails preserve the board and its scale.

## Coverage and source hierarchy

Body text on source-layout leaves reproduces the available publisher text layer, including its historical OCR readings. The 153 collated leaves carry additional reading text with the documented review scope, either a complete reading or a selected passage. Text glyphs inside restored artwork belong to the print-geometry witness. They remain discoverable in the separate research corpus even when their outlines appear in a vector graphic.

Full numerical redraws occupy their original figure position where registered. The printed figure is supplied as a comparison. Partial numerical reconstructions are separate companions so that all printed tracks remain together on the source-layout leaf. Photographs and continuous-tone originals may appear as thumbnails. Original monochrome markers, line styles and shading are retained where possible. Separate editorial colours are labelled. Coordinates for most graphic locations were obtained computationally. `../graphics/layout_review_queue.csv` documents outstanding geometry checks.

Digitally distributed and transcribed scientific tables have independent reading leaves. Their table IDs, row counts, field subsets, source-representation labels and SHA-256 digests are in `table_map.csv`. Fields with unresolved explicit transcription statuses are tagged `[?]`. The original reports, the CD-ROM datasets and later corrected data remain separately identified in the companion archive. A note beside SR Chapter 39, Table 2 compares two distributed versions.

The PDF can be rebuilt directly after editing these sources. Regenerating all editorial inputs from the original publications is a separate operation. `extract_layout.py` captures publisher text and orientation from the registered original files, `prepare_tables.py` verifies and projects archived reading tables, and `prepare.py` joins those materials to the complete corpus, collations, smear matrices and graphic registries. These preparation tools additionally use PyMuPDF, Pillow, fontTools and the full research data bundle.
