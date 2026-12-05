# 首次使用体验验收 — rc.3 onboarding2

2026-11-01。Windows x64 10.0.26200.0 / Python 3.13。兼容版本仍为0.2.0rc3；构建标识 onboarding2。源码基线与上一交付清单逐项一致，没有覆盖预先存在的用户修改。当前目录没有 Git 元数据，不能宣称验证真实暂存区或远程 CI。

本轮只改 Tk 界面、来源状态和计数记录。未重写知识检索后端、权限控制、MCP 六工具、解析器或安装机制。没有连接 QQ、使用私人群数据、上传或推送。

## 完成内容

- 整张卡片可点击；标题/说明分层、字体不过度加粗、放大选择圆点，选中边框与背景明显。支持 Tab、方向键、空格和 Enter，未选择时继续按钮禁用且呈灰色。
- 根据内容实际高度自动显示/隐藏滚动条；小窗口通过滚动及焦点可见性保持按钮可达。125%/150% Tk 字体缩放和窗口几何测试已执行；不等于真实 Windows 系统 DPI 切换验收。
- QQ 模式在明确选择并继续后才检测回环端口。未连接时显示指定提示、项目仓库、重新检测及离线入口。仓库按钮由默认浏览器打开固定的 https://github.com/NapNeko/NapCatQQ；不点击不打开。NapCat 安装、更新、基本配置由该项目维护，下载页为 https://github.com/NapNeko/NapCatQQ/releases。没有 NapCat 安装器或登录流程，也不称其为 QQ 官方接口。
- 首页改名“导入本地文件”，明确聊天记录目前仅支持 UTF-8 JSONL；文档按现有解析器支持范围说明。选择/预览不等于导入，授权及大小/解析限制不变。
- 离线首页“添加文件”、QQ 首页“立即同步”、演示首页“测试检索”及显著演示标识。未连接、未授权、未导入分别展示，最近导入/同步结果可在重启后读取。
- 结果记录只保存白名单计数，不保存正文、文件路径、群名或令牌；使用原有私有 last-sync.json。既有 profile 和索引不会为界面升级被重写。
- 共享安装后端唯一功能性调整：首次明确选择合成演示时，追加一份演示计数标识；纳入原有事务，失败恢复先前记录。否则安装器自带演示会被新首页误标为普通离线库。EXE/ZIP 的目录、安装、升级、注册、卸载和回滚机制没有另起一套。
- 不根据群号猜测旧数据是否为演示。旧版未记录来源的库保留离线状态，并提示“最近操作结果未记录”，不会伪造历史导入成功记录。

## 实际截图

全部来自实际 Windows Tk 窗口 PrintWindow 捕获，纯合成数据。服务未连接、群选择及 QQ 首页是明确设置的 UI 合成状态，未访问真实服务。

![未选择来源](screenshots/01-source.png)
![选中来源](screenshots/09-source-selected.png)

[JSONL说明](screenshots/02-import.png) · [未连接服务](screenshots/03-service-missing.png) · [群授权](screenshots/04-group-consent.png) · [Codex](screenshots/05-codex.png) · [演示首页](screenshots/06-home.png) · [检索与纠正](screenshots/07-search.png) · [小窗口](screenshots/08-small-window.png) · [125% Tk](screenshots/10-source-125.png) · [150% Tk](screenshots/11-source-150.png) · [离线首页](screenshots/12-home-offline.png) · [QQ首页](screenshots/13-home-qq.png)。

## 自动化与构建证据

修改前基线重新运行：179 passed / 3 skipped。界面初次专项出现一项旧按钮名称断言失败，已按新需求更新并保留覆盖，没有删除或放宽安全测试。修复后向导专项38项通过；补充安装演示标识及回滚检查后，安装专项24项通过。最终完整测试与本轮构建检查如下；交付 TEST_RESULTS.json 提供机器可读结果。

| 检查 | 实测结果 |
| --- | --- |
| 全量测试 | 196 passed / 3 skipped，72.65秒，无失败 |
| MCP stdio 专项 | 3 passed，真实握手/六工具发现及调用、非法参数和未授权拒绝 |
| Ruff与格式 | 全部通过，81个Python文件 |
| 发行门禁 | privacy / pytest / Ruff / wheel+sdist / 69成员检查 / 本机已有官方 Agent Plugins 1.0.0 schema 全部通过 |
| 最终冻结程序 | PyInstaller构建，1153文件库存与公共依赖/合成资产哈希通过 |
| 独立程序运行 | 不含Python/Git的PATH下，中文导入/检索、真实stdio、DOCX worker、Tk初始化通过 |
| 安装后wheel | 强制重新安装本轮wheel，CLI、中文搜索、DOCX及stdio冒烟通过 |
| 实际首次连接 | source Tk按钮→实际Codex CLI官方注册→本轮冻结MCP通过；修改Skill后失败保留原配置，移除接入保留知识库 |
| 实际Codex客户端 | app-server初始化、六工具发现、中文搜索与纠正上下文调用通过，未发模型生成请求 |
| 安装器 | Inno Setup 7.1.0构建成功，产品NotSigned；最终EXE程序安装退出3、完整接入退出0 |
| 最终安装生命周期 | 实际中文路径ZIP/CMD安装、重复、自定义CODEX_HOME、Skill冲突/确认备份、校验失败停止、卸载失败保护及默认保留数据全部通过 |
| 跨包与升级 | 最终EXE→ZIP更新/卸载、ZIP→EXE更新/ZIP卸载、实际onboarding1→onboarding2及rc.2升级全部通过 |
| 最终隐私与完整性 | 127个工作区源文件无发现；Agent ZIP的1153文件与库存哈希逐项一致；源码/交付SHA256另附清单 |

3项跳过：2项POSIX专用权限/路径测试；1项受限账户无法完成真实DPAPI往返。失败不回退明文仍有回归测试。群授权GUI成功路径的加密存储是测试替身，不能算正常用户DPAPI成功证据。

截图脚本第一次150%源运行遇到当前Conda环境已知的Tcl初始化路径错误；指定既有Tcl/Tk目录的Windows扩展绝对路径后成功捕获。冻结启动器本来就设置此路径，最终独立GUI初始化测试通过。没有跳过或伪造截图。

新增覆盖包括：三个卡片所有可见区域、继续按钮状态及键盘；不主动打开网站、固定仓库链接和重试/离线动作；群列表默认不选；仅JSONL提示、未知格式预先拒绝及未授权前不建索引；按实际内容显示滚动条；125%/150% Tk布局；离线/QQ/未授权/演示主页；已有profile与索引保留；重启读取导入结果、失败/不完整记录不冒充成功；安装演示标识失败回滚及重复更新保留。

生命周期日志中的 actual_rc3_upgrade_to_installfix1 沿用历史键名；本轮实际输入是 onboarding1 旧包与 onboarding2 新包，不把旧键名当作目标版本。

交付保留旧安装包和源码。新目录包含 EXE、完整 Agent ZIP、完整源码 ZIP、wheel/sdist、13张当前截图、源码/程序库存、修改文件清单、TEST_RESULTS.json 和 SHA256SUMS.txt。历史截图随源码保留。没有正式发布或推送。

## 复现

在开发环境仓库根目录：

    python scripts/release_check.py --schema-dir <已审核官方schema目录>
    python -m pytest tests/test_onboarding.py tests/test_onboarding_ui.py tests/test_installer.py -q
    python scripts/capture_wizard.py --output <合成截图目录>
    python scripts/capture_wizard.py --scale 125 --output <合成截图目录>
    python scripts/capture_wizard.py --scale 150 --output <合成截图目录>
    python scripts/smoke_frozen.py --executable <独立程序目录>/qqk.exe
    python scripts/smoke_onboarding.py --executable <独立程序目录>/qqk.exe
    python scripts/check_codex_client.py
    python scripts/smoke_agent_install.py --bundle <新程序目录> --setup <新setup.exe> --previous-bundle <onboarding1程序目录> --legacy-bundle <rc.2程序目录>
    python scripts/checksums.py verify <交付目录>

构建仍使用 scripts/build_windows.ps1。兼容版本未变，开发者替换同版本 wheel 需显式 --force-reinstall。正式 Git checkout 再运行 release_check.py --require-git --audit。

## 未验证与发布阻塞

- 无干净 Windows 10/11 普通用户 VM。本机的独立程序/缩减 PATH 不能替代无 Python/Git 的干净系统。
- 真实 Windows 系统125%/150% DPI切换、多显示器、屏幕阅读器、高对比度、实际 Explorer 拖放及完整人工逐按钮体验仍待验收。Tk缩放测试和窗口截图不能冒充这些结果。
- 正常个人账户 DPAPI 保存后重启读取、真实 QQ/NapCat/CDN、模型主动检索及插件市场激活未验证。本轮未登录或读取真实群。
- 产品未签名；正式分发前仍需签名、来源和 SmartScreen 验收。SHA256只校验完整性。
- 当前没有 Git 元数据和远程 CI 证据，未新增依赖，本轮未联网重跑漏洞审计。Windows标准设置卸载入口仍未实现，沿用共享卸载器。

上轮证据保留于 [ONBOARDING1_VALIDATION.md](ONBOARDING1_VALIDATION.md)，不能替代本轮结果。

## 人工验收清单（未执行）

1. 干净普通用户 Windows，核对来源和 SHA256，EXE/ZIP 各首装并打开向导；未选继续应禁用，点卡片留白应选中。
2. 在 Windows 显示设置分别设125%/150%，重启程序检查标题、卡片、授权、首页和按钮不重叠；缩到640×520，用Tab让第三卡片滚入可见区，短页面不显示滚动条。
3. 不运行 NapCat，打开程序和选择卡片时不得连接外站；点击继续后显示指定提示。点击仓库才启动默认浏览器；重试不下载文件；离线入口可正常返回导入。
4. 仅用合成 JSONL、代码、PDF/DOCX/ZIP 和不支持格式；确认选择文件仍未完成导入，授权后统计精确，失败不报成功。关闭重开核对最近结果。
5. 演示必须显示“演示”，操作为测试检索；离线为添加文件，QQ为立即同步。已有用户升级后 profile、授权、索引和其他 Codex 设置保持。
6. 在另行明确授权的测试服务中验证本机/令牌与群选择；未同意群列表不得请求、未勾选群不得读内容。验收日志不上传群号、正文或令牌。
7. 实测 EXE/ZIP 交叉升级和卸载、正常用户凭证保护、程序占用/权限失败与恢复；记录环境及结果，未执行项继续标为未验证。
