# 公开文档链接及发行附件审查 / Documentation link audit

核验日期 2026-12-07（北京时间）。审查从公开 `main` 的 `b70931b4af1520946d899a68af469c930b82fc47` 开始，覆盖根目录文档、`docs/`、插件 README、合成示例和 Issue 表单中与下载、安装、试用相关的指引。

## 当前公开附件

GitHub API 返回以下三个手动上传的附件，标签指向 `fd25074173f380079bd93b4252280093146d1996`。匿名下载均返回 HTTP 200。下载字节的 SHA256 与 GitHub 发布记录相符，前两个文件也与发行校验清单相符。GitHub 自动生成的源码归档单列。 [发行页](https://github.com/maidong-oss/qq-knowledge-mcp/releases/tag/source-v0.2.0-rc.3-onboarding2)

| 附件 | HTTP | SHA256 |
| --- | --- | --- |
| [QQKnowledge-0.2.0-rc.3-onboarding2-source.zip](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/QQKnowledge-0.2.0-rc.3-onboarding2-source.zip) | 200 | `9eab954ec62aa69ff011c888d3f61e0a5de73fa1e178b6e2cd9350102d8127a8` |
| [SOURCE_TRIAL.md](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SOURCE_TRIAL.md) | 200 | `6d35cb9eb015673b1c36af24f8cdfd421dbe7b8b78949d7278efbdca666cb7cb` |
| [SHA256SUMS.txt](https://github.com/maidong-oss/qq-knowledge-mcp/releases/download/source-v0.2.0-rc.3-onboarding2/SHA256SUMS.txt) | 200 | `c82ee693f4a682aa2709cb1b21c77349d95d572fee09de7705f2509e45f90c59` |

## 一致性检查与修正

| 入口 | 核对结果 |
| --- | --- |
| [中文首页](../README.md) 与 [English README](../README.en.md) | 同一源码版、三个附件、同一个社区测试入口。GUI 三步、更新卸载和未签名说明均归入未来 Windows 章节。 |
| [社区测试](COMMUNITY_TESTING.md) | 中英文下载链接和先后顺序一致。默认试用只引用发行附件 `SOURCE_TRIAL.md`，没有重复命令。旧 `c37a95e` 测试包和配套 Agent ZIP 步骤从当前指南移除，可在历史提交追溯。 |
| [源码试用](SOURCE_TRIAL.md) 与 [开发指南](DEVELOPMENT.md) | 发行说明附件、源码 ZIP 内说明和当前仓库说明字节一致。开发指南的另一套演示命令改为链接到同一说明。 |
| [安装教程](INSTALL.md)、[Windows 指南](WINDOWS.md)、[更新与卸载](UPDATE_UNINSTALL.md)、[Windows 验收](WINDOWS_ACCEPTANCE.md) | 页面开头标注未来独立 Windows 预发布，当前试用指向源码。候选制品文件名只供未来办理安装验收。 |
| [FAQ](FAQ.md)、[发行说明](RELEASE_NOTES.md)、[验证摘要](RELEASE_VALIDATION.md) | 源码试用优先。Windows 交付、签名和标准账户验收归入未来发行，经保留的旧测试数据仍有版本归属。 |
| 历史验证报告、插件 README、集成说明、Issue 表单 | 核对相关安装和下载指引。历史报告描述各自候选的验收和交付记录。源码与 Skill 入口对应各自发行。 |

Skill rc.2 的发行页及三个资产地址、NapCat 仓库与 Releases，以及版本徽章实测返回 HTTP 200。普通反馈入口和私密安全反馈入口在匿名访问时进入 GitHub 登录。相对文档链接及本轮涉及的锚点已通过本地核对。 [Skill rc.2](https://github.com/maidong-oss/qq-research-skill/releases/tag/v0.1.0-rc.2) · [NapCat 上游 Releases](https://github.com/NapNeko/NapCatQQ/releases) · [反馈表单](https://github.com/maidong-oss/qq-knowledge-mcp/issues/new/choose) · [安全反馈](../SECURITY.md)

## 源码试用复验

在新解压目录用 Python 3.13.11 创建虚拟环境，直接执行发行说明的 Windows PowerShell 代码块。安装成功，导入 9 条合成记录，其他导入计数均为 0。首个查询返回 12 秒暂定建议 `qqk://group/10001/message/101`。第二个查询找到回复 101 的更正，撤回 12 秒并采用 47 秒，引用为 `qqk://group/10001/message/109`。macOS/Linux 代码块沿用发行说明，本次未在本地逐条运行。

这些结果属于 CLI，也可结合 CI 的 MCP 协议测试验证工具边界。真实 QQ/NapCat/CDN、原生 Codex 模型主动检索与引用、干净 Windows 标准账户安装及 DPAPI 仍需独立验收。

