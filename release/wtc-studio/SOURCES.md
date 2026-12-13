# WTC Studio · LR04 与 La04 ETP

本场用 Acycle 3.1.1 自带样例，演示到第一次出图和 DeepSeek 解读。画面保留两条时序、交叉小波功率 XWT 和小波相干 WTC，年龄向右增大。没有选点、人工标注或结果重绘。录制入口是独立测试分支的 macOS 工作流。

- [LR04stack5320ka.txt](https://github.com/mingsongli/acycle/blob/dcba4279168745b563e0535b954297023dd62fc7/data/Examples/LR04stack5320ka.txt) 对应 [Lisiecki & Raymo, 2005](https://doi.org/10.1029/2004PA001071)。从原始 2,115 行取 0–2,000 ka 的 1,251 行，原始步长为 1、2、2.5 kyr。保持原符号，线性插值到 1 kyr，不外推。LR04 的年代模型用过天文调谐。
- [Example-La2004-1E.5T-1P-0-2000.txt](https://github.com/mingsongli/acycle/blob/dcba4279168745b563e0535b954297023dd62fc7/data/Examples/Example-La2004-1E.5T-1P-0-2000.txt) 是 Acycle 的 La2004 0–2 Ma ETP 样例。使用样例现有的 2,001 个值。天文解见 [Laskar et al., 2004](https://doi.org/10.1051/0004-6361:20041335)。
- 优先读取 Light 包内样例。缺少的文件从同一版本的上游样例目录获取。两条路径均按 study.py 中的 SHA-256 校验。

## 结果及复核

LR04 在前，ETP 在后。采用 Acycle 的 [Grinsted, Moore & Jevrejeva, 2004](https://doi.org/10.5194/npg-11-561-2004) 方法，Morlet 参数 6，补零，尺度步长 0.1 octave。脚本在参数窗把模拟对数从 300 改为 500，显示下限 4 改为 8 kyr，WTC 相位箭头显示门槛从 0.70 改为 0.65。显示上限 128 kyr。随机种子 20261216。

XWT 显示 log2(|Wxy|/(σx σy))。WTC 显示平方相干 R²。两面板各有色标和逐点 95% 黑色等值线。XWT 对应 AR(1) 红噪声解析阈值，WTC 对应 AR(1) Monte Carlo 阈值。淡色边缘受边界影响。相位按 arg(W1 × conj(W2)) 计算。MAT 文件含原始对齐数列、两个矩阵、各自的阈值比以及 COI。WTC.mat 中的 phase 以弧度计，xwt_power 为取对数前的归一化交叉功率。

Bands.json 统计 18–24、36–46 和 80–120 kyr 各频带中 period ≤ COI 的时频格点。年龄窗左闭右开，最后的 2,000 ka 包含在内。比例以对数周期网格上的有效格点为分母，不等同于持续时间，格点也不独立。没有做全图多重检验校正。

## 录制

DeepSeek Harness Web 在独立 Chrome 窗口中运行，正文 16 px。脚本经会话输入框提交三条请求，第二轮触发 MATLAB 原有按钮回调，第三轮将同次运行的 PNG 图像块和分带统计提供给 DeepSeek。Timeseries 保留在 720p 的主菜单，Bivariate 移到 More。没有开启 Finder 或 MATLAB 主桌面。公开输出仅含演示的可见画面、示例分析结果、核验摘要和最后一条公开回答，不上传用户配置或完整会话日志。

旧版石笋与 LR04 的 1080p 录制和源文件可按 [cb4ea783](https://github.com/CinnabarCHU/Hypercinnabar/tree/cb4ea783c12e7e4deb2fb78e921fc37ca3f11a20/release/wtc-studio) 追溯。上一个 720p 版本为 [9ac2d89f](https://github.com/CinnabarCHU/Hypercinnabar/tree/9ac2d89f307c0fde4470c28349f0065dbefb5ef5/release/wtc-studio)。

Crosswavelet and wavelet coherence software were provided by A. Grinsted. 小波相干代码的 MIT 许可与署名保留在 MATLAB 文件中。其他许可见 LICENSE、运行时和各源文件。
