# 已安装轻量包的小补丁：网页工具 + Newark 数据

适用：已经成功安装 `Acycle_Harness_Light_0.7.2-1` 的用户。仍要求官方 Harness 0.2.1-rc.3 或 0.2.2-rc.5。本补丁不包含 Python、MATLAB、Node 或重复的完整 Acycle 代码。

1. 将本补丁 ZIP 解压到任意目录，保持内部结构。
2. 用 Cmd+Q 完全退出官方 DeepSeek Harness。
3. 双击 `Update-Web.command`，在文件夹选择框中选择**原来的轻量包根目录**，即同时包含 `Install.command`、`setup.py` 和 `state/` 的文件夹。不要选本补丁目录或 `workspace/`。
4. 重新打开官方 Harness，**新建 Acycle MATLAB 会话**。旧会话可能保留原来的工具集合。

补丁会核对原安装脚本，保留一份 `state/setup.before-web.py`，更新接入配置并通过官方 App 内置插件管理器重新安装。它为 Acycle 模式增加官方 `web_search` / `web_fetch`，沿用宿主已配置的提供方和凭据；不会更换模型、设置新密钥或修改 shell 配置。

数据与试验说明复制到你原来配置的 `workspace/Newark_Demo/`（自定义工作目录同理）。原工作目录、MATLAB 路径和已有结果保持。相同文件可重复运行，发现不同内容则停止而不覆盖。

网页抓取与搜索分开验证：若抓取能用而搜索仍报鉴权错误，请检查官方 App 的 Web 搜索提供方设置；第三方聊天模型的 key 不一定兼作搜索 key。工具仍缺失时，先确认确实新建了 **Acycle MATLAB** 会话。无需为此重装 Python。

原轻量包的 `Remove.command` 仍可卸载升级后的 Acycle 插件；研究数据继续保留。若原 `setup.py` 被你自行修改过，补丁会停止，避免覆盖你的修改。
