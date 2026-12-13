# WTC Studio · LR04 与 La04 ETP

本场用 Acycle 3.1.1 自带样例，演示从读取样例到会话确认、两次读图、改图和分步解读。画面保留两条时序、交叉小波功率 XWT 和小波相干 WTC，年龄向右增大。录制入口是独立测试分支的 macOS 工作流。

- [LR04stack5320ka.txt](https://github.com/mingsongli/acycle/blob/dcba4279168745b563e0535b954297023dd62fc7/data/Examples/LR04stack5320ka.txt) 对应 [Lisiecki & Raymo, 2005](https://doi.org/10.1029/2004PA001071)。从原始 2,115 行取 0–2,000 ka 的 1,251 行，原始步长为 1、2、2.5 kyr。第一轮仅截取，不插值或反转符号。LR04 的年代模型用过天文调谐。
- [Example-La2004-1E.5T-1P-0-2000.txt](https://github.com/mingsongli/acycle/blob/dcba4279168745b563e0535b954297023dd62fc7/data/Examples/Example-La2004-1E.5T-1P-0-2000.txt) 是 Acycle 的 La2004 0–2 Ma ETP 样例。使用样例现有的 2,001 个值。天文解见 [Laskar et al., 2004](https://doi.org/10.1051/0004-6361:20041335)。
- 优先读取 Light 包内样例。缺少的文件从同一版本的上游样例目录获取。两条路径均按 study.py 中的 SHA-256 校验。


## 消息与工具

相机控制器从 shot.json 按需提交用户消息。Acycle 插件不注册系统提示词。工具可用性按消息提交时的工作区状态固定，工具返回后仍保持到这次回答结束。读取样例时不会看到后面的分析方法、用户选择或提问计划。新消息到达后，旧对话仍在同一会话中。各阶段支持的操作限于这个演示接入的功能，不能据此评价模型能否在完整的 Acycle 菜单中独立选出方法。

第三次提问后，参数窗同时提供手动执行和聊天执行入口。画面自动化按用户的演示安排选择聊天执行。聊天请求运行时，参数窗暂时隐藏，失败时恢复，进度窗从实际 Monte Carlo 循环读取计数，位于右侧，不接受键盘焦点。缓存命中时直接取回结果。重绘不再执行模拟。

## 采样与参数确认

1. 先读入样例并裁剪到相同时间范围。用无界面的绘图后端把 1,251 和 2,001 个观测值画在两条共享年龄轴的曲线上，直接在聊天中展示。Acycle 只刷新工作目录。DeepSeek 解释两种序列各自代表什么。
2. 用户询问合适的分析技术时，由当前工具返回已接入的 Acycle WTC 方法及其输入要求。工具检查两组值的有限性、年龄顺序、重复年龄与实际间距。LR04 的间距不固定。先报告这个问题，建议沿用 ETP 的 1 kyr 网格，等待用户确定间隔。此时尚未执行插值或打开参数窗。
3. 输入框提交 4 kyr 的明确选择后，直接从第一次截取的原始数据映射到 0、4、…、2,000 ka，共 501 个时刻。LR04 其中 401 个值为原始观测，100 个经相邻观测线性插值得到。ETP 各时刻已有原值，按原始网格每四行取一行。不外推，也不经过中间 1 kyr 插值或额外滤波。较粗采样可能带来混叠，尤其要谨慎解释靠近 8 kyr 奈奎斯特周期的结构。
4. 在真实参数窗内依次把 MC pairs 从 300 调为 500，Min 从 16 调为 8 kyr，Max 从 128 调为 256 kyr，WTC 相位箭头显示门槛从 0.70 调为 0.65。脚本保留待确认的参数窗，返回 DSH。用户在对话中要求执行后，Harness 先读取窗口状态。若尚未计算，就使用当前设置执行。若已在 MATLAB 内自行完成，Harness 读取同一任务的结果，不重复执行。结果图和同一矩阵的分带统计用于解读和读图教学。
5. 第四轮回答结束后，脚本在 Harness 模型菜单中将推理等级从 High 切换至 Max，后三轮均验证推理等级。随后在下方 WTC 轴内用圆圈指向 A（1,000 ka，128 kyr）、B（1,250 ka，41 kyr），依次触发与鼠标点选相同的 MATLAB 处理函数，并展示各自的数值提示。程序按年龄和 log₂ 周期取最近网格点，等距时取第一个。两处标记也映射到 XWT，便于对照。下一次提问使用带标记的原图、两处实际读数、同龄最近 100 kyr 尺度和邻域统计。模型自行解释，不指定事件名或结论。
6. 在原图上换用 turbo，关闭两幅谱的 95% 等值线，保留影响锥和 A，移除 B。全图相位场解除 XWT 显著性和 WTC 的 R² 筛选，按画面间距均匀采样箭头，每幅 21 列 × 10 行。低相干区也显示箭头，不能据此断定相位稳定。整个过程复用同一次计算的矩阵。
7. 7C 对照版仅替换第七条用户提问，前六条、推理档位及录制节奏沿用 7B。Harness 的 web_search、web_fetch 和 Crossref 题录工具 verify_papers 保持可用。可以直接作答，也可以自主检索。两条路径均须记录非空回答。作者、题名和 DOI 与科学结论的核实分开处理，只给模型返回本次实际检索到的结果。题录本身不能证明论文中的机制。Literature.json 记录可见回答、工具状态和题录，不保存网页正文和推理过程。

## 结果及复核

LR04 在前，ETP 在后。采用 Acycle 的 [Grinsted, Moore & Jevrejeva, 2004](https://doi.org/10.5194/npg-11-561-2004) 方法，Morlet 参数 6，补零，尺度步长 0.1 octave。随机种子 20261216。8–256 kyr 是两幅谱图的显示范围。实际周期采样见 WTC.mat 的 period。

XWT 显示 log2(|Wxy|/(σx σy))。WTC 显示平方相干 R²。初图和标记图的两面板各有色标和逐点 95% 黑色等值线。XWT 对应 AR(1) 红噪声解析阈值，WTC 对应 AR(1) Monte Carlo 阈值。淡色边缘受边界影响。相位按 arg(W1 × conj(W2)) 计算。MAT 文件含原始对齐数列、两个矩阵、各自的阈值比以及 COI。WTC.mat 中的 phase 以弧度计，xwt_power 为取对数前的归一化交叉功率。

Bands.json 统计 18–24、36–46 和 80–120 kyr 各频带中 period ≤ COI 的时频格点。年龄窗左闭右开，最后的 2,000 ka 包含在内。比例以对数周期网格上的有效格点为分母，不等同于持续时间，格点也不独立。没有做全图多重检验校正。

## 录制

7D 沿用 [7C](https://github.com/CinnabarCHU/Hypercinnabar/tree/ab873442074d092fbae08ca124dd8aaedda99112/release/wtc-studio) 的七条提问和计算设置。每轮完成后，控制器将当前用户消息定位到对话上沿，停留 3.4 秒，再以每秒约 30 像素向下滚动。首图完整进入视野时额外停留 2 秒。到达底部后停留 4.4 秒，第七轮停留 7.2 秒。确认末行高于输入框后，脚本才会继续。第三轮在读完后修改参数，第五轮包含切换 Max 和选点。ReadThrough.json 记录显示范围，Timing.json 标出每段起点和滚动起止。首段从片头开始，其余各段从对应的 opening 开始。上述操作只控制展示，不向模型提供录制信息。

DeepSeek Harness Web 在独立 Chrome 窗口中运行，正文 16 px。脚本经会话输入框提交七条请求，第三轮仅编辑，第四轮由会话触发执行，第四、五轮分别读入原图和标记图。Timeseries 保留在 720p 的主菜单，Bivariate 移到 More。没有开启 Finder 或 MATLAB 主桌面。公开输出仅含演示的可见画面、示例分析结果、核验摘要、采样建议和读图回答，不上传用户配置或完整会话日志。

[六轮双标记版本](https://github.com/CinnabarCHU/Hypercinnabar/tree/aa0e35e3f999d348b76f9dfe102d91dce7eb2189/release/wtc-studio)、[4 kyr 四轮版本](https://github.com/CinnabarCHU/Hypercinnabar/tree/e92d498c3caa0b25bc6f59c4192a7d0cd000ae60/release/wtc-studio) 和先前的 [1 kyr 样例实录代码](https://github.com/CinnabarCHU/Hypercinnabar/tree/33340e644228a352863d537bf8f5ef26cc21e249/release/wtc-studio) 另行保留。旧版石笋与 LR04 的 1080p 录制和源文件可按 [cb4ea783](https://github.com/CinnabarCHU/Hypercinnabar/tree/cb4ea783c12e7e4deb2fb78e921fc37ca3f11a20/release/wtc-studio) 追溯。上一个 720p 版本为 [9ac2d89f](https://github.com/CinnabarCHU/Hypercinnabar/tree/9ac2d89f307c0fde4470c28349f0065dbefb5ef5/release/wtc-studio)。

Crosswavelet and wavelet coherence software were provided by A. Grinsted. 小波相干代码的 MIT 许可与署名保留在 MATLAB 文件中。其他许可见 LICENSE、运行时和各源文件。
