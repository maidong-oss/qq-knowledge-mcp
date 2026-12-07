# 社区候选验证摘要

源码预览以 `c37a95e3637280b7602edc87df1dffd0cdd262b6` 为基线，并补充文档、表单和社区验收资料。下面的 004 结果对应原始 Windows 制品。

| 004 历史验证项目 | `c37a95e` 的结果 |
| --- | --- |
| Tests | 11/11 作业通过，涵盖 Windows、Ubuntu、macOS Intel 的 Python 3.11–3.13，以及 Windows bundle、Schema 与依赖审计 |
| Windows 安装生命周期 | CI 11/11 通过，覆盖 ZIP 首装、EXE ↔ ZIP 升级、配置冲突、失败保护和卸载保留数据 |
| Windows SQLite 并发 | 三个 Python 版本各 1,600 次打开，合计 4,800 次，0 失败 |
| MCP 与合成纠错 | 四个读取工具成功，两项刷新在离线状态按预期拒绝。协议测试取回 `qqk://group/10001/message/109` |

011 Windows 候选使用 CPython 3.14.10 x64。通用 CI 11/11、Windows 安装验收 11/11、冻结程序 MCP 和运行时并发测试均通过。额外的 Windows 源码兼容测试出现 Python 3.11.9 并发 3/1,600 次失败，Python 3.12 和 3.13 各为 0/1,600。Windows 制品暂未发布。

**独立待验收**　真实 QQ/NapCat/CDN、Codex 自主检索与引用、macOS arm64。干净 Windows 标准账户首装和正常账户 DPAPI 归入未来 Windows 预发布验收，候选安装器未签名。当前社区试用使用源码和合成数据。

[参加社区测试](COMMUNITY_TESTING.md) · [发布说明](RELEASE_NOTES.md)
