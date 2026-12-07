# QQ Knowledge MCP

[![MCP 源码预览 0.2.0-rc.3-onboarding2](https://img.shields.io/badge/MCP_source-v0.2.0--rc.3--onboarding2-blue)](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2)

**纯源码预发布。** 从合成离线试用开始，检查搜索能否找回 QQ 群讨论的原文引用与后续更正。Windows x64 安装制品暂缓发布。

[下载源码 ZIP](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/QQKnowledge-0.2.0-rc.3-onboarding2-source.zip) · [试用说明](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SOURCE_TRIAL.md) · [SHA256 校验](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SHA256SUMS.txt) · [纯源码预发布](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2)

[English](README.en.md) · [社区测试](docs/COMMUNITY_TESTING.md) · [接入 Codex](docs/INTEGRATION.md) · [常见问题](docs/FAQ.md) · [安全与隐私](SECURITY.md)

从明确授权的 QQ 群讨论、聊天记录和群文件中检索技术知识，让 Codex 回答时附上可追溯的来源。索引保存在本机，遇到后续纠正时可查看上下文。工具只读取 QQ 数据，不发送消息、自动回复、转发或管理群成员。

## 快速试用

下载并校验上述源码 ZIP 与试用说明，解压后按 `SOURCE_TRIAL.md` 使用 Python 3.11+ 安装，从九条虚构消息找回原建议和后续更正。依赖安装完成后可离线运行，无需登录 QQ、安装 NapCat 或接入模型。 [社区测试指南](docs/COMMUNITY_TESTING.md)

试用核对 CLI 导入、搜索与 `qqk://` 引用。已有 MCP 协议测试覆盖工具调用。若想观察原生 Codex 是否主动搜索并正确引用，可参加 Skill rc.2 联合试用，这项模型验收仍待完成。 [本版验证](docs/RELEASE_VALIDATION.md) · [配套 QQ Research Skill rc.2](https://github.com/maidong-oss/qq-research-skill/releases/tag/v0.1.0-rc.2)

## 架构与授权

本地导入或可信本机 NapCat → 按群授权 → 本机 SQLite → 只读 MCP stdio → Codex。六个工具实行默认拒绝与固定的只读动作白名单。检索片段可能进入所用模型服务的上下文，只提供有权分享的内容。取消授权会过滤后续检索，旧索引、备份及已送入模型的上下文仍可能保留。 [安全与隐私](SECURITY.md)

离线聊天记录支持 UTF-8 JSONL。文本 PDF、DOCX、ZIP 中受支持的文件、文本及代码也可索引。扫描 PDF 无 OCR，旧 DOC、RAR/7z 和嵌套 ZIP 不受支持。索引覆盖不全时，空结果无法证明没有相关讨论。 [常见问题](docs/FAQ.md)

NapCat 为第三方项目。上游已标记 Ending，截至 2026-11-30，原仓库 Releases 没有安装附件。建议先试用离线样例。已有可信本机服务的用户可尝试只读连接，真实 QQ/NapCat 和 CDN 下载尚待验收。 [NapCat 仓库](https://github.com/NapNeko/NapCatQQ) · [上游 Releases](https://github.com/NapNeko/NapCatQQ/releases)

Windows 源码安装在 Python 3.11 的专项并发复测中出现 3/1,600 次 SQLite 打开失败。测试使用合成数据，权限检查维持拒绝行为。 [验证摘要](docs/RELEASE_VALIDATION.md)

## 未来独立 Windows 预发布

当前发行仅提供源码。以下流程适用于未来获批的 Windows x64 EXE 或 Agent ZIP。图形向导依次选择来源、确认授权或导入，再连接 Codex。更新、卸载默认保留本地知识库和授权，删除数据需另行确认。候选安装器未签名，SHA256 校验只能验证完整性。干净 Windows 普通用户安装、OS DPI 和正常用户 DPAPI 仍待验收。 [Windows 候选版参考](docs/WINDOWS.md) · [更新与卸载参考](docs/UPDATE_UNINSTALL.md)

## 开发与反馈

Python 包版本为 `0.2.0rc3`。开发者安装、macOS/Linux CLI 和构建见开发文档。普通反馈只提交合成复现和脱敏信息。 [开发指南](docs/DEVELOPMENT.md) · [MIT 许可证](LICENSE) · [社区反馈](https://github.com/maidong-oss/qq-knowledge-mcp/issues/new/choose) · [私密安全反馈](SECURITY.md)

