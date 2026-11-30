"""Locate artwork in original printed coordinates. Bounds keep the orientation of the distributed PDF."""

import argparse, csv, json, re
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
import cv2, fitz, numpy as np
from PIL import Image
from index_objects import read, save, j

cv2.setNumThreads(1)


def box(v):
    return json.loads(v) if v else []


def rounded(b):
    return [round(float(q), 2) for q in b]


def framebox(b, deg, w, h):
    x, y, r, t = b
    if deg == 90:
        return [h - t, x, h - y, r]
    if deg == -90:
        return [y, w - r, t, w - x]
    return [x, y, r, t]


def line_records(page):
    out = []
    for b in page.get_text(
        "dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES
    )["blocks"]:
        for l in b.get("lines", []):
            s = "".join(x["text"] for x in l["spans"]).strip()
            if s:
                out.append((s, l["bbox"], l["dir"]))
    return out


def trim(gray, b):
    h, w = gray.shape
    l, t, r, b = map(int, [max(0, b[0]), max(0, b[1]), min(w, b[2]), min(h, b[3])])
    if r - l < 14 or b - t < 16:
        return []
    m = gray[t:b, l:r] < 173
    yy = np.flatnonzero(m.sum(axis=1) >= 3)
    xx = np.flatnonzero(m.sum(axis=0) >= 3)
    if not len(yy) or not len(xx):
        return []
    return [
        max(l, l + xx[0] - 2),
        max(t, t + yy[0] - 2),
        min(r, l + xx[-1] + 3),
        min(b, t + yy[-1] + 3),
    ]


def bearing(anchor, lines, num):
    if not anchor:
        return 0
    ca = np.array(anchor)
    near = sorted(
        lines, key=lambda z: sum(abs(a - b) for a, b in zip(z[1][:2], ca[:2]))
    )
    for s, b, d in near[:5]:
        if s.lower().startswith(("figure", "plate")) and abs(d[1]) > 0.8:
            return 90 if d[1] < 0 else -90
        if abs(b[0] - ca[0]) + abs(b[1] - ca[1]) < 2:
            return 90 if d[1] < -0.8 else -90 if d[1] > 0.8 else 0
    return 0


def propose(gray, lines, rec, others):
    cap = box(rec["caption_bbox"])
    h, w = gray.shape
    if not cap:
        return [], "unlocated_caption"
    rot = bearing(cap, lines, rec["number"])
    view = np.rot90(gray, -1 if rot == 90 else 1) if rot else gray
    H, W = view.shape
    cap = framebox(cap, rot, w, h)
    norm = [(s, framebox(b, rot, w, h), d) for s, b, d in lines]
    table_bodies = [
        framebox(box(r["bbox"]), rot, w, h)
        for r in others
        if r["kind"] == "table" and r["bbox"]
    ]
    others = [
        framebox(box(r["caption_bbox"]), rot, w, h)
        for r in others
        if r is not rec and r["caption_bbox"]
    ]
    cy = cap[1]
    cx = cap[0]
    cw = cap[2] - cx
    if cy < 0.075 * H:
        return [], "caption_at_top_of_leaf"
    # Select a single column when an adjacent text column or separate figure occupies the other side.
    half = "left" if cx < W * 0.43 else "right"
    wide = cw > W * 0.53
    side_text = any(
        (b[0] > W * 0.40 if half == "left" else b[2] < W * 0.54)
        and cy - max(45, 0.24 * H) < b[1] < cy + 12
        and len(re.findall("[A-Za-z]{3,}", s)) >= 6
        and len(s) > 42
        for s, b, _ in norm
    )
    side_cap = any(
        abs(b[1] - cy) < H * 0.17
        and (b[0] >= W * 0.48 if half == "left" else b[0] < W * 0.48)
        for b in others
    )
    narrow = not wide and (cx > W * 0.43 or side_text or side_cap)
    left = W * 0.494 if narrow and half == "right" else W * 0.035
    right = W * 0.503 if narrow and half == "left" else W * 0.967
    if narrow:
        long_lines = [
            b
            for s, b, d in norm
            if len(s) > 46 and len(re.findall(r"[A-Za-z]{3,}", s)) >= 5
        ]
        if half == "left":
            facing = [b[0] for b in long_lines if 0.40 * W < b[0] < 0.66 * W]
            if facing:
                right = min(0.555 * W, float(np.percentile(facing, 7)) - 5)
        else:
            facing = [b[2] for b in long_lines if 0.28 * W < b[2] < 0.56 * W]
            if facing:
                left = max(0.405 * W, min(cx - 3, float(np.percentile(facing, 92)) + 5))
    inside = lambda b: min(b[2], right) - max(b[0], left) > min(
        23, 0.45 * (b[2] - b[0])
    )
    floor = H * 0.047 if abs(rot) > 0 else H * 0.051
    # Earlier captions/ordinary paragraphs establish a lower boundary for the preceding object.
    for b in others:
        if b[3] < cy - 20 and inside(b):
            floor = max(floor, b[3] + 2)
    for b in table_bodies:
        if b[3] < cy - 22 and inside(b):
            floor = max(floor, b[3] + 2)
    for s, b, _ in norm:
        if not inside(b) or b[3] > cy - 15 or b[3] < floor:
            continue
        prose = (
            len(re.findall("[a-zA-Z]{3,}", s)) >= 7
            and len(s) >= 48
            and (b[2] - b[0]) > W * 0.16
        )
        if prose:
            prose = any(
                abs(q[0] - b[0]) < 17 and 6 < abs(q[1] - b[1]) < 14 and len(t) > 45
                for t, q, d in norm
            )
        if prose or re.match(r"^(?:Figure|Plate|Table)\s+\d+[. :]", s):
            floor = max(floor, b[3] + 1)
    candidate = trim(view, [left, floor, right, cy - 1])
    if (
        len(candidate) != 4
        or candidate[3] - candidate[1] < 24
        or candidate[2] - candidate[0] < 45
    ):
        return [], "insufficient_separable_body"
    return rounded(framebox(candidate, -rot, W, H)), (
        "automatic_column" if narrow else "automatic_fullwidth"
    ) + ("_turned" if rot else "")


def core_boxes(gray, lines):
    h, w = gray.shape
    black = gray < 145
    vl = cv2.morphologyEx(
        black.astype("uint8"),
        cv2.MORPH_OPEN,
        np.ones((max(12, round(h * 0.025)), 1), np.uint8),
    ).sum(axis=0)

    def best(a, b, center):
        lo = max(0, int(a))
        hi = min(w, int(b) + 1)
        scores = vl[lo:hi].astype(float)
        if not len(scores) or max(scores) < 13:
            return int(center)
        scores = scores * (0.65 + 0.35 * np.exp(-abs(np.arange(lo, hi) - center) / 22))
        return lo + int(scores.argmax())

    texts = [
        b
        for s, b, d in lines
        if re.match(r"^Description[:.]?$", s, re.I)
        and b[1] < h * 0.24
        and b[0] > 0.31 * w
    ]
    if texts:
        target = texts[0][0] - 42
    else:
        target = w * 0.400
    sep = best(max(0.34 * w, target - 22), min(0.45 * w, target + 18), target)
    left = trim(gray, [0.065 * w, 0.01 * h, sep + 1, 0.95 * h])
    edge = best(0.525 * w, 0.60 * w, 0.556 * w)
    # Do not pick through the form if its right border is weak; the photo starts in the whitespace gutter.
    proj = black[: int(0.91 * h), :].sum(axis=0)
    x0 = int(0.55 * w)
    cands = [
        (len(run), int(run[-1]))
        for run in np.split(np.arange(w), np.flatnonzero(np.diff(proj < 2)) + 1)
        if len(run)
        and proj[run[0]] < 2
        and 0.52 * w < run[0] < 0.64 * w
        and run[-1] < 0.67 * w
    ]
    if cands:
        left_edge = max(cands, key=lambda a: a[0] - abs(a[1] - 0.585 * w) * 0.45)[1]
        x0 = left_edge
    else:
        x0 = edge + 3
    right = trim(gray, [x0, 0.012 * h, 0.94 * w, 0.978 * h])
    return rounded(left), rounded(right)


def examine(job, src, scratch):
    doc_id, records = job
    doc = fitz.open(src / f"{doc_id}.pdf")
    by = defaultdict(list)
    for rec in records:
        by[int(rec["pdf_page"])].append(rec)
    for no, group in by.items():
        page = doc[no - 1]
        pix = page.get_pixmap(colorspace=fitz.csGRAY, alpha=False)
        g = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
        lines = line_records(page)
        if doc_id.startswith("IRCore"):
            left, right = core_boxes(g, lines)
            for r in group:
                r.update(
                    bbox=j(left if r["kind"] == "core_form" else right),
                    geometry_basis=(
                        "core_form_rulings"
                        if r["kind"] == "core_form"
                        else "printed_photo_gutter"
                    ),
                    media="core_form" if r["kind"] == "core_form" else "core_photo",
                )
        for k, r in enumerate(group):
            b = box(r["bbox"])
            if r["kind"] == "figure" and not b:
                b, code = propose(g, lines, r, group)
                r["bbox"] = j(b)
                r["geometry_basis"] = code
            elif r["kind"] == "plate" and not b:
                # Plates have the caption or strip at the bottom of a predominantly photographic leaf.
                b, code = propose(g, lines, r, group)
                r["bbox"] = j(b)
                r["geometry_basis"] = code
                r["media"] = "photographic_plate"
            if r["kind"] in ("figure", "plate", "core_form", "core_photo"):
                name = (
                    doc_id
                    + "__"
                    + str(no)
                    + "__"
                    + re.sub("[^A-Za-z0-9.-]", "_", r["item_id"])
                )
                if b:
                    x, y, X, Y = map(int, b)
                    crop = g[
                        max(0, y) : min(Y + 1, g.shape[0]),
                        max(0, x) : min(X + 1, g.shape[1]),
                    ]
                    im = (
                        Image.fromarray(crop)
                        if crop.size
                        else Image.new("L", (1, 1), "white")
                    )
                else:
                    im = Image.fromarray(g)
                im.thumbnail((176, 142))
                im.save(scratch / (name + ".jpg"), quality=75)
    return records


if __name__ == "__main__":
    p = argparse.ArgumentParser(__doc__)
    p.add_argument("anchors", type=Path)
    p.add_argument("pdf", type=Path)
    p.add_argument("previews", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args()
    a.previews.mkdir(parents=True, exist_ok=True)
    groups = defaultdict(list)
    corrections = {
        (r["doc_id"], r["old_pdf_page"], r["item_id"]): r
        for r in read(
            Path(__file__).resolve().parent.parent / "reviewed_corrections.csv"
        )
    }
    for r in read(a.anchors):
        fix = corrections.get((r["doc_id"], r["pdf_page"], r["item_id"]))
        if fix:
            if r["source_sha256"] != fix["source_sha256"]:
                raise ValueError(fix)
            r.update(
                pdf_page=fix["pdf_page"],
                bbox=fix["bbox"],
                geometry_basis="visual_confirmed_new",
                scope=fix["note"],
                source_url=r["source_url"].split("#page=")[0]
                + "#page="
                + fix["pdf_page"],
            )
            for key in ("caption", "caption_bbox", "media"):
                if fix[key]:
                    r[key] = fix[key]
        groups[r["doc_id"]].append(r)
    with ProcessPoolExecutor(a.jobs) as pool:
        save(
            a.out,
            [
                r
                for rows in pool.map(
                    partial(examine, src=a.pdf, scratch=a.previews), groups.items()
                )
                for r in rows
            ],
        )
