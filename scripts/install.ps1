param(
    [string]$Python = "python",
    [string]$VenvDir = ""
)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
if (-not $VenvDir) { $VenvDir = Join-Path $RepoRoot ".venv" }
$VenvDir = [System.IO.Path]::GetFullPath($VenvDir)
& $Python -c "import sys; assert sys.version_info >= (3,11), 'Python 3.11+ required'"
if ($LASTEXITCODE -ne 0) { throw "Python version check failed" }
& $Python -m venv $VenvDir
if ($LASTEXITCODE -ne 0) { throw "Virtual environment creation failed" }
$VenvPython = Join-Path $VenvDir "Scripts/python.exe"
& $VenvPython -m pip install "pip==26.2.2"
if ($LASTEXITCODE -ne 0) { throw "pip installation failed" }
& $VenvPython -m pip install -r (Join-Path $RepoRoot "requirements.lock") (Join-Path $RepoRoot "plugins/qq-knowledge")
if ($LASTEXITCODE -ne 0) { throw "Package installation failed" }
& $VenvPython -m pip check
if ($LASTEXITCODE -ne 0) { throw "Dependency check failed" }
Write-Output "Installed. Configure QQK_GROUP_IDS and a private QQK_DB_PATH before use."
Write-Output "MCP command: $VenvDir/Scripts/qqk.exe serve"
