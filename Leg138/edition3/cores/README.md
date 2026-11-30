# Smear-slide summaries of Sites 844–854

The 26 published IR summary sheets contain 1,156 sample rows. The 25,194 cells have a complete historical reading and a complete current reading. Unpack either UTF-8 CSV independently. Reading a current value requires no calculation or patch application.

| File | Use |
|---|---|
| `pages.csv`, `fields.csv` | Find a printed page, its PDF digest and the original column labels in site-specific order. |
| `baseline_cells.csv.gz` | Complete previous snapshot. |
| `smear_cells.csv.gz` | Complete current snapshot, field, literal, status, unit where applicable, evidence rectangle and digest. |
| `smear_sample_rows.csv` | Read whole rows with the original and normalized sample identifiers. |
| `reviewed_cells.csv`, `verification.json` | Compare 651 visually decided readings and count each type of evidence. |
| `build.py` | Rebuild the current CSV, indexed rows and all 26 editable LaTeX matrices from the prior snapshot and saved decisions. |

A cell key resolves against its saved snapshot. Treat it as an opaque locator. Use `field_key` and `sample_key` for search. Normalized sample keys carry the last printed hole designation forward within the site; the separately preserved sample-label literal is the evidence. Historical and current snapshots share the same cell keys in this edition. The stable source witness is identified by SHA-256, one-based PDF leaf, and a rectangle in unrotated points from the top left.

An asterisk prints trace abundance. A short rule prints a dash. Both survive as strings, alongside numeric zero and the empty string. The `visual_blank` status records examination of the scan. For 12,311 cells the saved reading is empty with the status `no_text_low_ink`; those cells have an automated empty-cell assessment. The preceding edition contains machine readings and errant punctuation as published in that edition. Separate snapshots preserve the difference between transcription corrections and subsequent scientific revisions.

For example, query `python api/leg138.py smear cell_id=S845.P02.R034.C04 edition=current` and repeat with `edition=baseline`. The current sand cell in the second Site 845 smear table contains a printed dash. Original source: `sources/documents.csv`, document `IRSmear845`, leaf 2, printed p. 666.
