# 历史结果参照：不是本次 0.7.2 运行

以下仅概述固定版本中人工审查过的 **0.5.0 历史排练**。本包未重新运行 MATLAB，不保证本次算法分支、默认值或平台输出逐项相同。建议先独立完成本次计算，再用自己的 run_id 和有效参数对照。

| 项目 | 旧排练记录 | 应如何解读 |
| --- | --- | --- |
| 深度谱 | 最强三个保存峰约 57.156、61.364、53.776 m | 约 60 m 的候选峰簇，不自动等于已确证轨道周期 |
| COCO | 最大相关候选 7 cm/kyr；保存的最小 rate-global p=0.95 | 没有通过全局显著性判断，不能称 7 cm/kyr 是已验证速率 |
| eCOCO 600/100 | 14 个完整窗口 | 候选轨迹具有窗口依赖，不能直接当作真实速率变化 |
| 峰/谷两种调谐 | 各 35 个控制点，即 34 个相邻周期段；0–13,770 kyr | 相对范围受 405 kyr 假设施加；峰与谷的零点不在同一深度 |
| eCOCO 800/200 对照 | 6 个完整窗口 | 支持范围也变了，不能只比较曲线形状 |

历史最小 p=0.95 是这一旧排练的输出，不是本例的标准答案或新运行的验收阈值。不要为了得到相同数值修改当前分析。

- [人工审查后的完整说明](https://github.com/JFjifang/Acycle_Harness/blob/eefe06cf83dea1799e91fe5475e6b774d2e3f077/demo/newark-0.5.1/REVIEWED_NARRATIVE.zh-CN.md)
- [历史 MATLAB 运行与图件目录](https://github.com/JFjifang/Acycle_Harness/tree/eefe06cf83dea1799e91fe5475e6b774d2e3f077/validation/v0.5/scientific-runs/fixedtransport/newark_relative_time_complete)
