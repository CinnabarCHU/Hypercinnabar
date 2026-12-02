# Newark 试验资料来源

## 数据与方法配置

- 数据：[Acycle 固定提交 dcba427 的原始 TXT](https://github.com/mingsongli/acycle/blob/dcba4279168745b563e0535b954297023dd62fc7/data/Examples/Example-LateTriassicNewarkDepthRank.txt)。轻量包的 GUIDE 基线中也保留字节一致的副本。
- 单位：[上游 AC.m 的 `menu_example_Newark_Callback`](https://github.com/mingsongli/acycle/blob/dcba4279168745b563e0535b954297023dd62fc7/code/guicode/AC.m) 标注 `Depth (m)` 和 `Depth Rank`。
- [Acycle 用户手册](https://acycle.org/docs/Acycle_Users_Guide.pdf) 的 Basic Series / Examples 介绍此示例，并将其归于 Olsen and Kent（1996）。不在本包重新分发大型手册。
- 演示方案：[固定版本的 Newark manifest](https://github.com/JFjifang/Acycle_Harness/blob/eefe06cf83dea1799e91fe5475e6b774d2e3f077/demo/newark-0.5.1/manifest.json)。随包 `recipe.json` 摘取其数据定义、参数和解释边界；不是一份已运行的 0.7.2 回执。
- [完整的历史文献核对与参数差异表](https://github.com/JFjifang/Acycle_Harness/blob/eefe06cf83dea1799e91fe5475e6b774d2e3f077/demo/newark-0.5.1/SOURCES.md)。此 TXT 与论文每个原始井段、层位的逐行对应尚未建立。

## 用于理解演示的主要论文

| 文献 | 本例中的用途 | 链接 |
| --- | --- | --- |
| Olsen (1986), Science | Newark 长周期与周期层级的经典研究背景 | https://doi.org/10.1126/science.234.4778.842 |
| Olsen & Kent (1996) | Depth Rank 及其周期分析背景；手册的数据归属 | https://doi.org/10.1016/0031-0182(95)00171-9 |
| Kent & Olsen (1999) | 约 60 m 长周期滤波候选的区域背景 | https://doi.org/10.1029/1999JB900076 |
| Kent et al. (2018), PNAS | 区域 405 kyr 周期的独立年代学背景，不是此文件逐点定年 | https://doi.org/10.1073/pnas.1800891115 |
| Li et al. (2018), EPSL | COCO/eCOCO 联合相关性、显著性与分辨项数的方法背景 | https://doi.org/10.1016/j.epsl.2018.08.041 |

这是一份演示启动包。论文、旧版运行结果和当次计算各自保留来源；论文结果不能替代本轮 Monte Carlo 输出。

## 联网问题的配置依据

- 原轻量包的 Acycle preset 只加载 Acycle、文件读取、skill 读取、展示和询问工具，没有 `dsh-tool-web`。
- [官方 0.2.2-rc.5 Web App 组合](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/bundle/web-app/cordis.patch.yml) 禁用宿主级 `tool-web`，由各 Agent preset 分别加载工具。
- [官方标准 preset](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/bundle/web-app/presets/standard.patch.yml) 加载 `@deepseek-ai/dsh-tool-web`。
- [官方 web 工具说明](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.5/packages/web/tool-web/README.zh.md) 说明工具注册、搜索/抓取提供方和鉴权就绪的区别。

修订 0.7.2-2 补上这个 preset 项。它不会替你选择新的收费服务、写入新密钥或修改代理设置。
