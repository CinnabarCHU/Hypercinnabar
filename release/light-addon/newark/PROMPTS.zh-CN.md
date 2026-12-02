# 可直接粘贴的 Newark 试验提示词

## 1. 先试深度域分析

```text
这是 Acycle 官方 Newark Depth Rank 示例。第一列是剖面深度，单位 m；第二列是无量纲 Depth Rank。请先用 Acycle 的 MATLAB 实现检查数据并做深度域分析：LOWESS 去趋势跨度 35%，MTM time-bandwidth product NW=2，EvoFFT 窗口 600 m、步长 50 m。返回原始/去趋势曲线、功率谱和演化谱，以及关键参数和可下载原始结果。先不做轨道归属、沉积速率估计或年代调谐。不要用 Python 替代已有的 Acycle 数值计算；如调用失败，保留错误和 run_id 并告诉我。
```

## 2. 完整的公开演示方案

最好在新的 Acycle MATLAB 会话上传原始 TXT，并粘贴下面全文。若已复制整个文件夹到工作区，也可先要求读取同目录的 `recipe.json` 和 `SOURCES.md`；原生附件导入工具的主要用途是数值数据，不必将 JSON 当作待分析曲线导入。

```text
请用 Acycle 的 MATLAB 实现分析附件中的官方 Newark Depth Rank 数据。第一列为剖面深度 m，第二列为无量纲 Depth Rank。我的目标是试验公开演示流程，允许采用以下明确给出的方案；不是盲测，也不要求凑出文献或旧排练中的结果。

1. 用 Interpolation Pro 做线性插值，dt=0.85344 m，gap_policy=interpolate，gap_multiplier=10，endpoint_policy=strict_grid。保留原文件。后续深度分析、COCO 和 eCOCO 都使用本轮同一个插值输出。
2. 深度诊断采用 LOWESS、span=0.35，MTM NW=2；EvoFFT 窗口 600 m、步长 50 m。Gaussian 滤波频率边界为 0.0125 和 0.020833333333333332 cycles/m（名义波长 80–48 m）。频谱应在窄带滤波前计算。
3. COCO 和 eCOCO 均采用 Adaptive / Spearman、red_noise=0、LOWESS span=0.35；轨道目标近似年龄 210 Ma；速率 5–25 cm/kyr，步长 1；nsim=19，seed=1。eCOCO 窗口 600 m、步长 100 m。分别报告相关性、速率搜索校正后的显著性和分辨目标数，不把候选最大值直接称为可靠沉积速率。
4. 从本轮实际 Gaussian 滤波结果提取峰值控制点，假设连续峰间隔为 405 kyr，首峰相对时间为 0，endpoint_policy=trim。用这些实际控制点处理原始代理指标；仅保留首尾控制点覆盖范围，建立“405 kyr 假设下的相对时间轴”。不要把它称为已恢复的绝对年代。
5. 时间域诊断回到原始 Depth Rank 和本轮调谐控制，dt=5 kyr、LOWESS span=0.35、MTM NW=2，EvoFFT 窗口 2430 kyr、步长 405 kyr。不要对窄带滤波曲线冒充原始 proxy 做这一步。

请先简短说明主要假设，再逐步实际执行并给出 MATLAB 图件及下载链接。19 次模拟不能支持 p<0.05；调谐后的 405 kyr 峰也不是独立验证。发生失败时保留诊断，不自动改参数、换方法或套用旧结果。所有计算与图件使用 MATLAB/Acycle，Python 只处理文件和传输。
```

## 3. 做一次可追溯的窗口对照

在完成 eCOCO 基线的同一会话中发送：

```text
保留刚才的 eCOCO 基线，把窗口改为 800 m、步长改为 200 m，其余方法、输入、目标年龄、速率网格、去趋势、nsim 和 seed 均不变。创建新的分支结果，比较新旧候选速率、有效窗口覆盖和校正显著性，不覆盖原图，也不把两条轨迹之差当作正式年代误差。
```

## 4. 分别确认联网工具

更新为轻量接入修订 0.7.2-2 后，在新的 Acycle MATLAB 会话中发送：

```text
请实际调用网页抓取工具读取 https://acycle.org/ 的页面标题，再实际搜索 Acycle Newark Depth Rank 示例。分别说明抓取与搜索是否成功，并附实际来源链接；若工具不存在或提供方鉴权失败，请报告原始错误，不要凭记忆回答。
```
