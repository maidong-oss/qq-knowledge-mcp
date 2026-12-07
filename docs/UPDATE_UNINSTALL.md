# Windows 安装包的更新、回滚与卸载

当前公开发行仅提供源码。请先按 [社区测试指南](COMMUNITY_TESTING.md) 完成合成试用。 以下步骤适用于独立 Windows 预发布获批后的 EXE 或 Agent ZIP 安装。

## 更新

关闭 Codex、QQ Knowledge 和其他占用程序文件的窗口。

- EXE 安装：运行新版本 EXE，选择安装/更新。
- Agent ZIP：完整解压新版本 ZIP，运行 `更新QQ知识库.cmd`。
- 更新前会检查旧版本、完整性和活动接入；新程序先写入独立版本目录，通过 MCP 健康检查后才切换注册。
- 默认保留知识库、授权、Codex 其他配置和旧版本目录。
- 不允许自动降级。未知旧版本、同名 MCP、用户修改过的 Skill 或异常事务会停止并要求人工核对。

当前版本不创建 Windows 设置应用的卸载入口；请保留外部 EXE 或完整 ZIP 作为管理入口。

## 卸载与数据保留

默认卸载只移除程序和有所有权记录的 Codex/Skill 接入：

- EXE：重新运行安装管理器，选择卸载。
- ZIP：运行 `卸载QQ知识库.cmd`。
- 默认保留 `%LOCALAPPDATA%\QQKnowledge` 下的知识库、授权、配置、备份和操作记录。
- 其他 MCP 配置、未知同名接入、用户修改过的 Skill 和旧版本目录不会被静默删除。

明确删除数据的命令是：

```text
卸载QQ知识库.cmd --non-interactive --confirm --delete-data --confirm-delete-data
```

`--confirm-delete-data` 必须由用户本人确认，Agent 不得自行添加。删除只针对程序已知的个人 profile、SQLite 及辅助文件，不删除原始 QQ 导出、附件或外部备份。

## 回滚与故障恢复

- 更新失败时，配置、Skill 和接入所有权会按比较后内容回滚。
- 若进程突然中断或发生并发修改，`management/transaction.json` 可能保留并要求人工恢复。
- 恢复前先关闭程序、私下备份管理目录和相关 Codex/Skill 文件，再核对事务记录中的前后内容；当前内容已变化的文件不要强制覆盖。
- 当前候选版不保证断电后的全自动恢复。

完整命令、退出码和恢复步骤见 [Windows 指南](WINDOWS.md)，安全边界见 [SECURITY.md](../SECURITY.md)。
