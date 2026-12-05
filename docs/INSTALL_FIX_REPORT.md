# QQ Knowledge MCP rc.3 installfix1 安装修复报告

本轮是 v0.2.0-rc.3 的安装修复构建。Python/MCP 兼容版本仍为 0.2.0rc3，新产物文件名增加 installfix1，程序清单摘要变化后使用新的版本目录。旧源码交付、安装包和实际用户配置未删除。没有公开发布、创建远程仓库或推送 GitHub。

## 修改范围与源码基线

与原 rc.3 的 SOURCE_MANIFEST.json 对照，开始前没有已有源码差异；已保存基线。工作目录没有 Git 元数据，因此提供完整修复源码包与文件哈希，无法声称创建了 Git 提交或检查真实暂存区/历史。

核心变更仅涉及安装逻辑：
- install.py：在任何目录创建、管理锁/收据写入之前 resolve 源目录和安装根目录，拒绝相同或双向包含；实际 copytree 目的目录在复制前再次检查。保留原始路径执行既有链接/重解析点检查；不通过规范化绕过它们。数据/程序分离检查也使用规范化路径。
- install_cli.py：增加目录重叠的中文错误提示，退出4；不会输出私人路径异常。
- install_ui.py：configuration_required 或 registered=false 时明确显示“Codex 接入尚未完成”，完成框提示继续配置，退出3；已完成接入才返回0。
- agent-helper.cmd：卸载暂存复制显式设置 /R:1 /W:1；失败返回2并提示尚未清理接入，避免默认长时间重试。
- 测试、构建产物名称、使用文档和生命周期验证脚本相应更新。没有修改 QQ 消息/群管理接口、授权策略或六个 MCP 工具。

拒绝安装包位于安装目录内，包括已安装版本原地修复。请从独立的完整 EXE/ZIP 进行更新或修复。检查降低误配置和别名导致的复制风险，不声称防御同用户恶意进程在检查后替换祖先目录的所有竞态；原有 ACL/重解析点检查仍执行。

## 自动化验证

日期：2026-11-01；Windows x64，Python 3.13。全部 QQ 数据均为虚构群10001/10002的合成记录。临时 Codex 配置和测试数据使用私有目录；未连接真实 QQ/NapCat。

| 验证 | 结果与范围 |
| --- | --- |
| 开始前基线 | 143 passed / 3 skipped，重新执行 |
| 最终全量测试 | 155 passed / 3 skipped，31.14秒；没有删除既有测试或放宽安全断言 |
| MCP stdio 独立测试 | test_mcp_stdio.py：3 passed；真实握手、六工具、调用、非法参数、未授权/脱敏和中文覆盖 |
| 实际 Codex 客户端 | 隔离 CODEX_HOME，app-server 初始化、六工具发现、搜索与纠正上下文成功；未调用模型生成 |
| 隐私检查 | 当前源码无发现；合成 Git 暂存敏感数据检测测试通过；实际工作目录无 Git 索引 |
| Ruff | 静态/安全规则与73个Python文件格式检查通过 |
| wheel / sdist | 构建成功；65个归档成员通过隐私与完整性检查；已安装 wheel 的 CLI、DOCX worker、stdio MCP通过 |
| 插件 / MCP 清单 | 本机已有 Agent Plugins 1.0.0 schema 验证通过；未重新下载 schema |
| 独立应用 | PyInstaller 6.22.3 构建，1,153个文件通过库存和公共资源/样例哈希检查 |
| 冻结应用 MCP/GUI | PATH仅System32：合成导入/中文搜索、stdio、DOCX worker及配置向导初始化通过 |
| 最终 EXE / ZIP 生命周期 | 通过：目录重叠退出4；program_only退出3；完整EXE退出0；默认保留数据、暂存失败保护、原rc.3及rc.2升级、EXE→ZIP更新/卸载与ZIP→EXE更新/卸载均通过 |
| 安装包签名 | NotSigned；未具备正式公开分发的签名证据 |

3项跳过保持为：Windows 上不能执行的2项POSIX权限/路径测试；受限账户真实DPAPI round-trip不可用。DPAPI失败不保存明文的回归仍通过；跳过不算成功。

新增自动化：
- test_installer.py：相同目录、两种包含方向、带 .. 的路径、Windows大小写别名均在复制/目录写入前拒绝；program_only保持原配置且不创建Skill/授权。
- test_installer_overlap_alias.py：实际Windows junction的双向别名包含关系均拒绝；POSIX运行时使用真实目录符号链接。
- test_install_ui_completion.py：独立进程运行真实Tk事件循环，点击确认/执行，检查界面标签、完成框及退出码。包括待配置、已接入和不一致后台结果的保守处理。
- smoke_agent_install.py：真实冻结程序/CMD/Inno混合生命周期，额外检查源码目录重叠、program_only、卸载暂存失败和实际原rc.3升级。

## 调试及失败记录

初次GUI测试出现当前Tcl运行时在同一进程重复初始化后的资源读取失败；改为每个场景独立启动Python进程，保持真实窗口事件与全部断言。最终全量和发布检查通过，没有跳过这些测试。

首次新增带空格参数的CMD测试因测试驱动的cmd /c引用规则返回1；测试驱动改用固定call入口后，实际中文路径与参数成功传递，预期重叠退出4验证通过。安装安全规则没有放宽。

卸载脚本原先未限制robocopy重试次数，已限定并增加“临时目录是文件”的合成故障验证。故障必须在修改集成前返回2；原TOML和profile保持可用。安装生命周期显式指定EXE时，意外退出码现在会使测试失败，不再只输出blocked并返回成功。

## EXE / ZIP 一致性与标准卸载入口评估

Inno只解包至临时目录，然后调用同一desktop/install_ui/install_cli/install.py；ZIP的三个CMD最终调用同一后端。授权、所有权、版本目录、回滚、知识库保留和卸载收据没有第二套实现。

本轮维持Inno Uninstallable=no，不增加另一份自动卸载文件清单。Inno官方文档说明该开关控制其自动卸载器，CreateUninstallRegKey控制系统卸载列表入口：
[Uninstallable](https://jrsoftware.org/ishelp/topic_setup_uninstallable.htm)、
[CreateUninstallRegKey](https://jrsoftware.org/ishelp/topic_setup_createuninstallregkey.htm)。

后续可以由统一后端管理一个当前用户卸载注册项，指向版本目录之外的稳定启动器，再调用现有uninstall；这是本项目的设计评估，尚未实现。DisplayName、DisplayVersion、InstallLocation、UninstallString等卸载展示字段可参考
[Microsoft的Windows Installer字段说明](https://learn.microsoft.com/en-us/windows/win32/msi/uninstall-registry-key)，该页面描述MSI，并不证明本项目自定义入口已经可用。

实现前还需验证：注册项所有权/失败回滚、EXE/ZIP写同一入口、升级切换后启动器有效、占用退出5时保留可重试入口、卸载成功后只删自有注册项、旧rc.2 Inno登记不被擅自覆盖。当前没有干净普通用户环境完成这些验证，因此本轮只评估、不添加未经验证的入口。卸载仍使用外部EXE安装管理器或完整ZIP卸载CMD。

## 未验证及发布阻塞

1. 未执行无Python/Git的干净Windows 10/11普通用户完整验收：当前主机有开发工具，未发现可用的VBoxManage、vmrun或Get-VM入口。缩减PATH测试不能替代干净系统。
2. 普通用户完整GUI逐按钮、中文路径/DPI/安全软件体验、DPAPI保存后重启读取仍需人工验收。
3. 产品EXE未签名，SmartScreen及可信来源验收待完成；SHA256不能单独证明发布者身份。
4. 真实QQ/NapCat/CDN、模型主动检索、市场onboarding仍未验证。未为本轮安装测试访问私人群。
5. 中断事务/并发编辑仍需私下人工核对恢复，不承诺断电自动恢复；用户修改、旧版本目录、部分备份/收据可能保留。Windows设置标准卸载入口尚未实现。
6. 无真实Git checkout/远程CI或macOS/Linux运行证据；依赖锁未改，本轮未联网重跑漏洞审计。

## 复现与人工验收

开发环境在仓库根目录运行：

    python scripts/release_check.py --schema-dir <已审核schema目录>
    python -m pytest tests/test_mcp_stdio.py -q
    python scripts/check_codex_client.py
    python scripts/smoke_frozen.py --executable dist/QQKnowledge/qqk.exe
    python scripts/smoke_agent_install.py --bundle dist/QQKnowledge --setup <新setup.exe> --previous-bundle <原rc.3完整目录> --legacy-bundle <rc.2完整目录>
    python scripts/checksums.py generate <交付目录>
    python scripts/checksums.py verify <交付目录>

正式checkout再运行 python scripts/release_check.py --require-git --audit。构建EXE/ZIP：scripts/build_windows.ps1 -Iscc <已核验ISCC.exe>；本轮使用既有签名已核验的Inno Setup 7.1.0免安装编译器。源码/程序版本清单和最终SHA256随产物交付。

干净Windows验收：
1. 创建普通用户VM快照，确认无Python/Git，安装可信Codex；保留系统安全防护，核对签名/来源与SHA256。
2. EXE选择仅安装程序，确认明确提示尚未接入；关闭后退出3且原Codex配置/Skill不变。再运行完整授权演示，确认六工具和中文检索。
3. ZIP完整解压到中文带空格目录；选择相同目录、其子目录、其父目录和规范化等价路径，均应返回4、无递归文件、无原配置变化。选择独立程序目录后应成功。
4. EXE→ZIP更新/卸载和ZIP→EXE更新/卸载分别验证；保留原有合成其他MCP、授权、索引和用户改过的Skill，冲突需明确处理，不能静默覆盖。
5. 模拟临时目录不可写、程序占用、空间不足，检查非零退出且原配置可用。卸载默认保留数据；任何删除只对合成测试数据另行确认。
6. 正常账户仅用合成令牌验DPAPI，关闭/重启后读取；记录OS/Codex版本、退出码和结果，不上传令牌/恢复记录或真实群内容。

更多操作步骤见WINDOWS.md和INSTALL_VALIDATION.md。人工未执行项保持“未验证”，不能把本机合成测试计为真实QQ或干净系统通过。
