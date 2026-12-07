# Windows 安装教程（未来独立预发布）

当前公开发行仅提供源码。请先按 [社区测试指南](COMMUNITY_TESTING.md) 完成合成试用。 以下步骤供独立 Windows 预发布获批并提供对应附件后使用，适用 Windows 10/11 x64。

## 1. 下载并校验

独立 Windows 预发布获批后，从该发行下载其列出的安装附件和同版校验清单。以下为候选文件名：

- `QQKnowledge-0.2.0-rc.3-onboarding2-windows-x64-setup.exe`
- 或 `QQKnowledge-0.2.0-rc.3-onboarding2-windows-x64.zip`
- `SHA256SUMS.txt`

PowerShell 校验示例：

```powershell
Get-FileHash .\QQKnowledge-0.2.0-rc.3-onboarding2-windows-x64-setup.exe -Algorithm SHA256
Get-Content .\SHA256SUMS.txt
```

哈希必须与清单一致。SHA256 只能发现损坏或替换，不能替代发布者签名。

## 2. 方式 A：EXE 双击安装

1. 双击 EXE。普通安装无需 Python、pip、Git 或管理员权限。
2. 在安装管理器中确认安装位置与操作；建议首次先选择只安装程序，再打开 QQ Knowledge。
3. 在首次使用向导中完成来源选择、授权和 Codex 连接。
4. 完成后重启 Codex，并在状态首页确认 Codex 已连接。

安装程序默认位于 `%LOCALAPPDATA%\Programs\QQKnowledge`，个人知识库位于独立目录 `%LOCALAPPDATA%\QQKnowledge`。两者不应互相嵌套。

## 3. 方式 B：Agent ZIP 安装

1. 将 ZIP **完整解压**到独立目录，不要在压缩包预览窗口内运行。
   该 ZIP 使用标准 UTF-8 文件名标志和正斜杠目录分隔符，Windows 资源管理器、PowerShell Expand-Archive 和 Python zipfile 均可正确解压中文脚本。
2. 双击 `校验QQ知识库.cmd` 核对包内全部文件。
3. 双击 `安装QQ知识库.cmd`，或把 README 中的自然语言指令交给 Codex。
4. 安装、更新和卸载默认保留现有知识库与授权。
5. Agent 只能执行用户已明确同意的操作；遇到真实群授权、冲突或删除数据时必须停下询问。

ZIP 内包含完整运行环境，无需 Python、pip 或 Git。中文脚本包括安装、更新、卸载和校验。

## 4. 首次使用三步

1. **选择来源**：QQ 群、本地文件或合成演示。演示只含虚构数据。
2. **配置并授权**：QQ 模式需用户已有本机 NapCat 服务；离线模式仅支持 UTF-8 JSONL 聊天记录和受支持的文档。群默认未选，逐群勾选后才允许检索。
3. **连接 Codex**：备份配置、安装 `qq-research` Skill，并运行 stdio 六工具和搜索自检。失败时不会报告成功。

## 5. 验证

在演示首页搜索 `连接池`，结果应包含 `qqk://` 引用和后续纠正。重启 Codex 后可以提问：

> 群里关于连接池超时有哪些建议？请核对后续纠正并引用来源。

协议测试不等于模型一定会主动搜索；请在实际客户端单独确认。

## 6. NapCat

截至 2026-11-30，原 NapCat 仓库 README 标记 Ending，原发行页没有安装附件。新用户可直接选择 **导入本地文件** 或 **体验演示**。只有已有可信本机同步服务时才需要配置 QQ 模式。 [NapCat 上游](https://github.com/NapNeko/NapCatQQ) · [原发行页](https://github.com/NapNeko/NapCatQQ/releases)

## 7. 下一步

- [更新、回滚与卸载](UPDATE_UNINSTALL.md)
- [常见问题与故障排查](FAQ.md)
- [Windows 详细指南](WINDOWS.md)
- [安全与隐私](../SECURITY.md)
