# Acycle Harness 轻量接入包 0.7.2-3

适用于已有官方 DeepSeek Harness.app、希望接入 Acycle 3.1.1 的 macOS 用户。基于 0.7.2 RC2 和 native-2 修订，增加两个年龄模型操作。默认面向你已有的 Apple Silicon Mac + MATLAB R2024a。

## 年龄模型比较与报告 · chronology-1a

如果已安装其他 Light 版本，先完全退出官方 App，运行旧目录的 `Remove.command`，保留原工作区与会话目录。将新版解压到新的长期目录，运行 `Install.command`，按需指定原工作区，完成后运行 `Check.command` 并新建会话。不要在旧目录覆盖解压。使用现有调谐记录时需保留原工作区和 .acycle 中的结果、文件路径及校验值。

**可以直接向 Acycle MATLAB 说：**

> 请把这两个 acycle_tune 方案放在共同控制点范围内比较，画出年龄、相对同跨度匀速基线的差值和分段沉积速率，说明全段结果有多少时间依赖外推。请列出你认为证据更充分的方案及理由。最后用选定方案导出全段时长和我指定层位的相对年龄表，说明时间零点。

- `acycle_compare` 保留原元数据模式。设 `view="age_model"`，传 2–8 个完成的调谐 run_ids；默认 `common_controls` 只在实测极值共同覆盖段归零比较。`common_valid` 允许已存的外推部分。传 `section_m` 时比较指定端点；除非明确指定 `outside="linear_extrapolate"`，不会延长原曲线。多代理需先核实同剖面同坐标，再用 `same_section=true`。
- `acycle_report_age_model` 仅接受一条已完成的调谐记录。坐标用 `height_up` 或 `depth_down`，相对年龄从 `base` 或 `top` 起算。相对零点取所报区间端点；未提供区间时只报告保存的有效范围。可传 `claimed_duration_kyr` 核对文字时长，`rounding_kyr` 是显示步长；可独立使用，原始数值和 CSV 保持完整精度。
- 兼容性修正：调用 acycle_analyze 时，tuning_run_id 既可放在顶层也可放在 parameters 中。两处同时提供时必须一致。
- 示例：`{"run_id":"替换为真实调谐ID","coordinate":"depth_down","relative_to":"top","section_m":[0,10],"levels_m":[1,3,7]}`。长度输入均为米。超范围层位在 excluded_m 中列明，不当作已答。
- 本地 MATLAB 输出年龄表、完整分段对照、原控制点、速率、PNG/SVG 和带校验值的 JSON。图中虚线是各自等时长匀速基准，非参考真值。只处理已保存的连续分段线性模型，不估计缺失时间、不引入外部年代约束、不评定哪条曲线正确。

## 先确认两个版本

- **官方 Harness：0.2.1-rc.3 或 0.2.2-rc.5。** 这是原插件明确支持的范围。安装器读取 App 内置 `dsh --version`，不凭 App 文件名猜版本。不支持的版本会停止，且不修改宿主。0.2.3-alpha.3 尚未适配，不建议为安装此包盲目降级或绕过检查。
- **Python：3.11 或更新，建议已有的 3.12 / 3.13。** 本包不携带或下载 Python。需要标准库 `venv` 和 `ensurepip`。不需要 MATLAB Engine for Python、NumPy、SciPy、Node.js、npm 或 Homebrew。

本机还需**有许可的 MATLAB**。完整示例和 GUI 使用 Signal Processing Toolbox、Statistics and Machine Learning Toolbox、Image Processing Toolbox；其他算法可能需要其原有工具箱。本包不能让 MATLAB Runtime 单独运行源码。

本包自身只有脚本，没有另一套 Electron App。原便携 App 的 macOS 13.5 声明不再由本包引入，但 **Ventura 13.2.1 的完整 App + Python + MATLAB 组合仍需本机验收**，不能由脚本兼容性推导出已经验证。

## 你只需要做什么

1. 将整个文件夹放到长期保留的位置，例如 `~/Applications/Acycle-Harness-Light/`，不要放进官方 `.app` 内部。配置后不要直接移动文件夹；要搬家，先卸载接入，再到新目录重新安装。
2. 确认 Python 可用。打开终端运行 `python3 --version`；若版本不合适，按下文准备。先启动过一次官方 Harness，然后用 **Cmd+Q 完全退出**。仅关闭窗口不等于退出。
3. 双击 **Install.command**。安装器让你确认官方 App 和 MATLAB 路径，创建包内 `.venv`，从随包 wheel 离线安装 Python 桥接，生成本机专用插件包，然后用官方 App 内置命令安装它。无需填 API key。官方插件管理步骤由其包管理器执行，首次可能联网或使用它自己的缓存；这不等于全流程保证离线。
4. 重新打开官方 Harness，选择 **Acycle MATLAB** agent，继续使用你原来的模型设置。此修订补上网页搜索与抓取工具，沿用官方 App 的提供方和凭据；更新后须新建会话。双击 **Open-Acycle.command** 打开独立 MATLAB 窗口，GUI 工具会自动跟随这个窗口；关闭后再次用此入口打开，无需重填临时会话路径。
5. 双击 **Check.command** 核对计算文件和 Python 工具注册。然后让 Harness 只查询 Acycle 工具/菜单目录，确认能发现工具；需要数值验收时，再选定具有明确单位和参数的例子运行。

首次运行若 macOS 拦住 `.command`，先核对本包来源和校验和，再按 macOS 提示使用“右键→打开”或系统设置中的单次允许。不要关闭 Gatekeeper 或批量取消整个系统的安全属性。

`Open-Acycle.command` 每次启动一份独立 MATLAB 桌面，最后打开的那份成为本包的 GUI 连接。等待窗口出现后再请求 GUI 操作；启动失败可查看 `state/matlab-launch.log`。关闭 MATLAB 不会注销 Harness 插件，批处理与 GUI 连接是两种使用方式。

## Python 配置指导

### 已有 Python（推荐复用）

你无需提前建立虚拟环境，也不用向现有科学计算环境装任何包。安装器只用你选定的解释器创建本目录内 `.venv`，随后以 `--no-index --no-deps` 安装随包 wheel。

```bash
python3 -c 'import sys, venv, ensurepip; print(sys.executable); print(sys.version)'
```

如果你已有 Conda 或其他环境中的 Python，可以指定完整路径。下面的第一行换成实际接入包目录，Python 路径换成上面打印的 `sys.executable`；不要照抄不存在的路径：

```bash
cd "$HOME/Applications/Acycle-Harness-Light"
/你的/Python/完整路径/python3 -I setup.py install \
  --app "/Applications/DeepSeek Harness.app" \
  --matlab "/Applications/MATLAB_R2024a.app/bin/matlab"
```

`-I` 隔离当前目录和外部 Python 路径干扰。安装器不会 `pip install --user`，不会运行 `sudo`，不会写 `.zshrc`，不会安装全局 `dsh`。

### 没有合适的 Python

可从 [Python 官方 macOS 下载页](https://www.python.org/downloads/macos/) 选择支持你 macOS 版本的 Python 3.12 / 3.13 **universal2** 安装器；它同时包含 Apple Silicon 和 Intel。解释器安装由你管理，与本接入包的卸载独立。若你已使用其他 Python 管理器，也可沿用，不必为了此包再安装 Homebrew。

例如使用 python.org 的 Python 3.13 后，可检查：

```bash
/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 \
  -c 'import sys, venv, ensurepip; print(sys.executable); print(sys.version)'
```

Finder 的 PATH 可能与终端不同。入口会寻找常见路径；仍未找到时，在提示中粘贴完整路径（不加引号），或者按上一节从终端调用。

## 配置、工作目录与手动入口

默认工作目录是接入包中的 `workspace/`，初次创建时放入两个合成曲线和一个图像，并将真实 Newark 数据及试验说明放入 `Newark_Demo/`。曲线坐标单位为 **m**，频率相应为 **cycles/m**；用于检查功能，不代表真实地质数据。可通过 `--workspace "/实际/项目目录"` 显式改用其他目录；不会覆盖已有文件。

若官方 App 使用自定义 `DSH_HOME`，请明确提供同一个目录：

```bash
python3 -I setup.py install --app "/Applications/DeepSeek Harness.app" \
  --matlab "/Applications/MATLAB_R2024a.app/bin/matlab" \
  --dsh-home "/你的/Harness用户目录" --workspace "/你的/研究项目"
```

只准备本地环境和专用插件、暂不写入官方 Harness：

```bash
python3 -I setup.py prepare --matlab "/Applications/MATLAB_R2024a.app/bin/matlab"
```

这会生成 `state/dsh-acycle-0.7.2-light.3.tgz`。支持的宿主也可在插件管理界面安装此文件。它的 bundle 已带本机路径，**无需手动合并 YAML**。若已有另一份 `dsh-acycle` 或旧的 Acycle 用户 patch，自动安装会停止，避免替换你的原配置。

`state/mcp-server.json` 是等价的 stdio MCP 接入片段，供支持这种配置格式的客户端手动使用；它不是任意版本官方 Harness 的一键适配替代。Acycle 原生插件有 25 个工具（含附件导入），预设另外提供官方 web_search / web_fetch 两个工具，MCP/独立桥接有 24 个（不含宿主附件导入）。GUI 未开启时相关工具仍可发现，但调用会提示连接未就绪。

## 随时移除

1. 在官方 Harness 按 Cmd+Q 退出。
2. 双击 **Remove.command**。只通过官方包管理器移除此接入包登记的 `dsh-acycle`；若同名插件已被其他来源替换，脚本会停止。
3. 确认要保留的 `workspace/` 结果和 `state/journals/` 日志已经另存，然后可删除整个接入包目录，包括 `.venv`、解压源码、插件包和本地日志。外部 `--workspace` 目录不会被自动删除。

也可直接在官方插件管理器中禁用或卸载 Acycle。禁用保留已安装依赖，卸载才移除插件登记。宿主历史聊天、插件管理日志和共享包缓存由官方 App 管理，接入包不会为了清缓存而删除它们。**“绿色”指不修改 App、本机 Python 和 shell 配置；不是宣称卸载后磁盘零痕迹。**

## 体积与来源

下载包不含官方聊天 App、Node、Python 解释器和大型中英文手册。重复文件按 SHA-256 只存一份；首次配置时用普通文件恢复原目录，避免符号链接影响 MATLAB 查找或误编辑多份文件。展开的原始文件约 **158 MB**，此外需要本地 `.venv` 和约 35 MB 的压缩 payload 空间；实际以 `DISTRIBUTION.json` 为准。

全部非手册源文件逐字节继承原 RC2 包，包括 GUIDE/master 两套基线、天文解 `.mat/.dat`、示例和许可证。未合并上游 Acycle 3.2。轻量插件只改版本标识和本机 preset 配置，不改插件 JS 或 MATLAB 计算算法。

- [原始 RC2 Release 与数值验收记录](https://github.com/CinnabarCHU/Hypercinnabar/releases/tag/acycle-3.1.1-harness-v0.7.2-rc.2)
- [计算源码固定提交](https://github.com/CinnabarCHU/Hypercinnabar/tree/ea52d064b83b3438d40a7647a25395472ec8861c)
- [官方 Desktop 插件安装方式](https://github.com/deepseek-ai/deepseek-harness/blob/master/apps/desktop/README.zh.md#bundled-command-runtime)
- [原始 Acycle 用户手册目录](https://github.com/mingsongli/acycle/tree/b52ea9f510f3be00bde9a0238b9898a1e2315b74/doc)

`DISTRIBUTION.json` 和 `payload.zip/manifest.json` 保存来源、校验和、保留文件与省略清单。打包验收和原始 MATLAB 数值验收属于不同记录；`Check.command` 不声称跑过 MATLAB 或真实模型 API。本机生成的 `state/` 包含绝对路径，应留在本机，不要作为通用安装包再次发布。

## 从 0.7.2-1 / 0.7.2-2 更新

已有安装可只下载 `Acycle_Harness_Repair_0.7.2-3.zip` 小补丁，退出官方 App 后双击其中 `Repair.command`，选原轻量包目录。无需重新下载完整 35 MB 包。补丁保留原有路径并复制 Newark 试验资料。

## GUI 示例路径与桥接错误修复

0.7.2-3 修复从 `runtime/.../data/Examples/` 直接打开滤波窗口时的工作目录冲突。GUI 打开自带示例前先核对发行清单，再原样复制到研究目录的 `inputs/bundled-examples/<sha256>/`，并在返回值中记录来源、目标和校验值。其他目录的文件请拖入会话，再使用 `acycle_import_attachment` 返回的路径。

参数、输入路径和桌面连接错误现在返回简短结构化诊断；科学计算失败仍保留 run_id 和原始诊断。`acycle_capabilities` 返回当前 Acycle 研究目录及桌面连接文件状态。这个状态不代替真实 MATLAB 窗口响应检查；GUI 操作前可调用 `acycle_gui_inspect`。

累积修复补丁同时适用于 0.7.2-1 和 0.7.2-2，无需依次安装。测试包含受控桌面协议往返，不代表已在用户机器上打开真实 MATLAB 滤波窗口。
