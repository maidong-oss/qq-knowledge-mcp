# 社区测试 / Community testing

[中文](#中文) · [English](#english)

## 中文

### 1. 下载并校验纯源码预发布

从 [Source-only 预发布](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2) 获取以下三个手动上传的附件。

| 附件 | 用途 |
| --- | --- |
| [QQKnowledge-0.2.0-rc.3-onboarding2-source.zip](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/QQKnowledge-0.2.0-rc.3-onboarding2-source.zip) | 对应发行提交的源码与合成样例 |
| [SOURCE_TRIAL.md](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SOURCE_TRIAL.md) | 离线试用命令与预期结果 |
| [SHA256SUMS.txt](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SHA256SUMS.txt) | 校验源码 ZIP 与试用说明 |

按清单核对两个文件的 SHA256 后解压源码 ZIP。GitHub 自动生成的 Source code ZIP 与 tar.gz 独立于这三个附件，也不使用这份清单的哈希。

### 2. 按 SOURCE_TRIAL.md 完成合成离线试用

直接使用 [SOURCE_TRIAL.md](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SOURCE_TRIAL.md) 中适用于本机的命令。准备 Python 3.11+。安装依赖需要联网，其后可离线试用，无需 QQ、NapCat、Codex 登录或模型会话。

用九条合成消息核对导入、搜索和引用。第一条查询应找回暂定 12 秒的消息 `qqk://group/10001/message/101`。第二条查询应找回撤回旧建议并采用 47 秒的回复 `qqk://group/10001/message/109`。

### 3. 可选 · 联合试用 QQ Research Skill rc.2

使用独立的 Codex 测试项目。按配套 Skill 的安装说明配置 `qq-research`，保留自行修改的同名 Skill，然后按集成说明接入本地 MCP 和合成索引。可用中性问题观察模型是否主动搜索、查看上下文、识别纠正及准确引用。 [Skill rc.2 预发布](https://github.com/maidong-oss/qq-research-skill/releases/tag/v0.1.0-rc.2) · [Skill 安装说明](https://github.com/maidong-oss/qq-research-skill/releases/download/v0.1.0-rc.2/INSTALL.md) · [MCP 集成说明](INTEGRATION.md)

默认试用验证 CLI 导入、搜索与引用。已有 MCP stdio 协议测试可单独核对工具调用。原生 Codex 模型的自主检索、采纳纠正和引用仍待独立验收。真实 QQ/NapCat/CDN 也尚未完成验收。

### 后续 Windows 单独预发布

EXE 和 Agent ZIP 暂未发布。图形向导、Windows 标准账户安装、升级、卸载和 DPAPI 留待独立 Windows 预发布验证。

### 提交反馈

填写发行版本、操作系统及 Python 版本、失败步骤、脱敏错误和最小合成复现。若参加可选模型试用，再注明实际工具调用、答案与引用。请勿上传真实群号、消息、附件、数据库、令牌、模型完整会话、配置或本机路径。 [社区反馈](https://github.com/maidong-oss/qq-knowledge-mcp/issues/new/choose) · [私密安全反馈](../SECURITY.md)

## English

### 1. Download and verify the source-only preview

Get these three uploaded assets from the [source-only pre-release](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2).

| Asset | Purpose |
| --- | --- |
| [QQKnowledge-0.2.0-rc.3-onboarding2-source.zip](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/QQKnowledge-0.2.0-rc.3-onboarding2-source.zip) | Source at the release commit and synthetic fixtures |
| [SOURCE_TRIAL.md](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SOURCE_TRIAL.md) | Offline trial commands and expected results |
| [SHA256SUMS.txt](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SHA256SUMS.txt) | Checksums for the source ZIP and trial guide |

Verify both files against the manifest, then extract the source ZIP. GitHub generates its Source code ZIP and tar.gz separately. Their hashes are outside this manifest.

### 2. Follow SOURCE_TRIAL.md for the synthetic offline trial

Use the commands for your platform in [SOURCE_TRIAL.md](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SOURCE_TRIAL.md). You need Python 3.11+ and internet access to install dependencies. The trial then runs offline without QQ, NapCat, a Codex login, or a model session.

Verify import, search, and citations with nine synthetic messages. The first search should recover the provisional 12-second recommendation at `qqk://group/10001/message/101`. The second should recover the reply withdrawing it and adopting 47 seconds at `qqk://group/10001/message/109`.

### 3. Optional · Try QQ Research Skill rc.2 with MCP

Use a separate Codex test project. Follow the Skill's installation guide for `qq-research`, preserve any customized copy, and use the integration guide to connect the local MCP server and synthetic index. Ask a neutral question and record whether the model searches on its own, checks context, adopts the correction, and cites it accurately. [Skill rc.2 pre-release](https://github.com/maidong-oss/qq-research-skill/releases/tag/v0.1.0-rc.2) · [Skill installation](https://github.com/maidong-oss/qq-research-skill/releases/download/v0.1.0-rc.2/INSTALL.md) · [MCP integration](INTEGRATION.md)

The default trial checks CLI import, search, and citations. Existing MCP stdio protocol tests cover tool calls separately. Native Codex autonomous retrieval, correction handling, and citation selection still need independent validation. Live QQ/NapCat/CDN testing is also pending.

### Future Windows pre-release

The EXE and Agent ZIP remain unpublished. The GUI wizard, standard-account installation, updates, uninstallation, and DPAPI are intended for a separate Windows pre-release.

### Report results

Include the release version, operating system and Python version, failing step, redacted error, and minimal synthetic reproduction. For the optional model trial, include observed tool calls, the answer, and its citations. Keep real group IDs, messages, attachments, databases, credentials, full model transcripts, configuration, and local paths private. [Community feedback](https://github.com/maidong-oss/qq-knowledge-mcp/issues/new/choose) · [Private security reports](../SECURITY.md)

