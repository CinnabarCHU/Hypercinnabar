# Newark 本地试验数据：Acycle 3.1.1 / Harness 0.7.2

这是 Acycle 官方的 Late Triassic Newark Depth Rank 示例，供你在已有轻量包中试验。原始 TXT 逐字节保留，没有插值、滤波或重新排版。历史参考结果单独列在 `HISTORICAL_REFERENCE.md` 中，供完成本次试验后比较。

| 内容 | 含义 |
| --- | --- |
| 第 1 列 | 剖面深度，单位 m；不是湖水水深或年龄 |
| 第 2 列 | Depth Rank，湖相深度等级代理指标，无量纲；不是第二个深度坐标 |
| 行数 | 2,344；无表头，两列数字 |
| 深度范围 | 0–1999.60992 m |
| 采样间隔 | 0.85344 m |
| 原始文件大小 | 39,218 bytes |
| SHA-256 | `1cd82c19c0de98a8c4d6f09d3af1fdb3ff2e07fe93c3ee241102dd75e4b65ac2` |

行数与文件结构在交付前核对；深度范围、间隔和单位沿用既有 MATLAB 元数据及上游示例标注。`recipe.json` 是可检查的演示方案，不是计算完成证明。

## 最快开始

在官方 Harness 新建 **Acycle MATLAB** 会话，把 `Example-LateTriassicNewarkDepthRank.txt` 拖进去，再复制 `PROMPTS.zh-CN.md` 的第一段。请上传 TXT 本身，而不是整个 ZIP。轻量包的原生附件工具会把文件原样导入它配置的研究目录。

也可把本文件夹复制到安装器配置的 `workspace/` 内。例如保存为 `workspace/Newark_Demo/`，便可使用 `./Newark_Demo/Example-LateTriassicNewarkDepthRank.txt`。若用这条路径，请把提示词中的“附件”换成它，并将 `PROMPTS.zh-CN.md` 的文字直接粘贴给模型。图形窗口联动仍通过 `Open-Acycle.command` 启动。

原 0.7.2-1 轻量包其实也有这份数据：

`runtime/acycle/upstream/acycle/data/Examples/Example-LateTriassicNewarkDepthRank.txt`

它没有自动出现在研究目录，是这次另行交付的原因。新版和小补丁会将这个试验文件夹放进当前配置的研究目录。

## 先检查能否分析，再做完整演示

第一段提示词只做深度域诊断，便于确认 MATLAB、工具和图像返回正常。第二段提供完整方案，逐步完成 Interpolation Pro → 深度 MTM/EvoFFT/滤波 → COCO/eCOCO → 405 kyr 相对时间轴 → 原始代理指标的时间域诊断。后续可只改变 eCOCO 窗口并与原结果比较。

完整方案沿用之前公开 Newark 演示的数值设置：LOWESS 35%，速率搜索 5–25 cm/kyr，步长 1，210 Ma 轨道目标近似，19 次模拟、seed=1，48–80 m Gaussian 滤波，连续峰间隔 405 kyr。所有这些都是明示的演示选择，不是从这份数据先验已知的真值。

- 210 Ma 不对应文件中每一行的实测年龄。
- 19 次模拟的最小可得 p 为 0.05，不能据此宣称 p < 0.05。
- 405 kyr 调谐后的相应谱峰不能独立验证同一个调谐假设。
- 这不是 Li 等（2018）历史算法及论文图件的逐参数复现，现代 Adaptive/Spearman 配置与历史实现有区别。
- 本方案使用 Acycle 的 MATLAB 实现；若某步失败，应保留报错并检查后再继续。

模型不需要实时上网即可按随包方案试验。`SOURCES.md` 提供原始来源和文献链接，便于后续核查；本包不安装任何额外 skill。若要检查旧排练的结果，可在完成本次分析后再打开 `HISTORICAL_REFERENCE.md`，避免把旧数值当作本次分析的目标。

## 关于联网

0.7.2-1 的 Acycle 预设漏挂了官方 `web_search` / `web_fetch` 工具。模型 API 能回复与能否搜索网页是两件事。0.7.2-2 将这两个官方工具加入 Acycle 预设，复用官方 App 已有的搜索、抓取后端及其凭据设置。

更新后请新建会话。旧会话可能继续保留建立时的工具集合。可先要求读取 `https://acycle.org/` 的页面标题，再要求搜索 Acycle Newark 示例，并检查是否真的出现相应工具调用。网页抓取与搜索分别验证：前者通常可匿名，后者仍取决于官方搜索提供方是否配置了可用凭据。仅有某个第三方聊天模型的 API key，不保证搜索服务也已配置。

本次交付核对文件、方案与工具接入，不声称已在你的电脑重新跑完 Newark 数值分析。
