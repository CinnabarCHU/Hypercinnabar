# Acycle 3.1.1 + Harness 0.7.2 RC2：下载与启动

当前可试用版本固定于 `ea52d064b83b3438d40a7647a25395472ec8861c`。2026-12-02 对现有发布包重新核验，保留通过验收的原始 ZIP 字节。

## 下载哪个文件

| 文件 | 适用情况 |
| --- | --- |
| [Acycle_3.1.1_Harness_0.7.2_macOS_arm64.zip](https://github.com/CinnabarCHU/Hypercinnabar/releases/download/acycle-3.1.1-harness-v0.7.2-rc.2/Acycle_3.1.1_Harness_0.7.2_macOS_arm64.zip) | Apple Silicon Mac 的完整便携聊天应用，910,910,179 字节，约 869 MiB。自带 Electron、Node、Python、DeepSeek Harness 和 Acycle 插件。 |
| [Acycle_3.1.1_Harness_0.7.2.zip](https://github.com/CinnabarCHU/Hypercinnabar/releases/download/acycle-3.1.1-harness-v0.7.2-rc.2/Acycle_3.1.1_Harness_0.7.2.zip) | 通用 MATLAB GUI / CLI 包，323,482,068 字节，约 308 MiB。GUI 可直接从 MATLAB 启动；连接 Harness 需另配 Python、Node 和聊天宿主。 |
| [Acceptance_3.1.1_0.7.2.zip](https://github.com/CinnabarCHU/Hypercinnabar/releases/download/acycle-3.1.1-harness-v0.7.2-rc.2/Acceptance_3.1.1_0.7.2.zip) | 手册案例、数值比较、模型调用及 macOS 验收回执。 |
| [SHA256SUMS](https://github.com/CinnabarCHU/Hypercinnabar/releases/download/acycle-3.1.1-harness-v0.7.2-rc.2/SHA256SUMS) | 上述三个 ZIP 的校验值。 |

“Source code (zip/tar.gz)”是 GitHub 自动生成的仓库快照，不包含可直接运行的完整便携环境。请选择上表的具名安装 ZIP。

## 先确认运行条件

- 便携应用要求 **Apple Silicon 和 macOS Ventura 13.5 或更新版本**。实际成品验收环境是 macOS 15、MATLAB R2024a。Ventura 13.5 的最低版本检查已经通过，但没有完成 Ventura 实机验收。
- **仍需本机已安装、有许可、可以启动的 MATLAB**，以及它所需的 Java 环境。当前没有 Runtime-only 编译 worker。
- 示例验收使用 Signal Processing Toolbox、Statistics and Machine Learning Toolbox、Image Processing Toolbox。完整 Acycle 的其他功能可能还需要相应工具箱或参考数据。
- 模型聊天需要自己的 API key 和网络，并按自己的模型账户计费。包中没有模型凭据。打开本地应用和直接调用本地检查工具不需要模型请求。
- macOS 13.2.1 不在便携应用的声明范围内。可以在已有 MATLAB 中尝试通用包的 GUI，但这个系统组合尚未完成实机验收。Windows 也尚未完成实机验收。

## Apple Silicon：五步启动

1. 完整解压 macOS ZIP，把整个文件夹放在可写位置。保持 `Acycle Harness.app`、`Workspace`、`portable.json` 在同一目录，不要只移动 `.app`。
2. 双击 `Acycle Harness.app`。若提示选择 MATLAB，选择如 `/Applications/MATLAB_R2024a.app` 的现有安装。应用会启动专用于此次试用的 MATLAB，打开 Acycle 与滤波示例。
3. 首次进入 Harness 时点击 Preview Notice 的 **Continue**。在模型设置或凭据提示中填写自己的 DeepSeek API key，选择可用模型。
4. 新建 Acycle MATLAB 会话，输入：**读取当前滤波窗口的频带与单位，然后将频率下限改为 0.04、上限改为 0.06 cycles/m。** 检查同一个 MATLAB 窗口是否更新。
5. 继续输入：**打开 core.png，我来选择剖线。** 在图像窗点选后点击 **Finish profile**，再告诉助手：**我画好了，请读取完成事件。** 当前版本通过下一条消息查询完成事件。

应用采用本地 ad-hoc 签名，未做 Apple Developer ID 公证。如 macOS 阻止打开，请在 Finder 对该应用使用“打开”，或在系统设置“隐私与安全性”中允许这个应用。无需关闭全局安全设置。若提示找不到同级工作区，请选择完整解压文件夹。

## 通用包：先试 MATLAB GUI

完整解压通用 ZIP，在 MATLAB 将 Current Folder 切到含 `start_local_demo.m` 的包根目录，运行：

```matlab
start_local_demo
```

GUI 可以先独立使用。Harness 的环境准备和连接步骤见包内 `README.zh-CN.md`，首次准备需要联网下载 npm 依赖。因此，通用包不等同于自带聊天宿主的 macOS 便携包。

## 数据保存与退出

- 分析数据在 `Workspace/study`，Core 日志在 `Workspace/generated/journals`，聊天状态和凭据在本包 `State/harness`。
- 退出应用会请求关闭它自己启动的 MATLAB，不会关闭此前已打开的其他 MATLAB。长计算可能延后响应退出。
- 搬移前请退出应用。清理前先备份数据与日志；删除 `.app` 本身不会删除同级工作区或会话状态。

## 当前验收范围与已知限制

- 三个固定手册流程共 90 次工具调用成功；12 份完整数组与冻结基线在 `rtol=1e-8, atol=1e-9` 下相符。
- 手册独立判据为 82/85。未命中的是日照的 22.4 kyr、ETP 的 41 与 22.4 kyr 峰位；候选包保留了冻结基线的相同判定。
- macOS 成品完成聊天界面加载、同窗滤波修改、图像剖面工具及数值重放验收。实时协作目前覆盖滤波和图像剖面。
- 一次真实模型选择的线性插值调用得到 MATLAB 数值复核；固定手册流程通过不表示模型已经能自主完成整章分析。
- Core / MATLAB CLI 与 Harness 菜单 Helper 的默认实现选择尚未统一。需要复现时显式指定 `operation`，并核对日志中的有效实现。
- 本版保留历史 BuildAgeModel 端点计算等科学行为，不能把回归通过理解为所有科学方法已纠错。上游 3.2 的相关修正尚未迁入。

原始完整验收：[Actions run 46697715006](https://github.com/CinnabarCHU/Hypercinnabar/actions/runs/46697715006)。本次额外完成三个 ZIP 的 SHA-256 / CRC 检查、包内源码清单匹配、macOS 状态清理检查，以及随包 wheel 的 MCP 初始化、目录和查询检查。本轮没有重新运行 MATLAB 或真实模型 API。

## 校验

下载 ZIP 和 `SHA256SUMS` 后，在下载目录运行：

```sh
shasum -a 256 -c SHA256SUMS
```

只下载部分 ZIP 时，其他条目会提示文件不存在；请核对所下载文件对应的条目为 `OK`。

| ZIP | SHA-256 |
| --- | --- |
| 通用包 | `dcf506d3f4f327f82ecaaac59bd39a43d24e0f29fe60570eb9e5f1e2acfc1a66` |
| macOS arm64 | `c66bf2d3bfbf8221a27eb6200fd7e093a0578170ecbc70d625b32100dd77309b` |
| 验收回执 | `acd5d53865028d972e7fb3c7209d48c47e75fc8d70867273669bd6de94a02018` |
