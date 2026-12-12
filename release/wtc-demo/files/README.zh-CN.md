# Acycle Agent Toolkit · Light 0.7.2-demo

这是为小波相干现场演示准备的独立插件。它在本地运行 Acycle 的小波相干窗体、计算和绘图。插件名 dsh-acycle-wtc-demo，助手名 Acycle WTC Demo；不用卸载普通版 Acycle MATLAB，也不用改官方 App 包体。本版专门处理下列演示任务，常规分析请回到原助手。

## 安装一次

1. 把解压后的整个文件夹放在固定位置，例如 ~/Applications/Acycle_Harness_Light_0.7.2-demo。不要把它合并进 0.7.2-3 的目录。
2. Mac 需要已安装并配置过模型的 DeepSeek Harness 官方桌面 App（0.2.1-rc.3 或 0.2.2-rc.5）、Python 3.11 或更高版本、带桌面的 MATLAB（推荐 R2024a / R2024b）。建议启用 Signal Processing、Statistics and Machine Learning、Image Processing、Curve Fitting 工具箱。仅 MATLAB Runtime 不够。本版选用 Grinsted WTC，未使用 MathWorks wcoherence。
3. 先至少启动过一次官方 App，使用 ⌘Q 完全退出。双击 Install.command。确认 App 路径和 MATLAB 可执行文件，例如 /Applications/MATLAB_R2024a.app/bin/matlab。安装器调用官方插件管理器，首次可能联网。Python 只用标准库，不要求你安装 NumPy 或 MATLAB Engine。若 macOS 阻止打开，在确认来源后用右键“打开”或系统设置中的单次允许。
4. 重新启动 DeepSeek Harness，选择 **Acycle WTC Demo**，新建会话。沿用你已有的 DeepSeek 模型配置，本包不保存 API 密钥。如果未出现助手，先检查是否安装到了当前 App 所用的 desktop profile，并完全退出后重开。

## 一句话演示

复制下面任意一句到新助手中：

> 请演示 LR04 和 La04 地轴倾角的小波相干，打开 Acycle 窗口，显示相位箭头和 95% 显著性，并把 SVG 和预览图发给我。

> 用中国石笋 δ¹⁸O 和 La04 岁差演示小波相干，打开 Acycle 并把图和 SVG 发给我。

第一次会启动本包自己的 MATLAB 桌面。保留 Acycle 主窗口和小波相干设置窗口，等计算和导出结束后再继续。初次启动、授权及 300 对红噪声模拟需要时间。不要重复提交。第二个例子使用较短的序列，适合时间紧的场合。

**现场推荐追问：**

> 在刚才的同一个窗口把显示周期改为 10–100 kyr，去掉相位箭头，改为 turbo 配色，更新聊天中的图和 SVG。

> 保持我手动调整后的图，不重新计算，直接重新导出当前 WTC 图和 SVG。

改变显示时会复用同一窗体中的小波系数。手动改图时先等 GUI 更新好，再要求导出。请保持 Grinsted 方法和双序列模式；如果切换方法、关闭相干图或修改了输入，请重新执行第一句。两个示例均只处理包内已核对的那对数据。多开会话时共享本包最后一次成功打开的窗口，请一次只演示一个会话。

## 会看到什么

- 原生 Acycle 主窗口、小波相干设置窗、相干图 WTC 和交叉小波功率图 XWT。按需要调整显示范围、箭头与配色。
- 同一 WTC 图的 PNG 预览、SVG 原文件，以及用于核查的 WTC.mat。SVG 用作文件附件，聊天内嵌预览使用 PNG，不要求宿主原生显示 SVG。MATLAB 导出的 SVG 可以包含嵌入的热图图层；坐标、曲线及文字等由矢量渲染器导出。
- 每次输出独立保存在本包 workspace/.acycle/runs/<run_id>/outputs/。Finder 中可用 ⌘⇧G 前往该目录，也可按 ⌘⇧. 显示隐藏目录。若主聊天气泡没有显示图，展开工具结果或交付文件检查 PNG 和 SVG；仅需再次导出，无需重新计算。
- LR04 × La04 T：0–2600 ka，36–46 kyr 频带中位 R² 约 0.863。原 LR04 经过轨道调谐，不能作为独立的因果验证。中国石笋 × La04 P：0–640 ka，18–24 kyr 中位 R² 约 0.900。相位依赖序列顺序，向右年龄增加，不能直接当成地质时间上的领先。方法、来源详见 SOURCES.md。

## 上台前与移除

- 可选：双击 Open-Acycle.command 预热本演示桌面；正常使用无需预先打开。旧的普通版桌面不会被接管。若已有同包桌面则复用它。
- Check.command 核对文件、MATLAB 路径和连接记录，不消耗 API，不代表完成了真实计算。若首次启动失败，先查看 MATLAB 授权窗口及本包 state/matlab-launch.log。若目录移动，移除后重新安装。普通版的 Open-Acycle.command 不会连接到本演示助手。
- 移除时先关闭本演示 MATLAB 桌面和官方 App（⌘Q），双击 Remove.command。它只卸载这一份演示插件，保留其他插件、输出与已发生的聊天记录。要清理文件，先备份需要的数据和结果，再删除本演示目录。
- 终端等价命令：进入解压文件夹，运行 python3 -I setup.py install --interactive。自定义路径可另传 --app、--matlab 或 --dsh-home；如需手动安装，python3 -I setup.py prepare --interactive 会生成带本机路径的 state/dsh-acycle-wtc-demo-*.tgz。不要将配置后的本机插件包转发给他人，分享原始 ZIP 即可。
