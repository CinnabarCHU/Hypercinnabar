# Leg 138 随盘资料和独立电子刊本

本目录提供 4,711 个带表头的 UTF-8 TSV 数据流（gzip），共 1,798,001 个原刊或电子版本中的记录行。可在无网络、无 OCR、无专用数据库的环境读取。计数按发布物分别进行，同一样品在不同文件中多次出现，行数不能直接解释为独立样品数。

|来源与覆盖|可读数据流|数据行|
|---|---:|---:|
|IR 船上数据树，Sites 844–854|4,281|1,605,729|
|IR 配发的报告表格|179|16,723|
|SR 随卷数字表和出版社另发的订正表|66 + 1|124,288|
|PANGAEA 明确归属于相应章的发表数据|174|41,183|
|NOAA / WDC-A，Mix (2000-041)，SR17、43|10|10,078|

## 查找原文和数据

从 `datasets.csv` 按 `doc_id`、`object_label`、`family`、`site` 或 `dataset_id` 检索。通讯字段 `data_path` 指向数据流，`header` 指向字段名列表。两者都相对于本出版包顶层（即含 `media/` 的目录）。`source_url` 与 `source_sha256` 定位独立电子底本。包含 `source_line` 的表使用从 1 起算的底本物理行；多行记录保留首末行或分行索引。二进制数据的原始寻址详见 `evidence/ship/edition2/binary_color_byte_map.csv.gz`。CSV 注册表中的 ID 是该版本数据流的标识，不代表一条物理测量。列名大量沿用出版者用语；详细的单位、光谱校准、测井曲线字典和字段角色见 `evidence/ship`、`evidence/sr/field_roles.csv` 和各电子见证的文件头。

`doc_id` 是报告章，`pdf_page` 是从 1 起算的分章 PDF 页，`article_page` 是书册页。243 个 IR/SR 电子表有对应刊载图表的页码；Site 845 的随盘 T17、18、19 只有站章对应。测量系列一般只能定位到站章，不能据此推出它们是章中某一图的唯一输入。PANGAEA 标题自报的图表号仅在与对应章的图表号匹配时登记。

以下命令从本出版包顶层执行，返回 Site 846 原始报告表 10 的第一条有机碳结果及出处。无须下载整盘，也无须先导入数据库。

~~~python
import csv, gzip
from pathlib import Path
with open('media/datasets.csv', encoding='utf-8') as f:
    ds = next(r for r in csv.DictReader(f) if r['dataset_id'] == 'IR11.T10.companion')
with gzip.open(ds['data_path'], 'rt', encoding='utf-8') as f:
    row = next(csv.DictReader(f, delimiter='\t'))
print(row['reported_hole'], row['sample_label'], row['organic_c_pct'], row['source_line'])
# 846B 1H-1 104-106 1.58 6
print(ds['source_url'], ds['source_sha256'])
~~~

`members.csv` 清点 4,713 项官方电子分发文件，另有 174 个 PANGAEA 文本见证和 NOAA 的十个数据文件及一份说明。IR 船上光盘公开目录的 4,383 项共 503,989,804 字节（另计报告 TABLES）。其中含 5 个 Fortran 程序、3 个包含文件、说明文件和文件名翻译表。SR 清点含 6 段 QuickTime 和 51 份当时的播放器分发文件。大体积原字节保存在单独底本包，目录中给出地址、长度与校验值。该范围是公开目录和留存分发件；物理原盘的扇区、文件系统和发行时的全部载体副本仍待比对。

## 原始记录、解释层与校记

- 船上 GRAPE 的 DAT 保留同一取样位置的重复读数和两个原刊整数字段；FIN 是已平均、订正、平滑并赋予复合深度的产品。MCD 是拼接结果，MBS 是重定深度的结果。Site 846B 深度 0.03 m 的 DAT 开头三次刊值分别为 1.274、1.287、1.307 g/cm³；FIN 第一行保留公布均值 1.311 与校正值 1.221。对照须用整组原读数，不能仅平均所举三个例值。操作树、拼接控制点和样品身份另见 `lineage.csv` 以及 `evidence/ship/replay/grape_source_lines.csv.gz`。
- 3,803 个 REF 文件以原数据行的字串保存全部 124,873 × 511 个已校准的反射率百分数，共 63,810,103 个数值。像元到波长的关系按每份原头的校准式处理。原始探测器计数文件名出现在 REF 头内，公开树没有这些计数文件。TEN 和三波段 FIN 另存。Site 850 的两件 REF 缺少结束标记；Site 849 的一件 REF 行内航次、站号与目录冲突。重放脚本和差异表均保留这些情形。
- 65 份测井产品按各自的工具、参数与多物理行布局保存。空字段、`-999.25`、星号和源注释保留原义。SITE_844 原二进制色度文件的九组数组、字节位置及解读例外另存。间隙水的站章 TABLES 与 CHEM 数值或缺项可能不同，`water_distribution_differences.csv` 保留两侧源文件、行号和字串。SR 中仍有不能明确切分的刊行，数据流用 `reading_status=unresolved_field_layout` 标记，源字节、行号、校记与后续复核证据可独立读取。
- SR39 表 2 的随盘本只含 Site 844 的 197 行。出版社 2000-03-29 发布的替换文件含 11 站的 2,472 行。197 对原有行的深度、偏移量、MCD、年龄和两项同位素六项刊值逐项一致。原盘 `S93/ 790` 对新版 `S93/@790` 是需人工判断的实验室号异文；两条 CC 的大小写亦有变化。关联、原样标识和验证范围逐行列于 `evidence/sr/ch39_version_comparison.csv`。提取两版数据均直接读取各自已发布的表。
- `external/distributions.csv` 保留 PANGAEA 数据集 DOI、作者、许可、父系列及章 DOI。以 66 个 IR/SR 正文章 DOI 检索 DataCite，对 24 个显式关联的集合向下核对成员，获得 174 个有数据的文本见证。单纯引用某章的后续研究未归作该章数据；各次检索的成功、命中数均可查看 `external/search_coverage.csv`。该范围不能代表所有二次研究或全部外部资源。原 UTF-8 文本按字节 gzip 封装，保存丰富的参数、事件、单位与权利说明。`external/prior_witness_versions.csv` 单列前次校读使用的见证版本，并收存两份用于 SR15 参照的非本航次样品刊本。NOAA 文件保留作者数据分发件和说明，部分为后续年代或插值产品。SR17 的三份比较年代模型来自 Sites 677、607、704，站点列保留这些原站号。

## 可重跑的核对

标准库可完成全库校验与数据导出。光谱重放另需 NumPy，F77 重放需 GNU Fortran。验证报告在 `verification.json`。对所有 TSV 的行、列和表头逐一检查，并以内存逐行比较所有 63,810,103 个反射率数值与底本。重新编译五个历史程序，按原始数据再次运行；结果、光谱重新分箱检查、拼接行对应与所存重放报告一致。本次对 10 站的 117,469 行 MBS 输出在统一换行后逐字节一致。Site 854 可重算 3,596 行，分发树无可核对的 MBS。42 个孔的 DAT 到 FIN 流程仅 845A 在全部刊值上复现；其余 41 孔保留精确差异。

使用 FIN、拼接孔和区间可在 11 站找到 121,065 个 MCD 出版行的对应样品、深度、密度。844 的区间规则同时选出了未进入 MCD 的 157 行。REF 到 TEN 按样品与出现次序配对 122,305 行，比较 1,223,050 个波段均值，其中 1,183,331 个在 0.1 个百分点内。原始发布值、未配对的 2,568 个光谱行及 406 个 TEN 行均保留。

~~~bash
python media/tools/verify_media.py
python media/tools/check_splice_membership.py /path/to/disc/primary scratch/splice_replay
python media/tools/check_optics.py /path/to/disc/primary scratch/optics_replay
python media/tools/replay_grape.py /path/to/disc/primary scratch/fortran_replay
python media/tools/verify_media.py --archives /path/to/source-archives --disc /path/to/disc/primary --replays scratch
~~~

重建可使用 Hypercinnabar 的固定提交 `16c20bbcba8068627cf9379e6f4e7120c285c84b` 下的 `Leg138/`，配合本地保存的三个原始分发包。先运行 `build_media.py`，再运行两个独立外部来源收集器，最后生成关系与校记。抓取结果和真本请备份；在线查询随未来元数据改动而可能变化。现有成品是冻结版本，不依赖查询时的在线结果。

~~~bash
python media/tools/build_media.py --upstream /path/to/Hypercinnabar/Leg138 --archives /path/to/source-archives --scratch scratch/originals
python media/tools/fetch_external.py --upstream /path/to/Hypercinnabar/Leg138 --cache scratch/datacite
python media/tools/fetch_noaa.py --cache scratch/noaa
python media/tools/lineage.py --upstream /path/to/Hypercinnabar/Leg138
python media/tools/collate_erratum.py
~~~

|独立备份文件|字节|SHA-256|
|---|---:|---|
|ODP138_Sources_Shipboard_CD.zip|102,743,398|`0f94aba40a88ce1eab5fa06a62188e9167319ffc63f38ef19c19dbfa17f82773`|
|ODP138_Sources_SP_PR_IR.zip|154,033,216|`02f685f81ab6de9e5200bd8ed25fed026d2f4cf4792484c7c7b3ac141797599a`|
|ODP138_Sources_SR.zip|222,600,018|`713e0109d43193a5bd94542cb8918cd08d5a122fa93aa3f42d6aeab59de7ced6`|
