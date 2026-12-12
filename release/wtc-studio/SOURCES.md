# Acycle WTC LIVE 0.7.2-studio.2 的数据与方法

## 记录与对齐

- 中国四洞合成 δ¹⁸O 使用 [Cheng et al. (2016)](https://doi.org/10.1038/nature18591) 的原始记录，单位为 ‰ VPDB。对应 [NOAA/WDS 数据 DOI](https://doi.org/10.25921/xv05-8s73)、[研究 20450](https://www.ncei.noaa.gov/access/paleo-search/study/20450) 和 [带元数据的原始文本](https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/china/cheng2016composite-noaa.txt)。保留 NOAA 文件中的原引用说明。核对日期为 2026-12-12，原件 120363 字节，SHA-256 为 701ea9a896bf7d81111fd7c395c61c55d8835879a39d98d1a91d5dcae28c045b。
- 石笋记录保持原符号，8353 个观测按年龄取同龄均值后得到 6111 个不同年龄。逐段线性连接，在各整数年龄 ±0.5 kyr 内积分后除以有效时长，边界限于实际数据。用 0–640 ka 的 641 个点。
- 底栖 δ¹⁸O 采用 [Lisiecki & Raymo (2005)](https://doi.org/10.1029/2004PA001071) 的原始调谐年代栈。从 Acycle 的 LR04stack5320ka.txt 取前两列，截取 0–640 ka 的 621 点，再线性插值到同一网格。保留观测值方向。保留包内原有的 [Laskar et al. (2004)](https://doi.org/10.1051/0004-6361:20041335) 参考序列，本次配对不使用。
- source.json 中 downloaded 表示现场下载，archive_raw 表示网络失败后取原始文本副本，local_verified 表示同一场次复用已核验的原件。三种路径都核对同一份摘要。

## 如何读图

石笋在前，LR04 在后。使用 [Grinsted, Moore & Jevrejeva (2004)](https://doi.org/10.5194/npg-11-561-2004) 的小波相干方法，Morlet 参数 6，尺度步长 0.1 octave，补零。参数窗最初填入 300 对模拟，录制脚本改为 500 对，固定种子 20261215。黑线为 AR(1) 逐尺度的逐点 95% 阈值，未作全图多重校正。Phase R² 仅改变箭头显示门槛。

年龄向右增大，从老到新请从右向左读。相位为 arg(W₁ × conj(W₂))，点表中用角度，MAT 中用弧度。选点吸附到最近年龄与最近对数周期。ratio95 为 R² 除以该尺度的逐点阈值，不能读作 p 值。within_coi 要求周期不大于相应年龄的 COI。

median_R2 汇总 18–24 kyr 频带的所有 COI 有效格点，不先按显著性筛选。coverage95 为其中过线格点的比例。at_23 和 at_41 是同龄的两个最近周期。band_18_24 和 band_36_46 为该年龄前后各 20 kyr 的频带汇总。相邻格点不独立，邻域可能重叠。不能从过线比例推出整个频带显著。

NOAA 原文标出 384 ka 附近的接段，384–425 ka 用 SB-14，425–444 ka 用 SB-12，444–462.2 ka 用 SB-58。LR04 已经过天文调谐。评估 400 ka 附近的现象时，需要考虑接段、年代误差和分辨率。单靠小波相干无法证明单条记录功率变化或轨道控制机制切换。

## 软件和署名

基于 [Hypercinnabar](https://github.com/CinnabarCHU/Hypercinnabar) 的 Light 0.7.2-demo.5.1，源自 0.7.2-3、[Acycle](https://acycle.org/) 3.1.1 与固定上游 dcba427。保留原版 payload.zip 和原计算代码。原有 14 份桌面 MATLAB 源文件中，修改了 demoPick.m 与 demoRun.m 的读数显示和运行反馈。新增 movieControl.m、liveRunPress.m 与 liveTip.m。新加录制控制、独立会话、自动调度、分场目录、NOAA 归档回退与屏幕录制。运行时解包核对 2110 个文件，摘要见 DISTRIBUTION.json 与 payload.zip 内的 manifest.json。

原始桌面的 executed_by=user 和 human_changes 表示参数窗按钮路径及相对建议值的变化。录制版在预先授权的固定流程中由本地脚本触发按钮，来源另记在结果 JSON 的 control_source。图面选点使用同一个 demoPick 函数。重绘复用该图窗中的矩阵。

客户端插件使用 Harness 的 SessionInput 接口读写本会话草稿。浏览器端只在选中的 LIVE 会话内调用 focus、setDraft 和 submit。宿主侧只给当前场次的输入框返回一条待发提示。聊天内容不能通过该接口被外部改写。输入框通信通过应用内的 Typert 服务完成，无需单独开放端口。界面显式显示的选择题由本次录制预设定时继续，已授权选项与模型回答分开处理。

参见 [Harness 会话编辑器源码](https://github.com/deepseek-ai/deepseek-harness/tree/main/packages/client/ui-conversation)、[MATLAB UIControl](https://www.mathworks.com/help/matlab/ref/matlab.ui.control.uicontrol-properties.html) 与 [MATLAB datatip](https://www.mathworks.com/help/matlab/ref/matlab.graphics.datatip.datatip.html)。

Crosswavelet and wavelet coherence software were provided by A. Grinsted.

小波相干代码的 MIT 许可与署名保留在 MATLAB 文件中。其他许可见 LICENSE、运行时和各源文件。软件包未包含 DeepSeek Harness App 或 MATLAB。
