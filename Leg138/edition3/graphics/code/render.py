"""Create source-anchored vector paths for printed diagrams and small photographic evidence thumbnails."""

import argparse
import csv
import hashlib
import json
import re
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from pathlib import Path

import contourpy
import cv2
import fitz
import numpy as np
from PIL import Image
from index_objects import read, save, j
from locate import trim

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent.parent
DRAWN = {"figure", "plate", "core_form", "core_photo", "map", "seismic image", "chart"}
OPTICS = re.compile(
    r"photo(?:graph|micrograph)|micrograph|radiograph|electron microscop|seismic (?:reflection )?(?:record|profile|section)|seismic[- ]reflection (?:line|profile|data)|(?:single|multi)[- ]channel seismic|sidescan|side.scan sonar",
    re.I,
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@lru_cache(maxsize=5)
def original(path, sha):
    if digest(path) != sha:
        raise ValueError(f"Source digest mismatch: {path}")
    return fitz.open(path)


def raster(page, rect, s):
    p = page.get_pixmap(
        matrix=fitz.Matrix(s, s), clip=rect, colorspace=fitz.csRGB, alpha=False
    )
    return np.frombuffer(p.samples, np.uint8).reshape(p.height, p.width, 3)


def write_thumb(rgb, path):
    im = Image.fromarray(rgb)
    im.thumbnail((432, 432), Image.Resampling.LANCZOS)
    if np.max(np.ptp(np.asarray(im), axis=2)) < 8:
        im = im.convert("L")
    im.save(path, "JPEG", quality=74, optimize=True)


def traces(gray, rect, path, graded):
    h, w = gray.shape
    # The half-pixel grid keeps fine dividers and original type in their print positions.
    contour = contourpy.contour_generator(z=np.pad(gray, 1, constant_values=255))
    stream = bytearray(
        f"q {rect.width/(2*w):.9f} 0 0 {-rect.height/(2*h):.9f} 0 {rect.height:.6f} cm\n".encode()
    )
    levels = (
        [(178, 0)] if not graded else [(224, 0.80), (175, 0.56), (125, 0.32), (76, 0)]
    )
    n = 0
    for threshold, tint in levels:
        stream.extend(f"{tint} g\n".encode())
        for coordinates in contour.lines(threshold):
            simple = cv2.approxPolyDP(
                coordinates.astype(np.float32), 0.27, True
            ).reshape(-1, 2)
            vertices = np.rint((simple - 0.5) * 2).astype("i4").tolist()
            if len(vertices) < 3:
                continue
            n += 1
            x, y = vertices[0]
            stream.extend(f"{x} {y} m\n".encode())
            stream.extend("".join(f"{x} {y} l\n" for x, y in vertices[1:]).encode())
            stream.extend(b"h\n")
        stream.extend(b"f*\n")
    stream.extend(b"Q\n")
    if n == 0:
        return 0, 0, 0, None
    with fitz.open() as out:
        p = out.new_page(width=rect.width, height=rect.height)
        ref = out.get_new_xref()
        out.update_object(ref, "<<>>")
        out.update_stream(ref, bytes(stream), compress=True)
        out.xref_set_key(p.xref, "Contents", f"{ref} 0 R")
        out.save(path, deflate=True, garbage=4, no_new_id=True)
        pix = p.get_pixmap(
            matrix=fitz.Matrix(w / rect.width, h / rect.height), colorspace=fitz.csGRAY
        )
        target = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)[
            :h, :w
        ]
        if target.shape != gray.shape:
            target = cv2.resize(target, (w, h))
        original_ink = (gray < 165).astype("uint8")
        new_ink = (target < 168).astype("uint8")
        k = np.ones((3, 3), np.uint8)
        recall = np.count_nonzero(original_ink & cv2.dilate(new_ink, k)) / max(
            1, original_ink.sum()
        )
        precision = np.count_nonzero(new_ink & cv2.dilate(original_ink, k)) / max(
            1, new_ink.sum()
        )
        err = np.mean(
            np.abs(
                cv2.resize(gray, (96, 96), interpolation=cv2.INTER_AREA).astype(float)
                - cv2.resize(target, (96, 96), interpolation=cv2.INTER_AREA)
            )
        )
        return n, recall, precision, err


def do(r, src, assets):
    r = dict(r)
    kind = r["kind"]
    r.update(
        preflight="",
        paths="",
        ink_recall_1px="",
        ink_precision_1px="",
        gray_mae_96="",
        asset_sha256="",
    )
    r["preflight"] = r["scope"]
    r["scope"] = ""
    if kind not in DRAWN:
        r["method"] = "table_layout_region" if r["bbox"] else "source_anchor"
        r["scope"] = (
            "Print locator. Machine-readable data have independent transcription records."
        )
        return r
    page = original(src / (r["doc_id"] + ".pdf"), r["source_sha256"])[
        int(r["pdf_page"]) - 1
    ]
    if not r["bbox"] and kind in ("map", "seismic image", "chart"):
        rgb = raster(page, page.rect, 1)
        h, w = rgb.shape[:2]
        y0 = 0.155 * h if kind == "chart" else 0.076 * h if kind == "map" else 0.015 * h
        rect = trim(
            cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), [0.012 * w, y0, 0.985 * w, 0.985 * h]
        )
        r["bbox"] = j([int(n) for n in rect])
        r["geometry_basis"] = "single_graphic_leaf_crop"
        if kind == "chart":
            r["number"] = "TIME"
    if not r["bbox"]:
        r.update(
            method="source_anchor",
            scope="Artwork extent unresolved. Consult the cited print leaf.",
        )
        return r
    rect = fitz.Rect(json.loads(r["bbox"])) & page.rect
    if rect.is_empty:
        raise ValueError(r)
    basename = (
        r["doc_id"]
        + "_p"
        + r["pdf_page"]
        + "_"
        + re.sub("[^a-z0-9_.-]", "_", r["item_id"].lower())
    )
    rgb = raster(page, rect, min(1.65, 1200 / max(rect.width, rect.height)))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    chromatic = np.mean((np.ptp(rgb, axis=2) > 26) & (gray < 230)) > 0.001
    optical = kind in ("core_photo", "seismic image", "plate") or bool(
        re.search("seismic|photograph|micrograph", r["media"], re.I)
    )
    if not r["media"] or r["media"] == "raster_tonal_or_uncertain":
        optical |= bool(OPTICS.search(r["caption"]))
    # Dense halftones recur throughout the scans. Retain their optical appearance even where the caption is inconclusive.
    density = np.mean(gray < 180)
    cc = cv2.connectedComponentsWithStats((gray < 160).astype(np.uint8), 8)[2][1:]
    small_density = (
        np.count_nonzero((cc[:, 4] <= 9) & (cc[:, 4] >= 1)) / gray.size
        if len(cc)
        else 0
    )
    dense = kind == "figure" and (
        small_density > 0.030
        or (density > 0.36 and r["geometry_basis"] != "visual_confirmed")
    )
    if optical or dense or chromatic:
        path = assets / (basename + ".jpg")
        write_thumb(rgb, path)
        r.update(
            method=(
                "continuous_tone_thumbnail"
                if optical
                else "color_thumbnail" if chromatic else "dense_print_thumbnail"
            ),
            scope="Original distributed print appearance at thumbnail resolution. Consult the original leaf for detail.",
        )
    else:
        # Median filtering and erosion suppress antialiasing at letters when looking for tonal fills.
        flat = cv2.medianBlur(gray, 5)
        mid = ((flat > 44) & (flat < 223)).astype("uint8")
        substantive = np.count_nonzero(cv2.erode(mid, np.ones((4, 4), np.uint8))) > max(
            65, gray.size * 0.003
        )
        substantive |= "grayscale" in r["media"] or "gray" in r["media"]
        path = assets / (basename + ".pdf")
        n, recall, precision, err = traces(gray, rect, path, substantive)
        if not n or recall < 0.935 or precision < 0.935 or err > 22:
            path.unlink(missing_ok=True)
            path = assets / (basename + ".jpg")
            write_thumb(rgb, path)
            r.update(
                method="print_thumbnail_fidelity_fallback",
                scope="Source thumbnail retained after the path fidelity check.",
            )
        else:
            r.update(
                method="printed_gray_vectors" if substantive else "printed_ink_vectors",
                scope="Code-traced published marks, labels and line styles. Printed coordinates only.",
                paths=n,
                ink_recall_1px=f"{recall:.5f}",
                ink_precision_1px=f"{precision:.5f}",
                gray_mae_96=f"{err:.2f}",
            )
    r.update(asset="graphics/assets/" + path.name, asset_sha256=digest(path))
    return r


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("located", type=Path)
    parser.add_argument("sources", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=5)
    args = parser.parse_args()
    assets = HERE / "assets"
    assets.mkdir(exist_ok=True)
    records = read(args.located)
    with ProcessPoolExecutor(args.jobs) as pool:
        render = partial(do, src=args.sources, assets=assets)
        results = list(pool.map(render, records, chunksize=4))
    save(args.output, results)


if __name__ == "__main__":
    main()
