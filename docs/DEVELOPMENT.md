# 高级使用、开发与构建

面向开发者和社区试用者。当前可从源码安装并运行 [合成离线试用](SOURCE_TRIAL.md)。Windows 安装制品暂缓发布。Python 版本为 `0.2.0rc3`；插件、Git 标签和用户界面版本为 `0.2.0-rc.3-onboarding2`，是同一预发布候选版，基于 onboarding2。

## 源码安装

需要 Python 3.11+。在仓库根目录：

    python -m venv .venv
    # Windows
    .venv/Scripts/python.exe -m pip install -r requirements-dev.txt -e ./plugins/qq-knowledge
    # macOS/Linux
    .venv/bin/python -m pip install -r requirements-dev.txt -e ./plugins/qq-knowledge

也可用 `scripts/install.ps1` 或 `scripts/install.sh`。脚本不会连接 QQ 或修改 Codex 配置。

## 合成离线演示

Windows PowerShell：

    $env:QQK_GROUP_IDS = '10001,10002'
    $env:QQK_DB_PATH = "$env:LOCALAPPDATA/qq-knowledge/demo.sqlite3"
    ./.venv/Scripts/qqk.exe import-jsonl ./examples/demo.jsonl
    ./.venv/Scripts/qqk.exe search '连接池'

macOS/Linux：

    export QQK_GROUP_IDS='10001,10002'
    export QQK_DB_PATH="$HOME/.qq-knowledge/demo.sqlite3"
    .venv/bin/qqk import-jsonl examples/demo.jsonl
    .venv/bin/qqk search '连接池'

这里群号、记录和内容均为合成样例；真实使用必须由用户明确授权。不要把真实数据库、导出、附件、令牌或私有路径放进仓库。

## NapCat 与文件

仅使用用户控制、带令牌且绑定本机的第三方 NapCat 服务。私下设置 `QQK_NAPCAT_URL`、`QQK_NAPCAT_TOKEN`，然后显式执行 `qqk sync-recent`、`qqk sync-history` 或 `qqk sync-files`。文件默认只索引名称。正文下载同时需要 `--download` 和精确的 `QQK_ALLOWED_DOWNLOAD_HOSTS`；HTTPS、公开 IP、大小和重定向限制仍然生效。不要把实际口令写入公开文件。

历史同步、游标、正文提取、授权撤销和保留的具体边界见 [安全说明](../SECURITY.md)、[Windows 指南](WINDOWS.md) 和 [集成说明](INTEGRATION.md)。附件被视为不可信数据；隔离进程的资源限制不是完整操作系统沙箱。

## Codex MCP 与 Skill

桌面向导优先调用已安装的 Codex CLI 注册，并保护原有配置。手动注册时，用环境实际的绝对 `qqk` 路径作为 stdio 命令，参数为 `serve`，并让客户端继承必要的 `QQK_*` 环境变量。详细配置见 [集成说明](INTEGRATION.md)。用户级 `qq-research` Skill 位于 `plugins/qq-knowledge/skills/qq-research`；未经用户明确确认不得修改其他项目的 AGENTS.md。

六个工具为 `qq_search`、`qq_get_entry`、`qq_get_context`、`qq_sources`、`qq_refresh_recent`、`qq_refresh_file_index`。刷新只写本机索引，QQ 侧保持只读。空结果、内容裁剪、解析失败或覆盖不完整不能视为完整结论。

## 构建与检查

    python scripts/release_check.py --require-git --schema-dir <已审核的schema目录>
    python -m pytest tests/test_mcp_stdio.py -q
    python -m build plugins/qq-knowledge --no-isolation
    python scripts/check_distribution.py

GitHub Actions 还覆盖不同操作系统与 Python 版本，并执行依赖审计；本地执行与远程 CI 是两种独立证据。`Windows Release Acceptance` 工作流在 `windows-latest` 上额外构建 EXE/ZIP 并运行自动安装生命周期。Windows x64 上安装锁定的构建依赖和已验证来源的 Inno Setup 后：

    ./scripts/build_windows.ps1 -Iscc <ISCC.exe> -OutputDir <输出目录>

构建脚本生成 EXE 和完整 ZIP、运行库存及冒烟测试并生成 SHA256。测试、人工验收及实际未验证项见 [本版验证](RELEASE_VALIDATION.md)。构建结果是未签名候选版；SHA256 不能单独证明发布者身份。
