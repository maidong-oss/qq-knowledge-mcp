# v0.2.0-rc.2 实测验证报告

验证窗口：2026-10-31 至 2026-11-01，Asia/Shanghai。Python 包版本 0.2.0rc2。
本报告重新运行源码和测试，不把 rc.1 报告作为通过证明。没有使用真实私人 QQ 数据，没有上传、推送或正式发布。

## 工作区与基线

输入工作区没有 Git 仓库元数据。发现 db.py、tests/conftest.py 已有修改，以及新增 storage.py；已先保存工作副本基线再继续加固，没有还原用户修改。初次实际回归为 70 passed / 23 failed，主要暴露新增 Windows 存储代码引用不存在的 win32file.FILE_READ_ATTRIBUTES。修复时保留了存储保护设计，并进一步验证 ACL、句柄和竞态。

## 分阶段结果

| 阶段 | 修改和证据 | 实际结果 |
| --- | --- | --- |
| P0 | storage.py/db.py 私有权限、辅助文件/硬链接/路径检查、并发初始化；extract.py 最小环境；importers.py 二进制有界逐行容错；privacy_scan.py 暂存 blob 扫描 | 104 passed，2 skipped（POSIX 专用） |
| P1 | db.context 加入最多20条直接回复；合成双群、错误方案→远期回复纠正；真实 stdio 中文、六工具、非法参数、未授权与脱敏 | 105 passed，2 skipped |
| Windows 模块 | profile/integration/diagnostics/wizard/desktop；授权、回滚、冲突、升级保留、撤销后原会话拒绝访问、GUI初始化 | 最终完整集 **117 passed，3 skipped，19.82秒**；一键发布检查实际通过 |
| 独立程序 | PyInstaller 两个 EXE；子进程 PATH 仅 System32；离线导入/搜索、实际 MCP、DOCX worker、GUI初始化 | 通过；修复冻结 Tcl 初始化路径问题后重跑通过 |
| 实际 Codex 客户端 | 本机 CLI 0.164.0-alpha.11.1，隔离 CODEX_HOME；app-server 初始化、六工具发现、qq_search 中文调用、qq_get_context 纠正文本 | 两次实际调用通过；没有发起模型生成轮次、使用真实账户授权或修改用户配置 |

新增测试：tests/test_p0_hardening.py、test_p1_evidence.py、test_desktop.py。既有导入统计断言更新到新增分类计数；没有删除测试或放宽授权约束。

3 项跳过分别为 POSIX umask/权限、POSIX 符号链接/路径替换，以及真实 Windows DPAPI round-trip。当前执行账户 CodexSandboxOnline 的 CryptProtectData 返回系统错误2，不能建立正常用户加密状态。已验证该失败不会保存明文或覆盖原配置；**DPAPI 正常用户成功路径仍待验收**，没有把跳过算作通过。

## 发布检查

- Ruff 静态/安全规则与格式检查通过。
- 34 个锁定运行时依赖的 pip-audit 查询完成：0 已知漏洞。先前网络/缓存权限失败已修复并重跑；这不是“无漏洞”保证。
- wheel/sdist 构建成功，55 个成员通过内容、必要模块和精确合成样本校验。
- 独立安装 wheel：从 site-packages 运行导入、搜索、DOCX worker 和实际 stdio，通过；pip check 无冲突。
- plugin.json 与 mcp.json 通过公开 Agent Plugins 1.0.0 schema；onboardingSkill 路径已加入。Schema 合法不等于市场安装成功。
- 源码工作区隐私扫描无发现。另复制到临时 Git 仓库，实际暂存全部发布源码，工作树和索引 blob 扫描均无发现。原交付目录未伪造 Git 历史。加入 .gitattributes 固定 LF，避免 Windows 自动换行使精确样本哈希失配。
- GitHub Actions 配置保留三系统×三 Python 版本测试，加入暂存扫描和 Windows 冻结产物检查；远程尚未执行，不自动发布。
- Inno 安装程序构建成功；实际安装启动受当前账户 localappdata 系统目录缺失阻断（退出码1）。冻结程序的模拟修复/升级及清理入口测试通过；Inno 安装生命周期尚未通过。完整证据见 INSTALL_VALIDATION.md。

## 安全审查与剩余风险

只有五个只读 NapCat 动作；六个 MCP 工具兼容。每个数据访问入口检查授权，配置文件模式逐调用加载白名单。撤销后的已有磁盘记录、在途请求和模型历史不等于被擦除，见 SECURITY.md。

SQLite 在 POSIX 要求 700/600；Windows 创建/验证私有 ACL。既有不安全目录、硬链接、重解析点及辅助文件拒绝访问。句柄和身份复查降低替换风险，但不承诺防御同用户/管理员或把 SQLite 路径接口变成完整沙箱。

解析器不继承凭证，保留时间、内存、压缩规模、PDF/DOCX/ZIP异常状态约束；不执行附件代码。子进程资源限制不是 OS 沙箱。隐私扫描是启发式，仍需人工审查 Git 历史和最终发布文件。

上下文准确召回已索引的直接回复纠正，仍有数量/索引范围限制；没有回复关联的任意远期纠正、模型是否理解/采纳纠正，不能靠工具测试保证。

## 未验证及发布前阻塞

真实 QQ/NapCat/CDN A–F、正常用户 DPAPI、无 Python/Git 的干净 Windows 安装升级卸载、模型主动检索与市场 onboarding、macOS/Linux 实际运行、远程 CI、代码签名/SmartScreen体验均须补验收。没有真实 QQ 身份或授权，未擅自登录。

## 可复现命令

从源码仓库安装 requirements-dev.txt 和插件后：

```text
python scripts/release_check.py --require-git --audit
python scripts/check_codex_client.py
python scripts/check_frozen.py dist/QQKnowledge
python scripts/smoke_frozen.py --executable dist/QQKnowledge/qqk.exe
python scripts/smoke_lifecycle.py --bundle dist/QQKnowledge
```

源码 ZIP 无 Git 索引时先去掉 --require-git 做本地检查，发布前必须在真实 checkout 重跑。无网络可给 release_check.py 的 --schema-dir 指向已审核的两个 schema 文件；依赖审计仍需网络。
