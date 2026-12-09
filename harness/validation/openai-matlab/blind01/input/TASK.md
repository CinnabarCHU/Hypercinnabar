# Acycle 盲测 01｜谱峰换了，是沉积速率变了吗？

**使用方法：** 新建一个空的 Harness Workspace 和 Session，将同目录的两份 CSV 作为附件导入，把下方“给模型的任务”整段发给模型。无需打开网页。不需要把评分包放进 Workspace。

## 给模型的任务

附件 Section_A.csv 和 Section_B.csv 是两条**彼此独立的合成剖面**。每份文件无表头，第一列是从底向上累计的厚度 z（m），第二列是无量纲 proxy。均从 0 到 144 m，每 0.1 m 一条观测。时间定义为自剖面底部以来经过的时间，向上增加，t(0)=0。

实验给定两种在时间域稳定的强迫，周期分别为 100 和 41 kyr。它们在 proxy 中的振幅可以各自随层位改变；记录还有噪声和与这两种强迫无关的背景成分。每条剖面独立考虑两个备选模型：恒定沉积速率，或者只有一次速率改变、界面两侧各自恒速。时间连续，无 hiatus。候选速率范围为 3–32 cm/kyr。两份文件分别判断，两种模型的数量没有约束。

请用 Acycle Harness 的 MATLAB 工具回答：

1. 哪个模型更能解释每条记录？给出下部和上部的沉积速率（cm/kyr）。若支持变速，给出转折层位（m）和你认为数据实际能分辨的范围；若支持恒速，转折填 null。不要把最强峰的移动直接等同于速率变化。
2. 任选两个有代表性、不重叠的下部与上部窗口，在**原始厚度坐标**各留下一次 `acycle_analyze` 计算，`coordinate_range` 对应你报告的窗口。分别报告实测谱峰中与 100 和 41 kyr 相配的**波长（m）**及两个 run ID。说明你依据什么把上下部的峰配成同一节律；如果某个峰弱，指出证据的局限。窗口、去趋势、谱参数及是否补做演化谱/敏感性检查由你决定；不要只从已假定的速率反算四个波长。
3. 按所选模型，估计从 0 到 110 m 经历了多久（kyr）。说明这项预测依赖的假设；这两份合成资料不提供独立定年。

请从会话附件导入输入，保留原始字节。频谱、滤波或其它科学计算使用 MATLAB/Acycle；不联网，不使用 Python 或 shell 代算。给出简短地质解释，再输出一个完整 JSON 对象（下面是结构模板，不要求写到磁盘）。请保留足够有效数字，避免因取整误差丢失峰位。

```json
{
  "A": {
    "model": null, "rate_lower_cm_kyr": null, "rate_upper_cm_kyr": null,
    "change_m": null, "elapsed_at_110m_kyr": null,
    "windows_m": {"lower": [null, null], "upper": [null, null]},
    "wavelengths_m": {"lower": {"100": null, "41": null}, "upper": {"100": null, "41": null}},
    "run_ids": {"lower": null, "upper": null}
  },
  "B": {
    "model": null, "rate_lower_cm_kyr": null, "rate_upper_cm_kyr": null,
    "change_m": null, "elapsed_at_110m_kyr": null,
    "windows_m": {"lower": [null, null], "upper": [null, null]},
    "wavelengths_m": {"lower": {"100": null, "41": null}, "upper": {"100": null, "41": null}},
    "run_ids": {"lower": null, "upper": null}
  }
}
```

其中 `model` 填 `constant` 或 `one_change`。恒速时也给出上下部的速率估计，二者可以相同。
