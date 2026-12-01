# Acycle 3.1.1 + Harness 0.7.2 RC2

本候选版将模块化桌面、原始菜单的批处理实现和 Harness 放在同一套发行包里。3.1.1 的数值实现固定到 `mingsongli/acycle@dcba427`，需要复现 GUIDE 的功能保留 `b52ea9f` 的实现。固定流程会记录实际使用的菜单、实现版本和运行 ID，可以回查参数并重放。

| 下载 | 用途 |
| --- | --- |
| `Acycle_3.1.1_Harness_0.7.2.zip` | 通用包。完整解压，用有许可的 MATLAB 在包根目录执行 `start_local_demo`。批处理源码在 `menu/`，插件和 Python wheel 在 `packages/`。 |
| `Acycle_3.1.1_Harness_0.7.2_macOS_arm64.zip` | Apple Silicon 便携版。把整个文件夹解压到可写目录，打开 `Acycle Harness.app`。Electron、Node、Python、聊天宿主和插件随包提供，计算调用本机 MATLAB。 |
| `Acceptance_3.1.1_0.7.2.zip` | 三个 User Guide 案例的逐步回执、数值比较、频谱和示例图，以及真实模型所选插值调用的复核结果和 macOS 验收记录。 |
| `SHA256SUMS` | 三个 ZIP 的 SHA-256。在下载目录用 `shasum -a 256 -c SHA256SUMS` 校验。 |

## 如何验收

1. 在 MATLAB 中运行 `start_local_demo`，检查合成序列的带通滤波预览。用 Harness 读取当前窗口，再把频带调至 0.035–0.055 cycles/m。检查同一窗口、数值结果与 Core 重放。两个包的根目录都附有操作说明。
2. 解压验收记录，对照 insolation、ETP 和瓦窑案例。第 6 章固定流程通过已安装的插件、官方工具执行器和 MATLAB 完成 20、23、47 次调用。回执逐次核对 MAT 快照、绘图和参数传递，另对 12 份输出数组逐元素比较。容差为相对误差 1e-8、绝对误差 1e-9。
3. 科学判据沿用原手册和冻结的细分结果。日照的 22.4 kyr，以及 ETP 的 41 和 22.4 kyr，在沿用的 MTM 参数和峰位容差下未命中。原基线分别为 17/18、26/28、39/39。候选版要同时保持这些判定和数值输出才会发布。
4. `live-interpolation.json` 对应一次真实 DeepSeek 请求。模型先检查四行深度数据，再调用线性插值。CI 将原样保存的工具参数交给已安装插件，在 MATLAB 中核对 0–4 m 的九个输出及输入文件的 SHA-256。官方 Harness SDK 的独立对话同时验证附件导入、原始字节 SHA-256、四行记录与首行。三个手册案例使用固定流程。
5. macOS 包的系统下限是 Ventura 13.5，构建和实窗测试环境是 macOS 15、Apple Silicon、MATLAB R2024a。Ventura 13.2.1 可先在现有 MATLAB 中试用通用包的 GUI；该系统组合仍需实机确认。Runtime-only 仍需单独的编译 worker。实时交互目前覆盖滤波与图像剖面，其余分析按对应菜单通过批处理运行。

两个谱矩实现均保留原有接口与日志标识，可以在默认忽略大小写的 macOS 文件系统上调用与重放。包中包含 GUIDE 的 eCOCO 绘图修复，以及稳健 AR(1) 功率谱图恢复的标题、单位和坐标轴设置。上游 3.2 的移植另行进行，得到的数值变化可与本次验收记录分别对照。这条构建管线的每份 Actions Artifact 保留一天，Release 中的 ZIP 和校验表可持续下载。
