# v0.2.0-rc.3 实测验证报告

最新首次使用界面与 onboarding1 构建实测见 [ONBOARDING_VALIDATION.md](ONBOARDING_VALIDATION.md)。下文是历史证据，不能代替本轮验证。
本轮后续安装修复及重新验证见 [INSTALL_FIX_REPORT.md](INSTALL_FIX_REPORT.md)；下文保留原 rc.3 交付的历史结果。

2026-11-01，Windows x64 / Python 3.13。Python 版本 0.2.0rc3，发布标签 v0.2.0-rc.3。只使用合成数据、临时 Codex 配置和本机私有测试目录；未登录 QQ、未上传/推送/创建远程发布。

## 基线与范围

先读取 AGENTS、README、SECURITY、任务、源码、安装脚本和旧报告；对照 rc.2 源码清单并保存工作副本基线，没有覆盖用户修改。当前目录没有 Git 元数据，因此不能宣称检查了真实仓库暂存区或远程 CI。基线重新执行：117 passed / 3 skipped。

rc.3 保留现有索引、授权、只读动作及六工具接口。主要修改 integration.py、desktop.py，新增 bundle.py、install.py、install_cli.py、install_ui.py；更新 Inno/Agent CMD/构建与 CI、隐私扫描、校验脚本和中英文文档。旧报告见 VALIDATION-rc2.md，不作为本轮通过证明。

## 实际证据

| 检查 | 结果 |
| --- | --- |
| 安装所有权、升级、失败回滚专项 | 17 passed；测试中发现并修复 Skill 回滚及重复演示安装问题 |
| 全量最终测试 | 143 passed / 3 skipped；无失败，见一键发布检查输出 |
| Ruff 与格式 | 通过，68 个 Python 文件格式检查 |
| 发布隐私扫描 | 无发现；真实 Git 索引不可用；暂存敏感数据检测在合成 Git 仓库测试中通过 |
| wheel / sdist | 构建成功，65 个成员通过隐私/完整性检查；已安装 wheel 的 CLI、DOCX worker、真实 MCP 冒烟通过 |
| 插件/MCP 清单 | 用本机已有 Agent Plugins 1.0.0 官方 schema 验证通过；本轮未重新下载 |
| 独立程序 | PyInstaller 6.22.3 构建；1,153 个文件通过库存/公共依赖/合成样例哈希检查 |
| ZIP/CMD 生命周期 | 最终独立程序实际运行，安装/重复/更新/用户 Skill 冲突与确认备份/卸载/保留数据/显式删除/校验失败停止均通过 |
| rc.2 → rc.3 | 使用实际 rc.2 冻结程序，在私有隔离目录迁移到 rc.3；中文合成索引、授权保留，旧文件未覆盖 |
| EXE 与 ZIP 互通 | Inno Setup 7.1.0 编译成功；最终 EXE 实际静默安装退出0、MCP调用通过，再由 ZIP CMD 清理接入；默认数据保留 |
| GUI | 冻结安装管理器和配置向导控件初始化通过；完整交互流程未人工逐项验收 |
| 实际 Codex CLI | 0.164.0-alpha.11.1；隔离 CODEX_HOME，app-server 初始化、六工具发现、中文搜索和纠正上下文调用通过；未发模型生成请求 |
| 一键发布检查 | privacy / pytest / Ruff / build / wheel+sdist / schema 全部通过；本轮未联网重跑依赖审计 |
| 签名 | 产品安装 EXE：NotSigned；不能宣称可直接正式分发 |

新增测试：test_install_integration.py、test_installer.py、test_checksums.py、test_installer_privacy.py；新增真实流程脚本 smoke_agent_install.py。3 个跳过：2 个 POSIX 权限/路径测试不适用于 Windows；1 个真实 DPAPI round-trip 在受限账户上不可用。失败不保存明文的回归通过，正常用户成功路径仍待验收。

## 调试发现及回归

- 重复 --demo 曾拒绝已有相同白名单，现只接受相同授权且保留原配置；不同授权需向导确认。
- 更新失败的 Skill 回滚曾被重复 TOML 写入打断，已修复并增加前后状态字节比较。
- Windows PowerShell 的 Get-FileHash 在当前环境未自动加载；CMD 改用系统 .NET SHA256，没有更改执行策略。
- 默认临时测试缓存 ACL 不兼容时，改用全新私有测试目录；没有放宽应用权限检查。
- 新私有事务/备份文件扫描已加测试；原合成样例的精确哈希白名单未放宽。

## 安全与剩余阻塞

QQ 侧仍完全只读，访问入口显式授权，六个 MCP 工具兼容；核心回归包括非法参数、未授权群、脱敏错误、回复纠正与中文。安装过程不进行真实 NapCat 访问。哈希只是完整性保护，不能证明发布者身份。

普通失败回滚已经测试。进程中断或并发编辑时保留私有恢复记录并停止，需要人工核对，不能声称断电自动恢复。卸载只清除拥有且未修改的集成/程序文件；个人数据默认保留，旧程序、用户修改、部分备份与收据可能留下。rc.3 暂无 Windows 设置卸载入口；使用其 EXE 管理器或完整 ZIP 卸载 CMD。

发布前仍需：无 Python/Git 的干净 Windows VM、普通用户完整 GUI 操作/DPAPI、代码签名与 SmartScreen、真实 QQ/NapCat/CDN A–F、模型主动检索与插件市场 onboarding、macOS/Linux 和远程 CI、真实 Git checkout 暂存区及历史审查、重新联网依赖审计。本轮依赖锁未改，rc.2 审计历史不能替代发布时重查。详见 INSTALL_VALIDATION.md / INTEGRATION.md / SECURITY.md。

## 复现命令

从仓库根目录运行；开发命令需要先安装 requirements-dev.txt 和插件：

    python scripts/release_check.py --schema-dir <已审核schema目录>
    python scripts/check_codex_client.py
    python scripts/prepare_agent_bundle.py dist/QQKnowledge
    python scripts/check_frozen.py dist/QQKnowledge
    python scripts/smoke_frozen.py --executable dist/QQKnowledge/qqk.exe
    python scripts/smoke_agent_install.py --bundle dist/QQKnowledge --setup <setup.exe> --legacy-bundle <rc.2完整程序目录>
    python scripts/checksums.py generate <发布文件目录>
    python scripts/checksums.py verify <发布文件目录>

正式 checkout 应用 python scripts/release_check.py --require-git --audit 联网重跑。人工 Windows 操作见 INSTALL_VALIDATION.md。所有工具只做本地检查，不上传发布。
