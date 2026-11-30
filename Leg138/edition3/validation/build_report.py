"""Build the standalone Chinese acceptance report from publisher evidence and the verified PDF.

From the edition root:
  python validation/build_report.py --sources originals --modern ODP138_Modern.pdf \
      --board originals/846A1H.pdf --output ODP138_Acceptance.html
A preserved publisher archive can also be passed as --board instead of the board PDF.
"""

import argparse
import base64
import csv
import gzip
import hashlib
import html
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

import fitz
from PIL import Image, ImageDraw
from publication import audit, column_x

ROOT = Path(__file__).resolve().parents[1]


def records(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def raster(page, rect, zoom):
    pix = page.get_pixmap(
        matrix=fitz.Matrix(zoom, zoom), clip=rect, colorspace=fitz.csRGB, alpha=False
    )
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def uri(im, wide=1040, quality=89, lossless=False):
    if lossless:
        raw = io.BytesIO()
        im.save(raw, "PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(raw.getvalue()).decode(
            "ascii"
        )
    im = im.copy()
    im.thumbnail((wide, wide * 2), Image.Resampling.LANCZOS)
    raw = io.BytesIO()
    im.save(raw, "WEBP", quality=quality, method=5)
    return "data:image/webp;base64," + base64.b64encode(raw.getvalue()).decode("ascii")


def specimen(sources, provided):
    if provided is None:
        for name in ("846A1H.pdf", "846A1H.PDF"):
            if (sources / name).exists():
                provided = sources / name
                break
    if provided is None:
        raise FileNotFoundError(
            "Provide --board 846A1H.pdf (or the preserved core-plates ZIP)."
        )
    if provided.suffix.lower() == ".zip":
        with zipfile.ZipFile(provided) as zz:
            member = next(
                n for n in zz.namelist() if n.split("/")[-1].upper() == "846A1H.PDF"
            )
            raw = zz.read(member)
    else:
        raw = provided.read_bytes()
    folder = ROOT / "sources/photos"
    source = next(
        r for r in records(folder / "manifest.csv") if r["core_id"] == "846A1H"
    )
    assert sha(raw) == source["pdf_sha256"]
    with fitz.open(stream=raw, filetype="pdf") as d:
        optical = d.extract_image(int(source["jpeg_xref"]))["image"]
    assert sha(optical) == source["jpeg_sha256"]
    im = Image.open(io.BytesIO(optical)).convert("RGB")
    colors = {"printed_ruler": "#137ca0", "sediment_candidate": "#b85426"}
    detail = {}
    native = {}
    marked = im.copy()
    draw = ImageDraw.Draw(marked)
    checks = {r["roi_id"]: r for r in records(folder / "roi_rgb_checksums.csv.gz")}
    for r in records(folder / "regions.csv.gz"):
        role = r["role"]
        if r["core_id"] != "846A1H" or role not in colors or role in native:
            continue
        x, y, X, Y = map(
            int,
            [
                r[k]
                for k in (
                    "left_px",
                    "top_px",
                    "right_px_exclusive",
                    "bottom_px_exclusive",
                )
            ],
        )
        patch = im.crop((x, y, X, Y))
        assert sha(patch.tobytes()) == checks[r["roi_id"]]["native_decoded_rgb_sha256"]
        # Select the same native vertical interval so the two enlarged strips can be compared.
        top, bottom = 600, 1250
        assert y <= top < bottom <= Y
        detail[role] = im.crop((x, top, X, bottom))
        draw.rectangle(
            (x - 4, top - 4, X + 3, bottom + 3), outline=colors[role], width=8
        )
        native[role] = (r, x, X)
    assert len(native) == 2
    return marked, detail, source


def marked_cell(page, extent, box):
    zoom = 3.5
    image = raster(page, extent, zoom)
    x0, y0, x1, y1 = box
    ImageDraw.Draw(image).rectangle(
        (
            (x0 - extent.x0) * zoom,
            (y0 - extent.y0) * zoom,
            (x1 - extent.x0) * zoom,
            (y1 - extent.y0) * zoom,
        ),
        outline="#aa4526",
        width=2,
    )
    return image


def cell_proofs(source_path, modern, cross):
    cell = next(
        r
        for r in records(ROOT / "cores/smear_cells.csv.gz")
        if r["cell_id"] == "S845.P02.R034.C04"
    )
    assert sha(source_path.read_bytes()) == cell["source_sha256"]
    b = fitz.Rect(*[float(cell[n + "_pt"]) for n in ["x0", "y0", "x1", "y1"]])
    rows = records(ROOT / "cores/pages.csv")
    sheet = next(r for r in rows if r["site"] == "845" and r["pdf_page"] == "2")
    src_extent = fitz.Rect(
        float(sheet["body_left_pt"]) - 4, b.y0 - 12, b.x1 + 52, b.y1 + 12
    )
    with fitz.open(source_path) as doc:
        original = marked_cell(doc[1], src_extent, b)
    pg = modern[int(cross["modern_first"]) - 1]
    spans = [
        s
        for blk in pg.get_text(
            "dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES
        )["blocks"]
        for line in blk.get("lines", [])
        for s in line["spans"]
    ]
    head = next(s for s in spans if s["text"] == "Smear-slide summary (%)")
    dx, dy = head["origin"][0] - 13, head["origin"][1] - 13
    cy = dy + 148.6 + (int(cell["page_row"]) - 1) * 11.4
    col = int(cell["column_ordinal"])
    b = fitz.Rect(dx + column_x(col), cy - 8.6, dx + column_x(col + 1), cy + 2.5)
    located = [s for s in spans if b.contains(fitz.Point(*s["origin"]))]
    assert "".join(s["text"] for s in located) == cell["edition_reading"] == "-"
    current = marked_cell(pg, fitz.Rect(dx + 9, cy - 20, dx + 244, cy + 15), b)
    return cell, original, current


def fig(im, title, caption, cls="", download=""):
    if download:
        caption += f'<br><a download="{html.escape(download)}" class="download">下载无损 RGB 裁切</a>'
    return f'<figure class="{cls}"><button class="enlarge" aria-label="放大 · {html.escape(title)}"><img src="{uri(im,lossless=bool(download))}" alt="{html.escape(title)}" loading="lazy"></button><figcaption><b>{title}</b>{caption}</figcaption></figure>'


def link(url, label):
    return (
        '<a href="' + html.escape(url, quote=True) + '">' + html.escape(label) + "</a>"
    )


def table(rows):
    return (
        "<table><thead><tr><th>核验对象</th><th>覆盖范围</th><th>可以据此判断什么</th></tr></thead><tbody>"
        + "".join(f"<tr><th>{a}</th><td>{b}</td><td>{c}</td></tr>" for a, b, c in rows)
        + "</tbody></table>"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--board", type=Path)
    parser.add_argument("--modern", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("ODP138_Acceptance.html"))
    parser.add_argument(
        "--verified",
        type=Path,
        help="Reuse the publication audit only if its full PDF SHA-256 matches",
    )
    args = parser.parse_args()
    src = args.sources
    edition = fitz.open(args.modern)
    modern_digest = hashlib.file_digest(args.modern.open("rb"), "sha256").hexdigest()
    if args.verified:
        report = load(args.verified)
        assert report["sha256"] == modern_digest
    else:
        report = audit(args.modern)
    matrix = report["smear_pdf_cell_comparison"]
    assert (
        matrix["cells"] == 25194
        and matrix["differences"] == 0
        and not report["url_errors"]
    )
    assert report["individual_bitmaps_covering_95pct_of_any_output_page"] == 0
    pages = {
        (r["doc_id"], r["pdf_page"]): r for r in records(ROOT / "latex/page_map.csv")
    }
    sc = pages["SR39", "4"]
    sm = pages["IRSmear845", "2"]
    q = load(ROOT / "plots/source/sr39f2/selection.json")
    chapter = src / "SR39.pdf"
    assert sha(chapter.read_bytes()) == sc["source_sha256"]
    with fitz.open(chapter) as d:
        original = raster(d[3], fitz.Rect(q["source_print_bbox_top_left_pt"]), 2.1)
    versions = [
        (
            "原刊图 2",
            "原始报告第 800 页。现代本第 3249 页另附原印墨迹的矢量描摹。",
            original,
        )
    ]
    stamps = [
        (
            "更正表 · 黑白重绘",
            "主图采用更正表和原图例所列的十个站。坐标框、上下两排图例和点符尽量依原刊。",
            "SR39_Figure2.pdf",
        ),
        (
            "更正表 · 编辑设色",
            "另以颜色区分站点。图例的 848C¹ 表示额外纳入 14 条无原刊图例符号的记录。",
            "SR39_Figure2_colour.pdf",
        ),
        (
            "旧光盘 · 版本对照",
            "原随盘表共 197 行。以同一画幅显示它能够支持的数据，缺失系列仍然可见。",
            "SR39_Figure2_cd.pdf",
        ),
    ]
    placements = {
        Path(t["asset"]).name: t
        for t in records(ROOT / "latex/placements.csv")
        if t["doc_id"] == "SR39" and t["pdf_page"] == "4"
    }
    for name, caption, file in stamps:
        placement = placements[file]
        page = edition[int(placement["modern_page"]) - 1]
        bbox = fitz.Rect(json.loads(placement["modern_box"]))
        # The screenshot comes from the finished artifact, including real output geometry.
        versions.append((name, caption, raster(page, bbox, 2.35)))
    duplicate = [
        r
        for r in records(ROOT / "plots/source/sr39f2/figure2-points.csv.gz")
        if r["sample"] == "844B-4H-3,0-150" and r["age_ma"] == "1.8729"
    ]
    assert {(r["laboratory_id"], r["d13c"]) for r in duplicate} == {
        ("S93/1076", "-1.15"),
        ("S93/1111", "0.70"),
    }
    cell, old, new = cell_proofs(src / "IRSmear845.pdf", edition, sm)
    marked, regions, photo = specimen(src, args.board)
    g = load(ROOT / "graphics/coverage.json")
    ng = g["numbered_figure_occurrences"]
    fg = g["numbered_figure_geometry"]
    human = fg["visual_confirmed"] + fg["visual_confirmed_new"]
    nm = g["numbered_figure_methods"]
    v = sum(n for k, n in nm.items() if k.endswith("_vectors"))
    plots = records(ROOT / "plots/manifest.csv")
    ph = Counter(r["method"] for r in plots)
    nfig = len({r["figure"] for r in plots})
    caps = load(ROOT / "validation/table_coverage.json")
    auditrows = [
        (
            "正文校读",
            f"153 / {len(pages):,} 个来源页",
            "153 页有明确范围的逐行影像校读，含 Site 846 站章正文及选定 SR 章的正文和图注。其他页的文本层也支持直接查询，局部孔摘要核读另计。",
        ),
        (
            "据数据重绘",
            f'{nfig} / {g["numbered_figures"]:,} 个原图号',
            f'对应 {len(plots)} 次图页出现。{ph["data_redraw"]} 次完整重绘，{ph["partial_data_redraw"]} 次只覆盖部分面板、数据系列或图层。',
        ),
        (
            "印刷外观",
            f"{ng:,} 次图页出现",
            f"{v:,} 次用矢量路径保留墨迹，{ng-v} 次用缩略图。两种制品可用于对照图例和印刷布局；提取测量值应访问数据表。",
        ),
        (
            "原图边界",
            f"{human} 人工 / {ng-human:,} 机器",
            "这是原刊图框的位置核验。机器候选框保留独立标签，可逐个回查对应页。",
        ),
        (
            "表格目录",
            f'{caps["distinct_ids_in_union"]} 个表号',
            f'{caps["ids_with_print_occurrence"]} 个表号有原刊页定位，共 {caps["print_occurrences"]} 次出现；{caps["distinct_table_ids_with_official_electronic_distribution"]} 个有关联的官方电子分发；{caps["table_ids_with_typeset_reading"]} 个有现代排版表。以上类别可重叠。',
        ),
        (
            "涂片表格输出",
            f'{matrix["pages"]} 页 / {matrix["cells"]:,} 格',
            f'从现代 PDF 的实际字形按行、列读取，与当前校读版本逐格比较，差异 {matrix["differences"]}。原刊辨字的可靠性另由各格的证据状态表示。',
        ),
    ]
    collected = load(ROOT / "validation/query.json")["counts"]
    bysite = q["selection_counts"]
    header = f"""<header><div class="wrap"><p class="eyebrow">Ocean Drilling Program · Leg 138</p><h1>第 138 航次复原版<span>验收对照</span></h1>
<p class="intro">从一张同位素图、一个涂片单元格和一块岩芯原板，核对来源、编辑决定和最终出版结果。图像已嵌入本页，点击可放大。</p>
<nav aria-label="本页导航"><a href="#isotope">同位素图</a><a href="#cell">涂片单元格</a><a href="#board">岩芯原板</a><a href="#coverage">覆盖与验收</a></nav></div></header>"""
    sample = (
        f'<section id="isotope"><h2>SR 第 39 章 · 全岩碳同位素</h2><p>图 2 以年龄（Ma）为横轴、全岩 δ¹³C 为纵轴。更正表含 {q["corrected_table_rows"]:,} 行。按刊载图例筛选出 {bysite["legend_series"]:,} 行，其中 {q["outside_frame_in_legend_series"]} 行超出原图坐标范围；图注排除 Hole 848D 的 {bysite["caption_excludes_848D"]} 行。连接线、点符的形状和大小是视觉近似。</p><div class="grid plots">'
        + "".join(fig(im, n, c) for n, c, im in versions)
        + '</div><p class="locator">原刊 SR39，第 4 个 PDF 页，印刷页 800 · '
        + link(
            "ODP138_Modern.pdf#page=" + sc["modern_first"],
            f"现代本第 {sc['modern_first']}–{sc['modern_last']} 页",
        )
        + " · "
        + link(q["paper_url"], "原刊")
        + " · "
        + link(q["corrected_url"], "出版方更正表")
        + "</p><aside><b>同一样品的两次测量，怎样连线？</b><p>844B-4H-3，0–150 cm 在 1.8729 Ma 有两条独立实验记录。S93/1076 为 −1.15‰，落在原图纵轴下界之外；S93/1111 为 +0.70‰。逐行连线会画出原刊没有的长竖线。本版在同龄复测及出框点处断线，两条测量及其原值都保留在表中。</p></aside></section>"
    )
    sample += (
        f'<section id="cell"><h2>Site 845 · 一格砂含量的横线</h2><p>样品 <code>{cell["sample_key"]}</code>，单元格 <code>{cell["cell_id"]}</code>，字段为砂含量（%）。原 PDF 文本层给出 <code>J -</code>。对照刻印图像，当前读数保存为横线 <code>-</code>，原读数和依据均可回查。横线保留为刊载符号。</p><div class="grid cellgrid">'
        + fig(old, "原刊局部", "框内为被校读单元格；相邻样品行保留作定位参照。")
        + fig(
            new, "现代 PDF 实际排字", "同一行列从成品 PDF 中截取，当前导出字符为 “-”。"
        )
        + '</div><p class="locator">IR 涂片表，原刊印刷页 666 · '
        + link(
            "ODP138_Modern.pdf#page=" + sm["modern_first"],
            f"现代本第 {sm['modern_first']} 页",
        )
        + " · "
        + link(cell["source_url"], "原刊")
        + "</p></section>"
    )
    sample += (
        '<section id="board"><h2>Site 846 · 岩芯原板与独立标尺</h2><p>846A1H 的独立彩色分发件内嵌一张 1,425 × 2,700 像素的 RGB 照片。蓝框定位标尺，橙框定位第 1 槽沉积物候选区。两条局部图取自同一原生纵向范围，可直接下载原始分辨率、无损编码的 RGB 裁切。</p><div class="boardgrid">'
        + fig(marked, "原板缩略图", "彩色原板保留标尺、套管和背景。", "board")
        + fig(
            regions["printed_ruler"],
            "独立标尺",
            "原图 x = [255, 365)，y = [600, 1250)。",
            "strip",
            "846A1H-ruler-y600-1250.png",
        )
        + fig(
            regions["sediment_candidate"],
            "沉积物候选区",
            "原图 x = [400, 485)，y = [600, 1250)。",
            "strip",
            "846A1H-sediment-candidate-y600-1250.png",
        )
        + '</div><p class="locator">全尺寸标尺和沉积物候选区分别保存原生坐标与 RGB 校验值。定量工作可按区域导出无损 PNG；绝对色度仍需独立校准。 · '
        + link(photo["source_url"], "出版方彩色原板")
        + "</p></section>"
    )
    sample += (
        '<section id="coverage"><h2>覆盖范围与成品核验</h2>'
        + table(auditrows)
        + f'<p>{report["source_documents"]} 份官方文件、{len(pages):,} 个源页已登记。查询库可直接读取 {collected["lines"]:,} 条文本行以及数据记录。现代 PDF 包含 {report["pdf_pages"]:,} 页和 {report["bookmarks"]:,} 个书签。已在成品中检验全部 {report["source_leaves_with_exact_publisher_URI_and_digest"]:,} 个源页与出版方地址的对应关系，未发现覆盖整页 95% 以上的单幅位图。</p><details><summary>当前出版物 SHA-256</summary><code>{modern_digest}</code></details></section>'
    )
    output = DOCUMENT.replace("<!--HEADER-->", header).replace("<!--CONTENT-->", sample)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(output, encoding="utf-8")
    assert args.output.stat().st_size < 2_000_000, args.output.stat().st_size
    print(
        args.output,
        args.output.stat().st_size,
        "bytes",
        report["pdf_pages"],
        "pages",
        matrix,
    )


DOCUMENT = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>ODP 第 138 航次 · 复原版验收对照</title><style>
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;color:#1c302e;background:#f5f3ed;font:16px/1.72 system-ui,"PingFang SC","Microsoft YaHei",sans-serif}
.wrap,main{max-width:1040px;margin:auto;padding-inline:clamp(20px,5vw,56px)}header{background:#142e32;color:#f4f2e9;border-bottom:5px solid #a8643a}header .wrap{padding-block:44px 28px}
.eyebrow{margin:0 0 12px;font:600 13px/1.3 system-ui,sans-serif;letter-spacing:.1em;color:#bfd5c9}h1,h2{font-family:ui-serif,"Noto Serif CJK SC","Songti SC",serif;letter-spacing:-.025em}
h1{font-size:clamp(34px,5.8vw,64px);line-height:1.18;margin:0}h1 span{display:inline-block;margin-left:.3em;font-size:.66em;font-weight:500;color:#d3dfce}
.intro{font-size:17px;max-width:740px;margin:18px 0 20px}nav{display:flex;flex-wrap:wrap;gap:8px 23px}nav a{color:#f6eada;text-decoration:none;border-bottom:1px solid #a5b9ae}
main{padding-block:4px 45px}section{padding:30px 0 25px;border-bottom:1px solid #b8c2b9}h2{font-size:clamp(25px,3.25vw,35px);margin:0 0 7px;line-height:1.32}p{margin:10px 0 18px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px 18px;margin-top:20px}
figure{margin:0;background:#fbfaf6;min-width:0;border:1px solid #c6c9bf}figure button{display:block;width:100%;margin:0;padding:0;background:#fff;border:0;cursor:zoom-in;color:inherit}
figure button:focus-visible,dialog button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid #af5f32;outline-offset:2px}button img{display:block;width:100%;height:auto}.plots img{aspect-ratio:508/432;object-fit:contain}
figcaption{min-height:76px;padding:10px 13px 13px;font-size:14px;line-height:1.5;border-top:1px solid #dce0d6;color:#344e4b}figcaption b{display:block;font-size:16px;color:#173c39;margin-bottom:3px}
.locator{font-size:13px;color:#52635d;margin:16px 0 0}.locator a,a{color:#175259;text-underline-offset:3px}.boardgrid{display:grid;grid-template-columns:1.2fr .85fr .85fr;gap:14px}.boardgrid button{height:300px;background:#f0f0e9}.boardgrid img{object-fit:contain;width:100%;height:100%}.cellgrid button{height:115px}.cellgrid img{height:100%;object-fit:contain}
code{font: .9em/1.6 ui-monospace,"SFMono-Regular",Consolas,monospace;overflow-wrap:anywhere}details{padding:8px 12px;background:#e9ece3}summary{cursor:pointer}details code{display:block;margin-top:8px}
aside{padding:12px 16px;background:#e7ece3;border-left:3px solid #577565;font-size:15px}aside p{margin:3px 0}table{width:100%;border-collapse:collapse;font-size:14px;margin-block:17px;line-height:1.55}th,td{border-bottom:1px solid #c4cdc2;padding:10px 9px;text-align:left;vertical-align:top}thead{background:#e4e9e0}tbody th{width:16%}td:nth-child(2){width:22%;font-weight:650;font-variant-numeric:tabular-nums}
dialog{border:0;padding:0;max-width:min(96vw,1200px);max-height:95vh;background:#f8f7f1;color:#19332f;box-shadow:0 15px 60px #112a3699}dialog::backdrop{background:#112528bd}.viewer-head{display:flex;align-items:center;justify-content:space-between;gap:24px;padding:8px 13px}.viewer-head button{border:1px solid #96a39e;background:white;color:#192f2f;font:inherit;padding:3px 13px;cursor:pointer}dialog img{display:block;max-width:94vw;max-height:82vh;object-fit:contain;margin:0 auto;background:white}
@media(max-width:600px){header .wrap{padding-block:32px 24px}.grid{grid-template-columns:1fr;gap:12px}.boardgrid{grid-template-columns:1fr 1fr}.board{grid-column:1/-1}.boardgrid button{height:200px}figcaption{min-height:0}.cellgrid button{height:86px}th,td{padding:7px 4px}tbody th{width:17%}td:nth-child(2){width:27%}}
@media print{body{background:white;color:black}.wrap,main{max-width:none;padding-inline:0}header{background:white;color:black;border:0}header .wrap{padding:0}.eyebrow,h1 span{color:#444}nav,dialog{display:none}section{break-inside:auto}figure,tr{break-inside:avoid}.plots img{max-height:7cm}.boardgrid button{height:4.2cm}}
</style></head><body><!--HEADER--><main><!--CONTENT--></main><dialog aria-labelledby="viewer-title"><div class="viewer-head"><b id="viewer-title"></b><button type="button" aria-label="关闭放大图">关闭</button></div><img alt=""></dialog>
<script>for(const a of document.querySelectorAll('.download')){a.href=a.closest('figure').querySelector('img').src}const d=document.querySelector('dialog'),big=d.querySelector('img'),label=document.querySelector('#viewer-title');for(const b of document.querySelectorAll('.enlarge')){b.onclick=()=>{const im=b.querySelector('img');big.src=im.src;big.alt=im.alt;label.textContent=im.alt;d.showModal()}}d.querySelector('button').onclick=()=>d.close();d.addEventListener('click',e=>{if(e.target===d)d.close()});</script></body></html>"""
if __name__ == "__main__":
    main()
