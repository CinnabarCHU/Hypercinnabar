# Acycle Agent Toolkit · Light 0.7.2-demo.2

面向 macOS 的独立演示插件：Acycle WTC Demo 2。可以和原来的 Acycle MATLAB 或 Acycle WTC Demo 并存。演示只覆盖固定科研数据与小波相干，不是一个任意网址下载器。

## 初次使用

1. 把解压后的整个文件夹放在长期可写的位置，避免与其他 Light 目录混合。使用已配置模型的官方 DeepSeek Harness App（内置 0.2.1-rc.3 或 0.2.2-rc.5）、Python 3.11+、带桌面和许可证的 MATLAB。MATLAB R2024b 在 Linux 图形环境测试；用户的 R2024a Mac 需要彩排。建议有 Signal Processing、Statistics and Machine Learning、Image Processing、Curve Fitting。无需 Python 第三方依赖或 Engine。
2. App 至少启动过一次，⌘Q 完全退出。双击 Install.command，核对 App 位置和 MATLAB 路径，例如 /Applications/MATLAB_R2024a.app/bin/matlab。安装用官方插件管理器并可能联网。若 macOS 拦截，确认来源后用右键“打开”或在系统设置单次允许。
3. 重开 App，新建会话，切换到 **Acycle WTC Demo 2**。照 DEMO.txt 操作。可以保留 Default Workspace；真正的数据目录固定在本包 workspace/，和普通版、其他会话的文件树各自独立。若要在 Harness 的项目目录也看到同一批文件，可以选取这个 workspace 目录作为项目。插件刷新的是专用 Acycle 主窗口的文件列表，并不操作其他桌面或强制刷新 Harness 侧栏。
4. 可以先双击 Open-Acycle.command 预热。专用 MATLAB 已打开时，导入、准备和出图后会刷新主窗口；否则要求“在 Acycle 中打开并刷新”即可启动它。一次只用一个会话控制该包。Check.command 核对本地环境，不代表已经完成实际分析。
5. 退出 App 和专用 MATLAB 后双击 Remove.command 移除本版插件；保留工作区和聊天记录。移动安装目录前请先移除插件。

## 工作区里应该看到什么

- 初始：LR04stack5320ka.txt（原始年龄轴）和两条 La04 参考数据。没有提前准备的石笋曲线。
- 下载：cheng2016composite-noaa.txt（带元数据的原件），Cheng2016.txt（去表头两列，保留全部观测和同龄点）。若电脑无法访问 NOAA，用浏览器下载 DEMO.txt 中的原件，原名存到 workspace 后重试。文件版本检查见 SOURCES.md。
- 自动分支：Cheng2016-mean.txt、Cheng2016-mean_0_640-bin1.txt、LR04stack5320ka_0_640.txt、LR04stack5320ka_0_640-rsp1.txt。前两份对应同龄观测平均、时间加权分箱；后两份为 LR04 截取和线性插值。不是每一处运算都通过点击 GUI 完成。处理使用本地 Python 标准库，WTC 计算、绘图和导出使用 MATLAB Acycle。
- 最终文件：带本次编号的 WTC PNG、SVG、MAT。原始工具记录和传给聊天的文件另在 workspace/.acycle/runs/ 下，便于复核。聊天里用 PNG 预览，SVG 通过附件取回，热图是内嵌图层。

## 提问与人工接手

助手收到分析请求时先检查数据。需要处理时由插件调用 Harness 原生选择题，推荐项排在第一。只在明确选择自动时执行预处理；跳过、未收到回答、客户端不能弹题时暂停。仅请求下载或仅列出目录不会做这一步。填自由文本会保守暂停，本版请直接选按钮。若模型误解指令，明确说“用 Acycle WTC Demo 2 的 run 执行中国石笋 × LR04”，不要另行猜测结果。

人工处理后请告知两份文件名，须放在工作区根目录，格式为无表头的两列数值（年龄 ka、观测）。使用非降序还不够，必须与 0:1:640 ka 逐格一致。默认文件名是 Cheng2016-mean_0_640-bin1.txt 和 LR04stack5320ka_0_640-rsp1.txt。人工处理可以使用不同的插值方法；程序验证行数、数值、顺序和网格，不推断你选用了哪种科学方法。常量、缺测、重复年龄或错位会被拒绝。不要把保存中的文件交给助手。

如需重新演示提问，先关闭本包 MATLAB，备份并移出 state/prepared-china_lr04.json；如需重新展示下载，同时移出 workspace/ 中的 NOAA 原件。其他同名文件内容若不同会保留，需先改名。彻底复位可使用 DEMO.txt 末尾的全新目录方式。

