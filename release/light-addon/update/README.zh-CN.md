# 累积修复补丁 0.7.2-3

适用：已安装 Acycle 轻量包 0.7.2-1 或 0.7.2-2。仍支持官方 Harness 0.2.1-rc.3 / 0.2.2-rc.5。本补丁包含 GUI 示例路径和错误处理修复，同时保留网页工具和 Newark 数据。无需先安装上一补丁，也无需重装 Python。

1. 解压本 ZIP，保持内部结构。
2. 用 Cmd+Q 完全退出官方 DeepSeek Harness。
3. 双击 `Repair.command`，选择原轻量包根目录，即同时包含 `Install.command`、`setup.py` 和 `state/` 的文件夹。不要选择本补丁目录或 workspace。
4. 重新打开 Harness，选择原研究目录，新建 Acycle MATLAB 会话。需要 GUI 联动时，运行原目录的 `Open-Acycle.command`。

补丁保留 Python、MATLAB 和研究目录配置，备份 setup.py 与 addon_bridge.py，通过官方插件管理器重新注册。Newark 数据与步骤位于原研究目录的 `Newark_Demo/`。已有研究数据和计算结果不会被清除；原 `Remove.command` 仍可卸载插件。

GUI 打开自带示例时，会核对原发行文件并按原字节复制进研究目录，再使用复制后的路径。普通外部文件仍需先拖进会话并通过附件工具导入。参数、路径和连接错误将返回简短诊断；科学计算失败仍保留 run_id。

此版本已用受控桌面协议测试相同的 Newark 输入调用；真实 MATLAB 窗口和数值结果仍需在本机检查。联网沿用官方 App 已有提供方和凭据。若原安装脚本、桥接脚本或目标数据被自行修改，补丁会提示冲突而不覆盖。
