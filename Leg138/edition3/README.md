# ODP Leg 138 · 校读资料与出版源文件

本目录保存东赤道太平洋 Leg 138 第三版的轻量公开材料，覆盖科学计划、初报、初始报告及科学成果四个系列。100 份原件含 2,542 个物理页，现代排印本共 3,464 页。每份原件有出版方地址、页数和文件哈希。[出版方原件目录](sources/documents.csv)

**从源码开始阅读**：[主 TeX](latex/main.tex) · [版式定义](latex/layout.tex) · [Site 845 涂片整表](latex/smears/IRSmear845-002.tex) · [SR 第 39 章](latex/generated/SR39.tex) · [全部 130 份 TeX 文件及校验值](TeX.md)。完整章节源码保存在八个分组包中，26 张涂片矩阵在 publication-registers 包。具体到每个文件的包名、路径、大小及 SHA-256 可以从 [tex_files.csv](tex_files.csv) 读取。

**核对一个例子**：SR39 图 2 的[绘图代码](plots/source/sr39f2/draw.py)、[逐点数据](plots/source/sr39f2/figure2-points.csv.gz)及[选点依据](plots/source/sr39f2/selection.json)按图维护。SR39 表 2 原随盘分发有 197 行，出版社的勘误版有 2,472 行。[原随盘表](plots/source/sr39f2/table2-cd.tsv.gz) · [勘误表](plots/source/sr39f2/table2-corrected.tsv.gz) · [出版方勘误记录](sources/errata.csv)

在本目录运行以下命令。唯一依赖是 Python 3.9+ 标准库。默认在当前版本目录还原原始路径，可用 `--output` 指定另一个目录。已有同名文件若字节不同，解包程序会报告位置。

```sh
python unpack.py --list
python unpack.py --verify
python unpack.py tex-sr31-40 publication-registers
python unpack.py
```

[17 个公开包](packages.csv)同时提供图表与数据源登记、绘图输入、已登记报告配套表、涂片数据，以及部分随盘仪器文件。大型依赖分开分发。复编全卷 PDF 需备齐完整的 ODP138_LaTeX_Source.zip（含字体和矢量图等资源），执行 `python latex/build.py --output ODP138_Modern.pdf`。运行全量离线 API 需解压 ODP138_Research_Corpus.zip，执行 `python api/leg138.py serve`。各成品的大小与 SHA-256 见[成品指纹](distribution_artifacts.csv)。[排印验收](validation/publication.json) · [独立编译核验](validation/reproducibility.json) · [无 OCR 数据检索验收](validation/query.json)

完整资料库中的 493,600 行源文字带页面位置，1,513 个校读块分布于 153 页。查询或汇总科学数据时，应保留原测、重复测定、计算产物与后续分发之间的区别。出版方线条的矢量描摹与由科学数据绘制的图有单独的清单和生成方式。[数据接口说明](api/README.md) · [图件来源](plots/manifest.csv)

较大的维护包以有序 Git 文件分段存放。直接运行 `unpack.py` 会依次校验每段和重组后的原 ZIP，分段清单见 [package_parts.csv](package_parts.csv)。
