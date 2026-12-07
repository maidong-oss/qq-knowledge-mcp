# Windows 一键验收脚本

当前公开发行仅提供源码。请先按 [社区测试指南](COMMUNITY_TESTING.md) 完成合成试用。 本页用于未来独立 Windows 预发布的候选制品验收。

`WINDOWS_ACCEPTANCE.ps1` 用于在隔离临时目录中验证最终 Windows 发布包。脚本只使用合成演示数据，不读取真实 QQ 群、NapCat 或用户 Codex 配置。

## 前置条件

- Windows 10/11 x64。
- 普通交互式用户会话；不要在受限服务账户、低完整性沙箱或远程无桌面会话中运行。
- 将以下文件放在同一目录：
  - `WINDOWS_ACCEPTANCE.ps1`
  - `QQKnowledge-0.2.0-rc.3-onboarding2-windows-x64-setup.exe`
  - `QQKnowledge-0.2.0-rc.3-onboarding2-windows-x64.zip`
  - `SHA256SUMS.txt`

无需预装 Python、pip 或 Git。Codex 可选；脚本使用自定义 `CODEX_HOME` 和 Skill 目录，不修改用户现有 Codex 配置。

## 运行

在文件所在目录打开 PowerShell：

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\WINDOWS_ACCEPTANCE.ps1 -KeepWorkingDirectory
```

`RemoteSigned` 只作用于本次 PowerShell 子进程，不修改持久策略；组织策略仍优先。若已审核脚本仍被组织策略阻止，请管理员批准，不能使用 Bypass 绕过。

校验失败、内置校验失败或首次安装失败时立即停止，不会继续执行安装。`-SkipSha256` 不会执行安装或报告通过。`WorkRoot` 必须是尚不存在的新目录；为避免误删，验收目录始终保留。

## 验证范围

1. EXE 和 Agent ZIP 与 `SHA256SUMS.txt` 一致。
2. Agent ZIP 内置逐文件校验。
3. ZIP 首次安装、合成演示导入和 Codex 配置接入。
4. 重复安装不会覆盖个人知识库。
5. MCP 安装状态检查。
6. 修改过的 Skill 默认阻止更新，明确确认后备份并替换。
7. ZIP 安装后由 EXE 升级。
8. EXE 安装后由 ZIP 升级。
9. 自定义 `CODEX_HOME` 和 Skill 目录。
10. 卸载后保留知识库并保留其他 MCP 配置。
11. 篡改安装包会阻止安装且不生成新配置。

## 结果

- 全部通过时退出码为 `0`，输出包含 `WINDOWS ACCEPTANCE PASSED`。
- 任一失败时退出码为 `1`，临时目录和 `acceptance-results.json` 会保留。
- 验收目录始终保留；`-KeepWorkingDirectory` 为兼容既有调用保留。
- 失败记录中不要加入真实 QQ 消息、群号、附件、数据库、令牌或私有路径。

Windows CI 的自动构建/安装测试与普通用户逐按钮验收仍需分开记录；本脚本也不覆盖真实 QQ/NapCat、DPAPI 跨账户迁移、代码签名或模型主动检索质量。
