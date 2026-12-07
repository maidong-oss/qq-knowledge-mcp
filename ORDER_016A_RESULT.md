# 016 / 016-A 执行报告

日期 2026-12-07（北京时间）。公开仓库 `maidong-oss/qq-knowledge-mcp`。

## 文档修正

- 中文和英文 README 继续以纯源码预发布为首页定位，使用同一社区测试入口，直接提供源码 ZIP、同版试用说明和校验清单。GUI 三步、更新卸载、未签名风险均归入未来独立 Windows 预发布。 [中文首页](README.md) · [English](README.en.md)
- 社区指南去除历史 Agent ZIP 试用流程。默认试用统一使用 `SOURCE_TRIAL.md`。Skill rc.2 联合试用为可选内容，区分 CLI、MCP 协议和原生模型行为。 [社区测试](docs/COMMUNITY_TESTING.md)
- 安装教程、Windows 指南、更新卸载、Windows 验收、FAQ、开发指南、发行说明和验证摘要同步明确适用范围。当前公开发行的标签和附件校验保持一致。 [审查报告](docs/DOC_LINK_AUDIT.md)

文档修正提交 `0ef1cdd38a39fc8fa3008a799756739008fb9e9a`，从 `b70931b4af1520946d899a68af469c930b82fc47` 快进至公开 `main`。该提交的 12 个文件均为 Markdown，公开字节与本地交付副本逐件相符。本报告随后作为独立文档提交。 [GitHub 文档提交](https://github.com/maidong-oss/qq-knowledge-mcp/commit/0ef1cdd38a39fc8fa3008a799756739008fb9e9a) · [main 的 Tests 运行记录](https://github.com/maidong-oss/qq-knowledge-mcp/actions/workflows/test.yml?query=branch%3Amain)

## 实际验证

| 项目 | 结果 |
| --- | --- |
| 当前 [纯源码预发布](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2) | 标签指向 `fd25074173f380079bd93b4252280093146d1996`。三个手动上传附件匿名下载均为 HTTP 200。 |
| `QQKnowledge-0.2.0-rc.3-onboarding2-source.zip` | `9eab954ec62aa69ff011c888d3f61e0a5de73fa1e178b6e2cd9350102d8127a8` |
| `SOURCE_TRIAL.md` | `6d35cb9eb015673b1c36af24f8cdfd421dbe7b8b78949d7278efbdca666cb7cb` |
| `SHA256SUMS.txt` | `c82ee693f4a682aa2709cb1b21c77349d95d572fee09de7705f2509e45f90c59` |
| 源码试用 | 从发行 ZIP 解压，用 Python 3.13.11 执行实际 PowerShell 步骤。导入 9 条合成消息，其他计数均为 0。查到暂定 12 秒的 `qqk://group/10001/message/101` 和撤回 12 秒、采用 47 秒的回复 `qqk://group/10001/message/109`。 |
| 已安装 wheel 冒烟 | 本机运行 `python -I scripts/smoke_installed.py` 通过，覆盖 CLI、DOCX、stdio 初始化、发现六个工具及搜索调用。 |
| [GitHub Tests #47759286788](https://github.com/maidong-oss/qq-knowledge-mcp/actions/runs/47759286788) | 11/11 成功。Windows、Ubuntu、macOS Intel 各通过 Python 3.11、3.12、3.13，另有 Windows bundle、Schema 与依赖审计。该运行绑定上面的文档修正 SHA。 |

## 剩余验收

真实 QQ/NapCat/CDN、原生 Codex 模型自主检索与引用仍待验收。文档中的 macOS/Linux 试用命令沿用已发行说明，本次本机复验使用 PowerShell，跨平台工具覆盖见 CI。Windows 二进制继续暂缓，标准用户安装、升级、卸载、正常账户 DPAPI 和签名留待独立 Windows 发行。
