# 首次使用体验验收 — rc.3 onboarding1

2026-11-01；Windows x64 10.0.26200.0，Python 3.13。保留 Python/MCP 兼容版本 0.2.0rc3，新 EXE/ZIP 使用 onboarding1 后缀及独立清单摘要。旧 installfix1 交付保留。本轮没有使用真实 QQ 数据，没有连接 QQ 账号、上传文件或创建 GitHub Release。

## 界面与行为

- 第1步只选择「连接 QQ 群」「导入聊天记录」「体验演示」。
- 第2步只配置所选来源。选择 QQ 模式才检测回环端口；另行同意后才请求固定只读群列表，默认不选群，再单独确认内容授权。保存时只验证所选群，不自动拉取聊天记录。
- 离线选择器和 Windows 原生拖放共用预览/授权流程。支持 UTF-8 JSONL、PDF、DOCX、ZIP、文本代码；格式、大小、坏行和正文解析失败准确报告。
- 第3步一个主要「连接 Codex」按钮；找到客户端、取得确认、真实 MCP 自检、备份并安全注册后才进入完成状态。
- 已有配置直接进入状态首页；不自动访问 QQ。已有用户的合成演示单独存放，限制为本地试用，不替换正式 Codex 接入；设置可返回原知识库。
- 地址、精确 HTTPS 下载域名、同步上限、Codex 程序路径隐藏在高级设置；原有 DPAPI、ACL、文件解析、下载限制和六工具保持不变。
- 从已安装程序启动时，读取共享安装收据中的自定义数据/Codex/Skill 目录，拒绝过期版本收据；不另建卸载机制。

## 实际窗口截图

使用实际 Tk 窗口和窗口自身的 PrintWindow 捕获，不截取其他应用或桌面。没有生成式效果图。群列表/未检测到服务页面为显式合成 UI 状态，未发出真实 QQ 请求；演示数据来自仓库既有公开合成样例。

![选择来源](onboarding1-screenshots/01-source.png)
![状态首页](onboarding1-screenshots/06-home.png)

其他页面：[离线导入](onboarding1-screenshots/02-import.png)、[服务未找到](onboarding1-screenshots/03-service-missing.png)、[逐群授权](onboarding1-screenshots/04-group-consent.png)、[连接 Codex](onboarding1-screenshots/05-codex.png)、[中文检索与纠正](onboarding1-screenshots/07-search.png)、[640×520 小窗口](onboarding1-screenshots/08-small-window.png)。

## 本轮测试证据

| 检查 | 实际结果 |
| --- | --- |
| 修改前基线 | 155 passed / 3 skipped |
| 最终全量自动化 | 179 passed / 3 skipped，41.40秒；无失败 |
| 新增服务回归 | 16项：元信息单独同意、固定只读动作、不可通过通用适配器调用、响应/行/批量边界、非法编码、群授权、解析失败、Codex 未找到/未同意/不健康、用户 Skill 冲突、自定义安装目录 |
| 新增真实 Tk 测试 | 8项，独立进程：首次窗口/键盘/缩放、缺服务、元信息同意、逐群授权、演示、旧配置隔离、部分导入、原生 WM_DROPFILES |
| MCP stdio 专项 | 3 passed；真实初始化、六工具发现/调用、拒绝非法和未授权访问 |
| Ruff / 格式 | 全部通过，79个 Python 文件 |
| 独立程序 | PyInstaller 构建成功；1153个文件库存/公共资源哈希通过；不含 Python/Git 的 PATH 下导入、中文搜索、stdio、DOCX worker 和 Tk 初始化通过 |
| 实际首次连接链路 | source Tk 按钮 → 已安装 Codex CLI 官方注册 → 本轮冻结 MCP：六工具/本地搜索通过；保留其他配置。修改 Skill 后再次接入被拒绝、原配置不变；移除接入保留知识库和用户修改 |
| EXE/ZIP 安装生命周期 | 最终 EXE 静默仅安装退出3、完整演示安装退出0；中文路径 CMD 首装/重复/更新/卸载、自定义 CODEX_HOME、用户 Skill 冲突/确认备份、卸载失败保护、校验失败停止均通过 |
| 跨包与旧版升级 | 实际 installfix1 → onboarding1 及 rc.2 → onboarding1 通过；EXE→ZIP 更新/卸载、ZIP→EXE 更新/ZIP卸载通过；原配置与默认保留知识库检查通过 |
| 实际 Codex 客户端 | app-server 初始化、六工具发现、中文搜索和后续纠正上下文调用通过；没有发起模型生成请求 |
| wheel/sdist | 构建成功；69个成员隐私及完整性检查通过；重新安装本轮 wheel 后 CLI/中文搜索/DOCX/真实 stdio 冒烟通过 |
| 插件/MCP 清单 | 本机已有的官方 Agent Plugins 1.0.0 schema 验证通过；本轮未重新下载 |
| 发布前门禁 | privacy / pytest / Ruff / build / distribution / schema 通过；最终工作区隐私复核另记交付记录 |

生命周期脚本输出中的 actual_rc3_upgrade_to_installfix1 是沿用的历史键名；本轮输入为实际 installfix1 旧包和 onboarding1 新包，不能把键名当成目标构建版本。\n\n3项跳过保持原有原因：2项为 POSIX 专用权限/路径检查；1项是当前受限账户无法进行真实 DPAPI 往返。DPAPI 失败不保存明文的测试仍通过。逐群授权 Tk 成功路径使用合成加密存储替身，不能算普通用户 DPAPI 成功证据。

## 修改文件与交付

核心界面为 wizard.py；新增 onboarding.py（有界来源/集成服务）和 filedrop.py（Windows 原生拖放）。底层索引、NapCat 内容适配器、解析器、安装/卸载事务没有重写。新增 test_onboarding.py、test_onboarding_ui.py，以及 smoke_onboarding.py、capture_wizard.py。更新 Inno 输出文件名、构建脚本、中英文 README、SECURITY、CHANGELOG、Windows 指南和验证入口。8张截图全部来自合成场景。

交付包含完整源码 ZIP、Windows setup.exe、Agent ZIP、wheel、sdist、SHA256SUMS、源码及冻结程序清单和本报告。原 installfix1 目录和用户配置均保留。兼容版本仍为0.2.0rc3；开发者替换同版本 wheel 时需显式 --force-reinstall，EXE/ZIP 根据独立清单摘要选择新程序目录。

## 安全审查与边界

内容访问适配器仍只有原五个只读动作。新元信息入口只支持固定 get_group_list，不暴露给 MCP，不接受任意动作；令牌及回环限制、代理/重定向禁用、1 MiB/256群边界与独立同意均有回归测试。名称和群号只留在选择界面内存，不默认授权全部群，也不保存额外成员信息。接口定义依据 [NapCat 官方文档](https://napneko.github.io/onebot/api)，未据此宣称实机兼容。

文件预览上限8 MiB/10000行；一次20个文件/20 MB，正文仍受原有每文件大小和隔离解析器限制。坏字节不替换正文。授权取消只限制之后的检索，已有 SQLite、WAL、备份和模型上下文不会自动物理删除，按 SECURITY.md 处理。

当前工作区没有 Git 元数据；扫描过工作文件，真实暂存区/远程 CI 未验证。合成 Git 仓库的已跟踪敏感文件检测回归仍运行。依赖未新增，本轮没有联网重跑漏洞审计。产品安装器 NotSigned；SHA256 不能证明发布者身份。

## 未验证与发布阻塞

1. 没有干净 Windows 10/11 普通用户 VM；本机有 Python/Git，缩减 PATH 的独立程序测试不能替代干净系统。未发现 VBoxManage、vmrun、Get-VM 入口。
2. 正常 Windows 账户 DPAPI 保存/重启读取，以及真实 QQ/NapCat 群列表、权限、消息和下载仍需用户在获准环境验收。本轮没有登录或访问 QQ。
3. 原生 WM_DROPFILES 自动化已通过；实际 Explorer 拖放、100%/150%/200% DPI、多屏、屏幕阅读器、高对比主题及完整人工逐按钮验收未完成。当前图形界面优先 Windows，macOS/Linux 图形界面未验；原 CLI 保留。
4. 未签名安装器的 SmartScreen/来源与发布签名审核未完成。
5. 实际模型是否主动搜索并综合纠正、插件市场 onboarding 激活未测试；客户端协议成功不等于模型行为完成。
6. 正式 Git checkout 的 --require-git 门禁、远程 CI、当日依赖审计待执行；标准 Windows 设置卸载入口继续沿用此前未实现状态，EXE/ZIP 共用现有卸载器。

## 可执行复现命令

在开发环境仓库根目录：

    python scripts/release_check.py --schema-dir <已审核的官方schema目录>
    python -m pytest tests/test_mcp_stdio.py -q
    python -m pytest tests/test_onboarding.py tests/test_onboarding_ui.py -q
    python scripts/capture_wizard.py --output <私有合成截图目录>
    python scripts/smoke_frozen.py --executable <完整独立程序目录>/qqk.exe
    python scripts/smoke_onboarding.py --executable <完整独立程序目录>/qqk.exe
    python scripts/check_codex_client.py
    python scripts/smoke_agent_install.py --bundle <新完整程序目录> --setup <新setup.exe> --previous-bundle <installfix1完整程序目录> --legacy-bundle <rc.2完整程序目录>
    python scripts/checksums.py verify <交付目录>

smoke_onboarding 只在临时私有目录使用合成配置，并需要本机 Codex。没有客户端时退出并报告未执行，不伪造结果。正式 checkout 额外运行 release_check.py --require-git --audit。构建仍使用 scripts/build_windows.ps1；EXE/ZIP 底层安装逻辑不变。

## 人工验收步骤（未执行）

1. 干净普通用户 VM，无 Python/Git；检查来源、签名及 SHA256。EXE 选择仅安装，确认不会报告已接入；打开新三步向导。
2. 只用键盘选择演示并运行；首页显示两群、三条消息，Codex 未接入时必须显示未连接。搜索“连接池”，能看见后续纠正及引用。缩放至640×520并调整 DPI，按钮可见、焦点可滚动。
3. 没有 NapCat 时选择 QQ，出现安装指南和离线入口；返回并重新启动，不能自动再次探测 QQ。不要为此登录真实账号。
4. 导入自行创建的合成 JSONL，混合坏 UTF-8、非法 JSON 和未选择群；核对成功/失败/跳过统计。拖入合成 PDF/DOCX/ZIP/代码文件与不支持格式，确认未知格式拒绝、解析失败不冒充成功。
5. 仅在用户已获授权的测试服务中，先拒绝群列表同意，确认无列表请求；同意后不得默认选群。只授权一个群，确认其他群消息/文件不可检索。记录结果时不上传群号或正文。
6. 安装可信 Codex，勾选并连接；检查原有其他设置/Skill保留、六工具可见、中文检索成功。故意修改专用 Skill 再连接，应提示冲突并保持原文件。权限/磁盘故障不能报告完成。
7. 使用自定义 CODEX_HOME、数据和 Skill 目录分别执行 EXE→ZIP 和 ZIP→EXE 升级，重新打开窗口应读取同一知识库；默认卸载保留数据且只移除自有接入。
8. 已有用户运行演示，原 profile/索引/接入不变；独立演示不注册到正式 Codex。返回原知识库，授权与数据一致。
9. 用户明确允许后用合成口令验证 DPAPI 保存、关闭重启后读取；保留系统安全防护。失败时改用离线，不能明文回退。

每项记录 OS/Codex/NapCat 版本、操作、预期与实际结果。没有执行的项目继续标为未验证。
