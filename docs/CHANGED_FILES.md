# rc.2 修改文件与验证索引

对比 rc.1 发布源码包，忽略纯换行差异。工作区原有 db.py、tests/conftest.py 和新增 storage.py 在审查前单独备份；没有回退这些修改。以下列表覆盖本轮及该工作区已有修改，不能全部视为本轮原创。

P0：storage.py/db.py、importers.py、extract.py、privacy_scan.py 及 test_p0_hardening.py，权限、并发、解析环境、逐行容错和已暂存数据扫描测试通过。
P1：db.context、test_p1_evidence.py、test_desktop.py、check_codex_client.py，双群纠正上下文、协议、真实Codex、授权撤销和配置回滚测试通过。
P2/Windows：profile/integration/desktop/wizard/diagnostics/messages、PyInstaller/Inno脚本、冻结与生命周期检查、中英文安装及验收文档。安装包构建成功；真实安装受沙箱系统目录限制失败，未冒称通过。

最终测试证据及剩余阻塞见 VALIDATION.md 和 INSTALL_VALIDATION.md。

## 修改文件

- `.github/workflows/test.yml`
- `.gitignore`
- `CHANGELOG.md`
- `CODEX_TASKS.md`
- `README.en.md`
- `README.md`
- `SECURITY.md`
- `docs/INTEGRATION.md`
- `docs/VALIDATION.md`
- `plugins/qq-knowledge/README.md`
- `plugins/qq-knowledge/plugin.json`
- `plugins/qq-knowledge/pyproject.toml`
- `plugins/qq-knowledge/qq_knowledge/__init__.py`
- `plugins/qq-knowledge/qq_knowledge/cli.py`
- `plugins/qq-knowledge/qq_knowledge/config.py`
- `plugins/qq-knowledge/qq_knowledge/db.py`
- `plugins/qq-knowledge/qq_knowledge/extract.py`
- `plugins/qq-knowledge/qq_knowledge/importers.py`
- `pyproject.toml`
- `requirements.lock`
- `scripts/check_distribution.py`
- `scripts/smoke_installed.py`
- `tests/conftest.py`
- `tests/test_db_and_import.py`
- `tests/test_regressions.py`

## 新增文件

- `.gitattributes`
- `docs/INSTALL_VALIDATION.md`
- `docs/WINDOWS.md`
- `packaging/windows/entry.py`
- `packaging/windows/installer.iss`
- `packaging/windows/qqknowledge.spec`
- `packaging/windows/requirements-build.txt`
- `plugins/qq-knowledge/qq_knowledge/assets/demo.jsonl`
- `plugins/qq-knowledge/qq_knowledge/assets/qq-research/SKILL.md`
- `plugins/qq-knowledge/qq_knowledge/desktop.py`
- `plugins/qq-knowledge/qq_knowledge/diagnostics.py`
- `plugins/qq-knowledge/qq_knowledge/integration.py`
- `plugins/qq-knowledge/qq_knowledge/messages.py`
- `plugins/qq-knowledge/qq_knowledge/profile.py`
- `plugins/qq-knowledge/qq_knowledge/storage.py`
- `plugins/qq-knowledge/qq_knowledge/wizard.py`
- `plugins/qq-knowledge/skills/setup/SKILL.md`
- `release-allowlist.json`
- `scripts/build_windows.ps1`
- `scripts/check_codex_client.py`
- `scripts/check_frozen.py`
- `scripts/privacy_scan.py`
- `scripts/release_check.py`
- `scripts/smoke_frozen.py`
- `scripts/smoke_lifecycle.py`
- `tests/test_desktop.py`
- `tests/test_p0_hardening.py`
- `tests/test_p1_evidence.py`
