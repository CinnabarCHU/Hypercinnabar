# ODP Leg 138 数值重绘图版

这里收录 123 个有编号的图题，跨 136 个原刊 PDF 页。IR 有 78 个，SR 有 23 个，Preliminary Report 有 22 个。每张出版图均为带可选文本的矢量 PDF。三页并排核样见 [visual_proof.pdf](checks/visual_proof.pdf)。

|交付|用途|
|---|---|
|[manifest.csv](manifest.csv)|一个图题的每个续页各一行。含文献、PDF 文件内页、原图号、可重建范围、图件文件、数值来源。有可靠裁切框的条目列出原页左上为原点的 PDF 点坐标。|
|[points.csv.gz](points.csv.gz)|UTF-8 CSV，425,313 行绘图点、区间端点、平滑输入或图上读数。数值及单位均可直接读取，按 figure、panel、series 和 status 筛选。|
|[checks/point_counts.csv](checks/point_counts.csv)|按图、页和数值角色分项统计。|
|[checks/new_frame_comparison.csv](checks/new_frame_comparison.csv)|新增热导率图和 SR39 图 2–4 的原图墨迹距离，以及横向镜像对照统计。|
|[source/](source/)|数字输入、出图布局、桌面存档与来源校验值。分组目录同时保存对图中子集、单位、筛选和平滑选择的说明。|

98 个图题由数据覆盖其科学面板。25 个仅有部分面板或比较曲线可重建。科学面板有对应数值，也可能存在排版、插值、符号、取样或不同发行版的差异。每一条目的 scope 记录具体情况。138 个出图 PDF 中的另外两张是 SR39 图 2 的有色版本和早期光盘版本对照，均不占用另一个原刊图号。

## 查询与定位

`source_path` 和 `source_row` 联用。对于 `SITE_*/...` 或 `VOLUME/DATA/TABLES/...`，后者是发布文件从 1 起算的物理行号。对于 `SR.Cxx.TABLE...` 或 `SR.Cxx.APPENDIX...`，后者是该发行版的记录序号，保留独立测量和重复分析。对于 `plots/source/sr/c27_t1.csv`，定位为所校表的 PDF 文件内页/表内行号。PR 图上读数使用所在站点、`panel` 和 `mark` 共同定位。某些样品名在原表中仅有区段，此栏保留其记录粒度。

`x,y` 为实际图面坐标，`variable,value,unit` 是所指变量及其值。同一曲线的平滑、自变量换算、区间端点和原刊图上读数由 `status` 区分。对 SR39 图 3 的 Hole 848D，`value` 保留原表 δ¹³C，`y` 按图注减去 1.5‰。对于由平滑计算的 PR 轨，`value` 是显示值，追溯单次采集读数须访问所指的盘文件。数据行数还包括同一发布值在多个图中的使用，以及区间线段的两个端点。

读取 Site 846 的热导率曲线可用标准库：

```python
import csv, gzip

with gzip.open("plots/points.csv.gz", "rt", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["figure"] == "IR11.F40":
            print(r["sample"], r["y"], r["x"], r["source_path"], r["source_row"])
```

## 图件与原刊核对

* 11 幅 IR 热导率图采用各站发布表的 861 条记录。热导率与深度的文字数值已逐条对过原行。12 个孔面板共有 851 个离图框超过 2.5 PDF 点的值，其中 847 个的预测位置在原图墨迹 2 点以内。4 个偏离值均在 Site 849，原始表格的行号、记录与距离见 [thermal_outliers.csv](checks/thermal_outliers.csv)。原图靠右的物性和岩性单元柱，在 Site 844 和 845 的矢量重绘中留给原页核对。
* SR39 图 2–4 使用作者修订的 Table 2。图 2 的原刊图例缺少 848C 的符号，主图严格采用原刊十个图例站。原有符号、线型、图例行列尽量复现，有色对照另外区分这批数据。图 3 按原处的三个年龄窗作图。图 4 按原图去掉 Site 848 和 Site 845 基底四条超出图幅的测量。所有发行值仍随表保存。
* IR 孔隙水和碳酸盐/有机碳图有逐点尺度与墨迹核验。IR 沉积速率按成对控制点和刊列区间值绘制，原曲线与发行表不合之处见 depth/observations.csv。SR15 的高斯权重与 SR35 的五点窗口通过各自的代码和验证文件保留。
* PR 综合柱的 GRAPE、磁化率、反射率来自 33 组数值输入。225,583 条输入已与发布文件逐值核对。6,433 个连续行范围足以把数组元素定位到原始文件、行、孔、岩芯、分段和拼接区间。性质不同的三个光谱波段使用原刊灰度线样。对部分光谱和磁化率轨，20 点滤波核系编辑重建。PR 的地层解释列及 IR11 图 7 缺失的独立轨道仍须回查原图。
* 墨迹距离只能判断数据预测位置附近是否有印刷内容。密集多曲线面板中，多条曲线可能落在同一位置。新核样同时记录镜像坐标对照；原有各类图的检查遵照其分组文件所载测试方法。

图形保留原稿的上下轴、深度方向、分面顺序及符号线型。字体采用与印刷角色相应的 Helvetica/Times、Liberation 或 DejaVu 字体；没有把现代替代字体当作原刊字模。黑白扫描不能唯一反推出原始颜色，单独的有色对照注明了编辑配色。

## 重新生成

以下命令在研究库的根目录运行。常规重建完全离线，原出版 PDF 仅用于复核。运行环境为 Python 3.12，依赖 NumPy、Matplotlib、ReportLab、PyMuPDF、Pillow。墨迹距离核验另用 SciPy。字体需安装 Liberation Sans/Serif，Matplotlib 自带 DejaVu。

```bash
python plots/build.py all
python plots/points.py
```

提供原刊 PDF 和原始盘目录后，还可重做逐源核验和三页核样：

```bash
python plots/check_frames.py /path/to/report-pdfs
python plots/proof.py /path/to/report-pdfs
python plots/pr_line_map.py /path/to/shipboard-disc
python plots/source/thermal/verify_native.py /path/to/TABLES
```

`report-pdfs` 应含 IR09.pdf 至 IR19.pdf 以及 SR39.pdf。`shipboard-disc` 下应含 SITE_844 至 SITE_854。热导率 `TABLES` 下应含 CHAP_9 至 CHAP_19。原图版和发行版出处保存在主库 sources/documents.csv 及各组 manifest 或 axes.json。沿用的制图程序来自 Hypercinnabar 的 odp-leg138 分支，基线提交 16c20bbcba8068627cf9379e6f4e7120c285c84b，代码许可证 AGPL-3.0 随 source/LICENSE 保存。
