# Light 0.7.2-demo.4 | 数据、方法与软件来源

## 数据来源与配对

- 主例：中国石笋 × LR04 原始调谐年代栈。0–640 ka，第一序列为石笋，第二序列为底栖 δ¹⁸O，统一为 641 点。LR04 在此区间包含 621 个观测。两条输入均不反号，只做下述整理和对齐。18–24 kyr 频带中位 R² 的参考值 0.64475，逐点超过 95% 阈值的有效格点约占 28.9%（300 对模拟，种子 20261215）。人工处理时数值可能不同。格点间不独立，不能据此宣称整个频带显著。
- 仅接受 NOAA 指定的原始文本及对应研究页、数据 DOI。下载后核对完整文件摘要 SHA-256 701ea9a896bf7d81111fd7c395c61c55d8835879a39d98d1a91d5dcae28c045b；2026-12-12 核对过的版本为 120363 字节。NOAA 的原件若发生更新，本版本会报告差异并停止。对应 https://www.ncei.noaa.gov/access/paleo-search/study/20450 。
- LR04 × La04 地轴倾角：保留底栖有孔虫 δ¹⁸O 的原符号；原年龄轴已经过轨道调谐，适合展示相干随时间变化，不能作为轨道驱动的独立检验。Lisiecki & Raymo (2005)，https://doi.org/10.1029/2004PA001071 。从 Acycle 随附 LR04stack5320ka.txt 的第 1、2 列线性插值到 0:1:2600 ka，共 2601 点。
- 中国石笋 × La04 岁差：采用四洞合成 δ¹⁸O（‰ VPDB），非日射校正值。Cheng et al. (2016)，https://doi.org/10.1038/nature18591 ；NOAA/WDS https://doi.org/10.25921/xv05-8s73 ，研究号 20450。原始数据 https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/china/cheng2016composite-noaa.txt 。将同龄记录取均值后逐段线性连接，每个整数年龄 ±0.5 kyr 内积分并除以窗口有效时长，首窗限于数据起点。使用 0:1:640 ka，共 641 点。
- La04 来自 Acycle 随附 La04.mat，data 的第 1 列为年龄，第 3 列为地轴倾角，第 4 列为岁差项，按原符号截取对应年龄段。Laskar et al. (2004)，https://doi.org/10.1051/0004-6361:20041335 。

## 如何核对

首次运行由桌面实际计算，不从示意图或预存矩阵取结果。选择 Grinsted 方法和 300 对红噪声模拟；黑色等值线为点位 95% 显著性，非全图多重检验校正。默认相位箭头只绘制于 R² ≥ 0.7 处。COI 边缘区需谨慎。横轴向右年龄增大。箭头由第一序列与第二序列的交叉小波相位给出；不要把年龄方向误读为正向时间。显示范围、箭头和配色不改变数值计算。

工具报告的 median_R2 为当前示例整段、固定频带（LR04 × La04 倾角为 36–46 kyr，两组石笋例子为 18–24 kyr）、周期 ≤ COI 的所有时频格点中位数，不先按显著性筛选。coverage95 是这些格点中相干超过点位阈值的比例。图上缩放不改变上述统计量。WTC.mat 包含 R2、age、period、phase（弧度）、coi、ratio95、band、输入名、parameters 和 points。

## 点选的含义

点选按最近年龄和最近对数周期取值。相位为 arg(W₁ × conj(W₂))，回报单位为度；MAT 矩阵以弧度保存。ratio95 为 R² 除以相应尺度的 AR(1) 逐点 95% 阈值，并非 p 值。near_threshold 为比值距 1 不超过约 5% 的提示，不是一项新的检验。within_coi 的判据为周期 ≤ 同年龄的 COI。at_23 与 at_41 在同一年龄分别取最近格点；band_18_24 与 band_36_46 在点选年龄 ±20 kyr 内对各自频带计算 COI 有效格点的中位 R² 和过线比例。相邻格点不独立，邻域也可能重叠。

NOAA 原文记录了接段：384 ka 以前的既有材料和更老的三宝洞石笋在 384 ka 附近衔接；384–425 ka 使用 SB-14，425–444 ka 为 SB-12，444–462.2 ka 为 SB-58。对比跨越接段时应检验年代误差、基线和分辨率的影响。小波相干不是单条序列的小波功率。不可仅凭相干图认定轨道控制机制发生切换。

## 来源与改动

基于 Acycle Harness Light 0.7.2-3（SHA-256 c407bda69e35d88cf1392f9da4472f27bd9a3fa0aca2da6dcc7ae1bcb76355f2）中 Acycle 3.1.1 与固定上游 dcba427。项目 https://github.com/CinnabarCHU/Hypercinnabar ，Acycle https://acycle.org/ 。保留原许可和代码头；见 LICENSE 和各源文件。本演示于 2026-12-12 增加专用桌面监听、参数化窗体、同窗重绘、同图导出及 Harness 附件支持。对 waveletGUI、wavecoh_readGUI 和 wavecoh_update_* 使用独立的演示副本，适配预填、含空格路径、窗体布局及图像图层。计算使用 Acycle 的 wtcML 演示副本；模拟次数、AR(1) 系数与 padding 必须相同才允许复用显著性缓存。审阅阶段不运行相干，执行阶段读取可编辑控件，选点和重绘共用计算后的矩阵。

Grinsted, Moore & Jevrejeva (2004)，https://doi.org/10.5194/npg-11-561-2004 。
Crosswavelet and wavelet coherence software were provided by A. Grinsted.
波形相干代码的 MIT 许可和署名保留在原始 MATLAB 源文件中。

## Demo 4 的执行与返回

手动按钮和聊天执行在同一桌面调用 demoRun，执行前先提交当前编辑，再校验输入文件的 SHA-256 与参数。执行者由工具标注为 user 或 harness；这是触发来源，和预处理时选择谁来处理相互独立。完成时将计算编号和文件写在工作区的本次分析目录内，最后原子写入完成记录。选择自动收图时，本地插件只等待该次审阅的完成记录，不轮询模型。点选通过 figure 鼠标事件记录在当前 WTC 图上，点选不会发起新模型回合。
