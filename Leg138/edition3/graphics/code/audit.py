"""Validate all assets and evidence locators; identify overlapping candidate figure rectangles for review."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import fitz
from PIL import Image
from index_objects import read, save

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def counts(rows, col):
    return dict(sorted(Counter(r[col] for r in rows).items()))


@lru_cache(maxsize=3)
def source(path, sha):
    if digest(path) != sha:
        raise ValueError(path)
    return fitz.open(path)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("sources", type=Path)
    args = parser.parse_args()
    rows = read(ROOT / "graphics/objects.csv")
    figs = [r for r in rows if r["kind"] == "figure"]
    by = defaultdict(list)
    sizes = 0
    flags = []
    keys = set()
    for r in rows:
        key = r["doc_id"], int(r["pdf_page"]), r["kind"], r["item_id"]
        if key in keys:
            raise ValueError(key)
        keys.add(key)
        by[key[:2]].append(r)
        if not r["asset"]:
            continue
        f = ROOT / r["asset"]
        sizes += f.stat().st_size
        if digest(f) != r["asset_sha256"]:
            raise ValueError(f)
        if f.suffix == ".pdf":
            with fitz.open(f) as d:
                if len(d) != 1 or d[0].get_images(full=True):
                    raise ValueError(f)
                b = fitz.Rect(json.loads(r["bbox"]))
                if (
                    abs(d[0].rect.width - b.width) > 0.015
                    or abs(d[0].rect.height - b.height) > 0.015
                ):
                    raise ValueError(f)
        else:
            with Image.open(f) as im:
                if max(im.size) > 432:
                    raise ValueError(f)
                im.verify()
    for (doc, no), group in by.items():
        p = source(args.sources / (doc + ".pdf"), group[0]["source_sha256"])[no - 1]
        candidates = [r for r in group if r["kind"] == "figure"]
        if not candidates:
            continue
        words = p.get_text(
            "dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES
        )
        lines = []
        for blk in words["blocks"]:
            for l in blk.get("lines", []):
                s = "".join(t["text"] for t in l["spans"]).strip()
                if len(s) > 48 and len(re.findall(r"[A-Za-z]{3,}", s)) >= 8:
                    lines.append((s, fitz.Rect(l["bbox"])))
        for r in candidates:
            box = fitz.Rect(json.loads(r["bbox"]))
            if abs((box & p.rect).get_area() - box.get_area()) > 1:
                raise ValueError([r["item_id"], box, p.rect])
            neighbors = []
            examples = []
            for other in candidates:
                if other == r:
                    continue
                bb = fitz.Rect(json.loads(other["bbox"]))
                frac = (box & bb).get_area() / min(box.get_area(), bb.get_area())
                if frac > 0.12:
                    neighbors.append(other["item_id"] + " " + format(frac, ".3f"))
            for txt, line in lines:
                if (box & line).get_area() > 0.85 * line.get_area():
                    examples.append(txt)
            if neighbors or len(examples) >= 4:
                flags.append(
                    dict(
                        doc_id=doc,
                        pdf_page=no,
                        item_id=r["item_id"],
                        geometry_basis=r["geometry_basis"],
                        overlapping_figure_fraction_of_smaller=" | ".join(neighbors),
                        enclosed_prose_like_lines=len(examples),
                        example_text=examples[0] if examples else "",
                        source_url=r["source_url"],
                    )
                )
    with (ROOT / "graphics/layout_review_queue.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        header = [
            "doc_id",
            "pdf_page",
            "item_id",
            "geometry_basis",
            "overlapping_figure_fraction_of_smaller",
            "enclosed_prose_like_lines",
            "example_text",
            "source_url",
        ]
        writer = csv.DictWriter(stream, fieldnames=header)
        writer.writeheader()
        writer.writerows(flags)
    vectors = [r for r in rows if r["asset"].endswith(".pdf")]
    summary = dict(
        registered_occurrences=len(rows),
        kinds=counts(rows, "kind"),
        numbered_figures=len({r["item_id"] for r in figs}),
        numbered_figure_occurrences=len(figs),
        numbered_figure_methods=counts(figs, "method"),
        numbered_figure_geometry=counts(figs, "geometry_basis"),
        all_methods=counts(rows, "method"),
        raster_free_path_assets=len(vectors),
        total_graphic_files=sum(bool(r["asset"]) for r in rows),
        total_graphic_bytes=sizes,
        ink_recall_1px_min=min(float(r["ink_recall_1px"]) for r in vectors),
        ink_precision_1px_min=min(float(r["ink_precision_1px"]) for r in vectors),
        gray_mae_96_max=max(float(r["gray_mae_96"]) for r in vectors),
        layout_review_flags=len(flags),
        figure_occurrences_with_numeric_source_data="See ../plots/manifest.csv; numerical and print-appearance products have independent provenance.",
    )
    (ROOT / "graphics/coverage.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
