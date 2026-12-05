# QQ Knowledge MCP 开发任务与验证状态

本文件是项目路线图，不代表用户已授权启用所有未来功能。开发必须遵守 AGENTS.md。
原 v0.1.0 文档含损坏编码；此版本重写为 UTF-8，并按可验证范围记录进度。

## 本轮：v0.2.0-rc.1

- [x] 修复每个 NapCat 请求的群授权校验、只读动作及参数白名单。
- [x] 校验 OneBot 响应、限制响应大小、隔离错误，不泄露服务端错误正文。
- [x] 增加有界历史分页、包含游标的重复消息去重和明确停止原因。
- [x] 适配文件夹 file_count、新旧 busid 差异，报告有限覆盖。
- [x] 下载前验证所有 DNS 结果，固定连接目标 IP，保留原域名 TLS 验证。
- [x] 限制 ZIP/DOCX 解压、PDF 解码、解析时间与内存；标注截断/部分结果。
- [x] 修复 MCP SDK 主版本不兼容；添加真实 stdio 握手和工具调用测试。
- [x] 强化主动检索 skill、来源引用、最小必要输出与不可信内容边界。
- [x] 增加依赖锁定、安装脚本、构建验证、CI 和中英文文档。

具体测试结果、版本及尚未验证项见 docs/VALIDATION.md；勾选表示本地合成测试通过，
不代表真实 QQ 服务端已通过验收。

## 发布前仍需人工验收

- [ ] 在明确授权的本地 NapCat/QQ 版本验证近期消息、历史游标和群文件。
- [ ] 在确实需要时验证经批准 HTTPS CDN 的真实下载与证书链。
- [ ] 在实际 Codex 客户端验证插件启用、环境变量传递、主动检索与引用。
- [ ] 在 GitHub 运行 Windows/macOS/Linux × Python 3.11/3.12/3.13 CI。
- [ ] 核查公开源码包无私人数据；发布 RC 后收集兼容性反馈。

## 后续可选里程碑（本轮未实现）

- 显式启用的增量监听、断线重连和本地删除/撤回处理。不得回复消息。
- 可插拔分词/向量检索，保留 SQLite 回退，评估外部模型的数据流。
- OCR、更多格式、多用户访问控制、合成演示截图。

不保证完整 QQ 历史；本地查询屏蔽已撤销授权的群，但不自动物理擦除旧索引。
不上线自动回复、发送、转发、群信息修改或成员管理接口。
GitHub 开源发布与 OpenAI 官方插件目录审核是独立流程。

## v0.2.0-rc.2 evidence scope

- [x] P0 storage, parser environment, JSONL recovery and staged-blob privacy scan regression tests on Windows.
- [x] Delayed correction context and cross-group isolation through actual MCP stdio.
- [x] Actual local Codex app-server discovery, Chinese search and correction-context calls using isolated config.
- [x] Wizard construction, offline standalone import/search/DOCX, reversible config and live profile revocation tests.
- [ ] Normal interactive-user DPAPI round trip (sandbox execution account unavailable).
- [x] PyInstaller bundle and Inno installer built; frozen lifecycle simulation passed.
- [ ] Clean Windows install/upgrade/uninstall and signing acceptance; sandbox installer launch failed before installation (see INSTALL_VALIDATION.md).
- [ ] Real QQ scenarios A–F, model-driven proactive behavior, marketplace onboarding and remote CI.

The prior rc.1 checklist remains historical evidence, not proof for rc.2. No remote publish is authorized by this file.
