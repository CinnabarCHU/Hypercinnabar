"""Build edition object identities and anchor evidence from the published Leg 138 registers."""

import argparse, csv, json, re, hashlib
from pathlib import Path
from collections import defaultdict


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(p, rows):
    with p.open("w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)


def box(s):
    if not s:
        return []
    return [round(float(x), 2) for x in s.strip(" []()").split(",")]


def j(v):
    return json.dumps(v, separators=(",", ":")) if v else ""


def build(source, archive, out):
    docs = read(source)
    hashes = {d["sha256"]: d for d in docs}
    ds = {d["doc_id"]: d for d in docs}
    rows = {}

    def add(
        doc,
        page,
        kind,
        number,
        id_,
        cap="",
        anchor="",
        extent="",
        basis="",
        media="",
        note="",
    ):
        if str(page).isdigit() and doc in ds:
            k = (doc, int(page), kind, str(number), id_)
            d = ds[doc]
            if k not in rows:
                rows[k] = dict(
                    doc_id=doc,
                    pdf_page=int(page),
                    kind=kind,
                    number=number,
                    caption=cap,
                    caption_bbox="",
                    bbox="",
                    geometry_basis="",
                    media="",
                    method="",
                    asset="",
                    scope="",
                    item_id=id_,
                    source_sha256=d["sha256"],
                    source_url=d["url"] + "#page=" + str(page),
                    printed_folio="",
                )
            r = rows[k]
            if cap and len(cap) > len(r["caption"]):
                r["caption"] = cap
            for key, val in [
                ("caption_bbox", j(box(anchor))),
                ("bbox", j(box(extent))),
                ("geometry_basis", basis),
                ("media", media),
                ("scope", note),
            ]:
                if val:
                    r[key] = val
            return r

    dig = archive / "figures/core/published_artwork/data"
    findex = {r["item_id"]: r for r in read(archive / "data/figure_reproduction.csv")}
    for r in read(dig / "artwork_pages.csv"):
        doc = hashes[r["source_sha256"]]["doc_id"]
        i = r["item_id"]
        n = re.search(r"(?:FIGURE|F)0*([0-9]+[a-z]?)$", i, re.I).group(1)
        add(
            doc,
            r["source_pdf_page"],
            "figure",
            n,
            i,
            findex[i]["title_or_caption"],
            r["caption_bbox_pt"],
            r["body_bbox_pt"],
            r["body_evidence"],
            r["media_class"],
            r["reason"],
        )
    base = archive / "ir/core"
    ir = {r["item_id"]: r for r in read(base / "chapter_items.csv")}
    for r in read(base / "chapter_item_locations.csv"):
        i = ir.get(r["item_id"])
        if not i or i["kind"] != "table":
            continue
        d = "IR" + str(i["chapter"]).zfill(2)
        rec = add(
            d,
            r["pdf_page"],
            "table",
            i["number"],
            r["item_id"],
            r["source_caption_head"],
            r["caption_bbox_xyxy_pt"],
        )
        if rec:
            rec["printed_folio"] = r["printed_page"]
    for r in read(base / "edition2_print/data/regions.csv"):
        i = ir[r["item_id"]]
        add(
            "IR" + str(i["chapter"]).zfill(2),
            r["pdf_page"],
            "table",
            i["number"],
            i["item_id"],
            r["caption_text_layer"],
            extent=r["body_bbox"],
            basis="print_transcription_region",
        )
    base = archive / "sr/core"
    for r in read(base / "edition2/data/objects.csv"):
        if r["status"] != "accepted" or r["kind"] == "figure":
            continue
        d = "SR" + str(r["chapter"]).zfill(2)
        rec = add(
            d,
            r["pdf_page"],
            r["kind"],
            r["number"],
            r["item_id"],
            r["caption_or_heading_first_line"],
            r["source_bbox_pt"],
        )
        if rec:
            rec["printed_folio"] = r["print_page"]
    for r in read(base / "edition2_print/segments.csv"):
        k = r["item_id"]
        n = k.partition(".TABLE")[-1]
        d = "SR" + str(r["chapter"]).zfill(2)
        add(
            d,
            r["pdf_page"],
            "table",
            n,
            k,
            "Table " + n + " (" + r["part"] + ")",
            r["caption_bbox_pt"],
            r["body_bbox_pt"],
            r["body_locator"],
        )
    for r in read(archive / "sppr/core/data/report_items.csv"):
        if r["kind"] not in ("table", "map", "seismic image", "chart"):
            continue
        for p in range(int(r["pdf_first"]), int(r["pdf_last"]) + 1):
            add(
                r["doc_id"],
                p,
                r["kind"],
                r["item_id"].split(".")[-1].lstrip("T"),
                r["item_id"],
                r["title"],
            )
    for r in read(archive / "plates/core/edition2/data/vcd_page_identities.csv"):
        doc = "IRCore" + r["site"]
        n = r["pdf_page"]
        for kind, id_ in [("core_form", r["form_id"]), ("core_photo", r["photo_id"])]:
            add(
                doc,
                n,
                kind,
                id_ or str(n),
                doc + "." + kind + "-" + str(n),
                kind.replace("_", " ")
                + " "
                + (id_ or "(unresolved printed identifier)"),
                note=r["edition_two_evidence"],
            )
    save(out, list(rows.values()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument("sources", type=Path)
    ap.add_argument("upstream", type=Path)
    ap.add_argument("out", type=Path)
    a = ap.parse_args()
    build(a.sources, a.upstream, a.out)
