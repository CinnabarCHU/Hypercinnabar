# ODP Leg 138 离线阅读与查询

将整包解压到同一目录。双击根目录的 [index.html](../index.html)，可逐章逐页打开出版方原件及现代重排本，还可以浏览八条已保存的实查示例。若 PDF 单独交付，将 ODP138_Modern.pdf 放在 index.html 旁；也可运行 `python latex/build.py --output ODP138_Modern.pdf`。以下命令在该根目录运行。查询端使用 Python 3.11+ 标准库和带 FTS5 的 SQLite。无需安装 OCR、科学绘图库，也无需下载原件或启动 Agent。

```sh
python api/leg138.py serve
```

浏览器访问 `http://127.0.0.1:8138/`。每个命令行端点均可用 `GET /api/<端点>?参数=值` 调用。查询无匹配时返回空数组及 `result_status=no_matching_records`。输入错误的 HTTP 响应码为 400。每次最多返回 1,000 项，默认 50 项，用 `next_offset` 翻页。历史端点按其原有分页规则工作，恰好整页时应再请求一次。

## 可直接核对的查询

```sh
# Site 846 站章含 organic carbon 的原行和校读块，原件链接带页码
python api/leg138.py search doc=IR11 'q=organic carbon' limit=3

# 第 1 页出版方全文、原换行及单独的校读文本
python api/leg138.py page-text doc=IR11 page=1
python api/leg138.py lines doc=IR11 page=1 limit=3
python api/leg138.py readings doc=IR11 page=1 limit=3

# 同一行样品的两次测定，2.33% 和 1.92%
python api/leg138.py value dataset=IR.carbonate_repeat_runs sample=IR09.T15:r001 field=carbonate_pct

# Site 846 船上 CARBON.846 首条数据，第4行，原报有机碳 1.58%
python api/leg138.py value dataset=SHIP.SITE_846.CHEM.CARBON.846 sample=138-846B-1H-1,104-106 field=organic_carbon_pct

# 取同一实验室标识 S93/1059 在两次发布中的 δ¹⁸O
python api/leg138.py value dataset=SR.C39.TABLE2.CD 'sample=844B-1H-1, 0-150' field=δ¹⁸O
python api/leg138.py value dataset=SR.C39.TABLE2.CORRECTED 'sample=844B-1H-1, 0-150' field=δ¹⁸O

# 保留刊值 a0.17、独立数字 0.17 和标注的非碳酸盐残余分析
python api/leg138.py value dataset=IR.ORGANIC_C 'sample=138-848-B-1H-1 145-150' field=organic_c_pct

# 整格校读前后的两个实存版本，及对应印刷页与框
python api/leg138.py smear cell_id=S845.P02.R034.C04 edition=baseline
python api/leg138.py smear cell_id=S845.P02.R034.C04 edition=current

# 区分数据重绘、原刊图形以及绘图用点；source_row 的含义随数据源而变
python api/leg138.py graphics doc=IR09 number=28
python api/leg138.py points doc=SR39 number=2 limit=3
python api/leg138.py photos view=links core_id=138-846B-30X
python api/leg138.py photos view=regions core_id=138-846B-30X limit=3

# 古位置按 GeoJSON 经度、纬度排列。返回来源、年龄和状态
python api/leg138.py geography site=846 age=5
python api/leg138.py media family=PANGAEA limit=2
python api/leg138.py media family=NOAA limit=2

# 以 JSON Lines 导出完整对象，可流式处理，不受分页上限影响
python api/leg138.py rows dataset=IR.ORGANIC_C --jsonl > carbon.jsonl
python api/leg138.py page-text doc=IR11 --jsonl > site846.jsonl
```

## 数据、版本与证据

| 请求 | 返回什么 |
|---|---|
| `documents`, `pages` | 文件 SHA-256、发布者 URL、出版角色；物理页序和可识别的印刷页码，含判断依据。 |
| `lines`, `readings`, `page-text` | 全部 100 个文件的出版方文字层、另存的有范围校读块、按页完整导出。几何坐标为未旋转 PDF 中的点，左上角为原点。 |
| `search` | 单行或校读块内的 FTS 词组；可用 `domain=lines` 或 `domain=readings`。跨原行词组可查 `page-text q=...`，同时尝试连接断行连字符。基底顺序为 PDF 文本对象顺序，复杂分栏、符号或原有文字层识别错误需要参考图版与校记。 |
| `collections`, `media` | 历史版注册科学集合，以及随盘文件、独立电子分发、后续研究库等。表头见媒体条目的 `header`；`family` 区分 PANGAEA、NOAA、原刊表、原始光谱、古年龄模型等。 |
| `rows`, `value`, `record-search` | 取明细行，或指定字段名、样品标签和版次。原文字串与空值保留。电子表的位置可以是文件行号、文件记录序号或出版页坐标。单位不足时返回 null 和列字典提示。 |
| `objects`, `graphics`, `points` | 源刊图、表与图注、可用图形版本、可访问的绘图输入。数字重绘与对纸面标记的提取分别记录。出版物坐标属于图页，绘图点的数值另有 `data_source` 与 `source_row`。 |
| `smear`, `photos` | 细胞格和样品整行，照片、标尺与光学区及 VCD 对应。阅读照片真色应使用原大小的光学区、板号与原 JPEG 哈希；公开缩图便于定位。 |
| `sites`, `plans`, `geography`, `rotation-stages` | 航前拟钻站位、实际站位、刊载古位置及旋转阶段。保留原有不完整行或争议标记。 |
| `items`, `ir-tables`, `print-cells`, `item-rows`, `sr-apparatus`, `sr-table-cells` 等 | 继承科学版的条目、校记和表格证据。完整端点清单在 [schema.json](schema.json)，历史参数说明在 [分支说明](../data/edition/UPSTREAM_README.md)。 |

`source_url` 识别原件。哈希标识所核对的字节版本。一个物理页的索引键为 `doc_id + pdf_page`，它可在 [现代版页码对照](../latex/page_map.csv) 中定位。没有可靠印刷页时该字段为空。`table_anchor` 只确定表头所在页；记录的实际数值证据还须看数字源的行号或对应表格版次。`chapter_context_only` 仅表示资料配属于该章。公开包只保存了索引的原始大件可据 [原件登记](../sources/documents.csv) 复核。

一次发布中的记录可用 `origin + dataset_id + ordinal` 寻址。样品标签用于寻找相关记录；符合重复查询的标签不构成实验身份合并。本配套目录保留原测、公式产物、均值、独立复测、校读与再发布的位置。SR39 表 2 的盘版有 197 行，发布方 2000 年勘误版有 2,472 行，同一实验室标识在两个发布中可能对应同一测定。两份均可直接导出。原刊有机碳表的负刊值、脚注和不同分析口径均保留。媒体分发集合与历史版集合可能描述相同材料，汇总研究应依据 DOI、版本、样品与处理环节选择输入。彩色照片中的标尺或背景和样品光学区有独立的坐标角色。

## 移植和重建

`data/corpus.sqlite` 的 `documents`、`pages`、`lines` 和 `readings` 是普通表。`data/science.sqlite` 是从本包 `data/edition` 重建的历史资料表与索引。`media/datasets.csv` 列出独立、压缩的 UTF-8 TSV 数据表。`plots/points.csv.gz`、`cores/smear_cells.csv.gz` 等也是可直接迁移的 CSV。SQLite 的全文索引可以重新生成；代理框架和向量数据库均为可选项。

```sh
# 原刊 PDF 按文档号命名，例如 IR11.pdf。仅此步依赖 PyMuPDF
python api/build_text.py --sources /path/to/original-pdfs
# 原库 844 个集合均可完全用随包文件重建
python api/prepare_edition.py --upstream data/edition --edition data/edition
# 根据当前页码对照和实查结果重建离线首页
python api/build_index.py
# 独立验收；只给查询器文本、数值和元数据
python validation/query.py
```

完整出版物及图件构建另见 [LaTeX 主文件](../latex/main.tex)，科学语言、采样单位与适用范围仍以各项的原刊和数据说明为准。
