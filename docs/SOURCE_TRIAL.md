# 从源码试用 / Source trial

以下步骤使用仓库自带的合成消息。准备 Python 3.11+ 和 Git，或者从仓库下载源码 ZIP 并解压。首次安装需要从 Python 包索引获取依赖，安装后试用可离线完成。请在新的专用终端运行。Windows 安装制品暂缓发布。

Use Python 3.11+ and Git, or download and extract the repository's source ZIP. Installation fetches Python dependencies. The demo uses bundled records and can then run offline. Use a separate terminal.

```text
git clone https://github.com/maidong-oss/qq-knowledge-mcp.git
cd qq-knowledge-mcp
python -m venv .venv
```

如果使用源码 ZIP，请直接进入解压后的仓库根目录并创建虚拟环境。macOS 或 Linux 可按系统情况将 `python` 换成 `python3`。

If you extracted the source ZIP, enter the extracted repository root and create the virtual environment there. On macOS or Linux, use `python3` if your Python command uses that name.

## Windows PowerShell

```powershell
./.venv/Scripts/python.exe -m pip install -e ./plugins/qq-knowledge
if ($LASTEXITCODE -ne 0) { throw 'Source install failed' }

Get-ChildItem Env:QQK_* | ForEach-Object {
    [Environment]::SetEnvironmentVariable($_.Name, $null, 'Process')
}
$demoRoot = Join-Path ([IO.Path]::GetTempPath()) ('qqk-synthetic-' + [guid]::NewGuid())
$env:QQK_DB_PATH = Join-Path $demoRoot 'index.sqlite3'
$env:QQK_GROUP_IDS = '10001'
./.venv/Scripts/qqk.exe import-jsonl ./examples/community-validation/correction.jsonl
if ($LASTEXITCODE -ne 0) { throw 'Synthetic import failed' }
./.venv/Scripts/qqk.exe search '黎明队列探针'
if ($LASTEXITCODE -ne 0) { throw 'First search failed' }
./.venv/Scripts/qqk.exe search '更正'
```

## macOS / Linux

```sh
(
    .venv/bin/python -m pip install -e ./plugins/qq-knowledge || exit 1
    for qqk_name in $(env | sed -n 's/^\(QQK_[A-Za-z0-9_]*\)=.*/\1/p'); do
        unset "$qqk_name"
    done
    qqk_demo_root="$(mktemp -d)" || exit 1
    export QQK_DB_PATH="$qqk_demo_root/new-index/index.sqlite3"
    export QQK_GROUP_IDS=10001
    .venv/bin/qqk import-jsonl examples/community-validation/correction.jsonl &&
    .venv/bin/qqk search '黎明队列探针' &&
    .venv/bin/qqk search '更正'
)
```

## 核对结果 / Check the results

- 导入九条合成消息。 / The import reports nine synthetic messages.
- 第一次搜索返回暂定 12 秒的消息。 / The first search returns the provisional 12-second recommendation. `qqk://group/10001/message/101`
- 第二次搜索返回对消息 101 的回复，正式采用 47 秒并撤回 12 秒。 / The second search returns the reply to message 101 that adopts 47 seconds and retracts 12 seconds. `qqk://group/10001/message/109`

对照的是 CLI 导入、检索和引用。模型主动查询和选取引用需要独立评测。若遇到失败，请保留失败阶段、系统版本和最小合成复现。反馈仅使用合成样例与脱敏结果。

This trial checks CLI import, search and citations. Evaluate autonomous model retrieval and citation selection separately. Report the failing step, version, OS and a synthetic reproduction. [Issue chooser](https://github.com/maidong-oss/qq-knowledge-mcp/issues/new/choose)
