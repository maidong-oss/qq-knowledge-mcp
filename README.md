# QQ Knowledge MCP

[![MCP 源码预览 0.2.0-rc.3-onboarding2](https://img.shields.io/badge/MCP_source-v0.2.0--rc.3--onboarding2-blue)](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2)

[下载源码 ZIP](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/QQKnowledge-0.2.0-rc.3-onboarding2-source.zip) · [SHA256 校验](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SHA256SUMS.txt) · [纯源码预发布](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2) · [配套 QQ Research Skill rc.2](https://github.com/maidong-oss/qq-research-skill/releases/tag/v0.1.0-rc.2)

**纯源码预发布。** 从合成离线试用开始，检查如何找回 QQ 群讨论的原文引用与后续更正。Windows x64 安装制品暂缓发布。

从明确授权的 QQ 群讨论、聊天记录和群文件中检索技术知识，让 Codex 回答时附上可追溯的来源。索引保存在本机；遇到后续纠正时可查看上下文。

**这是只读知识检索工具，不是 QQ 聊天机器人。** 它不会发送消息、自动回复、转发或管理群成员。

[合成离线试用](docs/SOURCE_TRIAL.md) · [English](README.en.md) · [接入 Codex](docs/INTEGRATION.md) · [常见问题](docs/FAQ.md) · [安全与隐私](SECURITY.md) · [反馈](https://github.com/maidong-oss/qq-knowledge-mcp/issues/new/choose)

> **预发布候选版 0.2.0-rc.3-onboarding2**，基于 onboarding2。安装器尚未签名；干净 Windows、正常账户凭证保护、真实 QQ/NapCat 和模型主动检索尚待单独验收。先使用合成演示。

## 快速试用

从源码安装并导入 9 条虚构消息，再做两次搜索，核对原建议、后续更正和 `qqk://` 引用。只需 Python 3.11+，测试数据随源码提供。合成试用无需登录 QQ、安装 NapCat 或连接模型。 [完整命令与验收结果](docs/SOURCE_TRIAL.md)

## Windows 双击安装（独立预发布获批后）

1. Windows 预发布获批后，从本项目的 [Releases 页面](../../releases) 下载该发行列出的 x64 安装器和同一发行的 `SHA256SUMS.txt`。当前可按纯源码预发布的试用说明从源码使用。
2. 核对文件来源和 SHA256，再双击安装。普通安装无需预装 Python、pip 或 Git，也通常无需管理员权限。SHA256 可发现文件变化，不能证明发布者身份。
3. 在安装界面选择“先安装程序”，完成后打开 QQ Knowledge，按下面的三步向导配置。
4. 关闭安装界面后，重启 Codex；在状态首页看到“Codex：已连接”后，用合成示例测试检索。

安装程序与知识库分开放在当前用户目录。安装、修复和升级会保留已有知识库与授权；遇到已修改的配置或 Skill 会提示冲突。

## 让 Codex Agent 帮忙安装

从已获批的同一 Releases 页面下载该发行列出的 Windows x64 Agent ZIP，**完整解压**到本机目录。压缩包内包含运行环境以及“安装／更新／卸载／校验 QQ知识库.cmd”，无需另装 Python、pip 或 Git。可以直接双击安装脚本，也可以把下列自然语言交给 Codex，并填写解压目录：

> 请读取【填写完整解压目录】中的安装说明，核对 SHA256、完整文件及发布来源，检查现有版本和 CODEX_HOME。我同意安装 QQ Knowledge、导入合成演示并接入 Codex。请使用合适的安装或更新脚本，保留现有知识库和配置；如果需要授权真实群、覆盖我修改的文件或处理冲突，请先停下说明。安装后检查六个工具和演示搜索，并报告结果。

已有真实群授权时，不要用合成演示覆盖配置；更新脚本会保留现有授权。命令行选项及退出码见 [Windows 指南](docs/WINDOWS.md)。

## 首次使用：三步

1. **选择知识来源**：连接 QQ 群、导入本地文件，或体验演示。演示只含虚构群和三条合成讨论。
2. **配置并授权**：离线聊天记录目前只支持 UTF-8 JSONL；也可导入文本 PDF、DOCX、ZIP 中支持的文件、文本及代码。先预览来源，再勾选已获授权的群。扫描 PDF 没有 OCR，旧 DOC、RAR/7z、嵌套 ZIP 不解析。
3. **连接 Codex**：勾选确认并点击“连接 Codex”。程序会检查服务、备份原配置并安装检索说明；未完成时不会报告连接成功。

**NapCat 上游已在 README 标记 Ending。** 截至 2026-11-30，原仓库 Releases 和 Tags 均为空，没有可从原仓库获取的新装资产。社区测试请优先选 **导入本地文件** 或 **体验演示**。已有可信本机 NapCat 的用户仍可尝试只读连接，实际兼容性尚待验收。 [NapCat 项目仓库](https://github.com/NapNeko/NapCatQQ) · [上游 Releases 状态](https://github.com/NapNeko/NapCatQQ/releases)

NapCat 是第三方项目。QQ Knowledge 仅在选择连接模式后检测本机服务。读取群名称需单独同意，群默认全部未选，消息和文件只在明确授权后读取。

## 验证与使用

在演示首页点击“测试检索”，搜索“连接池”，检查结果中的引用和后续纠正。在 Codex 中可提问：“群里对连接池超时有哪些建议？请核对后续纠正并引用来源。”

回答应包含 `qqk://` 引用，并核对群、时间、消息或文件来源。索引和历史覆盖有限；空结果不代表群内没有讨论。工具调用已做协议测试，模型是否主动搜索、正确综合纠正仍需在您的客户端单独验证。

## 更新、卸载与数据

关闭相关程序后运行新版 EXE，或从完整解压的 ZIP 运行“更新QQ知识库.cmd”。卸载可从 EXE 安装管理器或外部 ZIP 的“卸载QQ知识库.cmd”执行，**默认保留个人知识库和授权**。删除本地数据须另行明确确认；删除策略与备份注意事项见 [Windows 指南](docs/WINDOWS.md) 和 [安全说明](SECURITY.md)。

取消群授权后，后续检索会过滤该群，但旧 SQLite、备份和已提供给模型的上下文不会自动物理擦除。

## 常见问题

- **找不到 QQ 同步服务？** 原 NapCat 仓库已无安装附件，直接选择离线导入或演示即可。
- **聊天记录无法导入？** 目前仅支持每行一条消息的 UTF-8 JSONL；其他 QQ 导出格式需要先由您转换。文件选择不等于导入完成，检查成功、失败和跳过数量。
- **搜索没有结果？** 检查群授权、导入／同步结果和覆盖范围。历史不完整、文件正文未下载或解析失败都可能影响结果。
- **Codex 未连接或提示同名配置冲突？** 确认已安装并启动 Codex，核对现有配置或修改过的 Skill；程序不会强制覆盖。详见 [故障排查](docs/WINDOWS.md#故障排查)。
- **Windows 阻止运行？** 这是未签名候选版。核对来源和哈希，按组织策略处理；不要关闭系统安全防护。

开发者、macOS/Linux CLI 安装和构建见 [高级使用与开发](docs/DEVELOPMENT.md)。项目采用 [MIT 许可证](LICENSE)；请勿向公开仓库或 issue 提交真实消息、附件、数据库、群号或令牌。

## 当前测试版的已知限制

- Windows 安装器未签名；SHA256 只校验完整性，不能证明发布者身份。
- 尚未在干净 Windows 虚拟机验收普通用户安装；真实 OS DPI 切换、正常用户 DPAPI 仍需独立验证。
- 真实 QQ、NapCat 和 CDN 下载尚未验收；历史覆盖取决于客户端版本和缓存。
- Windows 源码安装在 Python 3.11 的专项并发复测中出现 3/1,600 次 SQLite 打开失败。样本使用合成数据，权限检查仍保持拒绝行为。
- MCP 协议和本地 Codex 客户端工具调用已测试，但不保证模型每次都会主动检索或正确引用。
- 扫描 PDF 无 OCR；旧 DOC、RAR/7z、嵌套 ZIP 不解析；当前是文本检索，不含语义向量检索。
- 撤销群授权不会自动物理擦除旧索引、备份或已进入模型上下文的内容。

更多细节见 [Release Notes](docs/RELEASE_NOTES.md)、[验证摘要](docs/RELEASE_VALIDATION.md) 和 [FAQ](docs/FAQ.md)。

## 架构与社区测试

本机 NapCat 或离线导入 → 按群授权 → 本机 SQLite 索引 → 只读 MCP stdio → Codex。选中的检索结果可能进入所用模型服务的上下文，请仅检索有权向该服务提供的内容。六个工具通过本地授权和固定只读接口工作。NapCat 和 SnowLuma 均不包含在安装包内。

源码基线为 `c37a95e3637280b7602edc87df1dffd0cdd262b6`。公开预览补充文档和社区测试工具。Python 包版本为 `0.2.0rc3`。Windows 安装附件、实际运行时与验收状态以单独的预发布说明为准。

[参加社区测试](docs/COMMUNITY_TESTING.md) · [提交普通反馈](../../issues/new/choose) · [私密报告安全问题](SECURITY.md) · [构建验证摘要](docs/RELEASE_VALIDATION.md)
