# 社区测试 / Community testing

## 安装 / Installation

从同一预发布下载 EXE 或 Agent ZIP 和 `SHA256SUMS.txt`，先核对哈希。使用独立 Windows 标准账户验证首装、三步向导、合成演示和默认保留知识库的卸载。若 Windows 拦截未签名安装器，记录提示并停止该项。 [Windows 验收清单](WINDOWS_ACCEPTANCE.md)

Verify the Windows package against the checksums from the same release. Use a Windows standard account. Test first install, the wizard, the synthetic demo and data retention on uninstall. If Windows blocks the unsigned installer, record the prompt and stop that check.

## 自主检索与引用 / Model retrieval and citations

1. `QQKnowledge-community-test-c37a95e.zip` 是历史测试包。脚本只接受 SHA256 为 `2db21b47a83f4d98efdee5962260448a0544033d795e2aed66b2a4afaacf5548` 的原 Agent ZIP。011 的 CPython 3.14.10 构建沿用相同文件名，使用不同哈希。请为该构建等待单独匹配的合成测试包。
2. 用交互式 Windows 标准账户登录 Codex，在测试包目录通过 PowerShell 7 运行 `& .\RUN_MODEL_ACCEPTANCE.ps1`。无需 QQ 或 NapCat。脚本先跑无 MCP 对照，成功后才导入九条合成消息并发出中性问题。
3. 读取生成的 `ORDER007_EVIDENCE.json`，验证对照通过、`qq_search` 和 `qq_get_context` 实际调用成功。人工核对答复明确撤回 12 秒、采用 47 秒并引用 `qqk://group/10001/message/109`。离线准备模式不运行模型回合。

The historical `c37a95e` kit accepts only the Agent ZIP identified by the SHA256 above. The 011 CPython 3.14.10 build uses the same filename with a different hash and needs its own matching test kit. Run the matching kit in interactive PowerShell 7 with Codex signed in as a Windows standard user. It runs an empty-MCP control before the neutral prompt. Check for actual search and context calls, a clear retraction of 12 seconds, adoption of 47 seconds, and the original correction URI above.

## 反馈 / Reporting

从 Issues 选择对应表单，填写版本、操作系统、账户类型、附件类型、最小合成复现和实际结果。模型反馈请摘录对照、工具状态、结论和引用。NapCat 反馈使用上游版本、只读动作名和脱敏状态码。保留失败和未运行的原始状态。

Share extracted statuses only. Keep raw logs, model transcripts, credentials, real messages, group and account IDs, attachments, databases, signed URLs, config files and private paths out of public Issues. Report vulnerabilities privately. [Security](../SECURITY.md)
