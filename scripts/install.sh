#!/usr/bin/env bash
set -euo pipefail
repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python_bin="${PYTHON:-python3}"
venv_dir="${1:-$repo_root/.venv}"
"$python_bin" -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ required"'
"$python_bin" -m venv "$venv_dir"
"$venv_dir/bin/python" -m pip install 'pip==26.2.2'
"$venv_dir/bin/python" -m pip install -r "$repo_root/requirements.lock" "$repo_root/plugins/qq-knowledge"
"$venv_dir/bin/python" -m pip check
printf '%s\n' 'Installed. Configure QQK_GROUP_IDS and a private QQK_DB_PATH before use.'
printf 'MCP command: %s/bin/qqk serve\n' "$venv_dir"
