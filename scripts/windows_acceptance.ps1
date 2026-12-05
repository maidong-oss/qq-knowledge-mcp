[CmdletBinding()]
param(
    [string]$SetupExe = '',
    [string]$AgentZip = '',
    [string]$WorkRoot = '',
    [switch]$KeepWorkingDirectory,
    [switch]$SkipSha256
)

$ErrorActionPreference = 'Stop'
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $SetupExe) {
    $SetupExe = (Get-ChildItem -LiteralPath $scriptDir -Filter 'QQKnowledge-*-windows-x64-setup.exe' | Select-Object -First 1).FullName
}
if (-not $AgentZip) {
    $AgentZip = (Get-ChildItem -LiteralPath $scriptDir -Filter 'QQKnowledge-*-windows-x64.zip' | Select-Object -First 1).FullName
}
if (-not $SetupExe -or -not (Test-Path -LiteralPath $SetupExe)) { throw '找不到 Windows EXE 安装包。' }
if (-not $AgentZip -or -not (Test-Path -LiteralPath $AgentZip)) { throw '找不到 Windows Agent ZIP。' }
if (-not $WorkRoot) {
    $WorkRoot = Join-Path $env:TEMP ('qqk-acceptance-' + [guid]::NewGuid().ToString('N'))
}
$WorkRoot = [IO.Path]::GetFullPath($WorkRoot)
if (Test-Path -LiteralPath $WorkRoot) { throw 'WorkRoot 必须是尚不存在的新目录，不能复用用户目录。' }
$ancestor = [IO.Directory]::GetParent($WorkRoot)
if (-not $ancestor) { throw 'WorkRoot 不能是磁盘根目录。' }
while ($ancestor) {
    if ($ancestor.Exists -and ($ancestor.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'WorkRoot 不允许通过符号链接或目录联接访问。'
    }
    $ancestor = $ancestor.Parent
}
New-Item -ItemType Directory -Path $WorkRoot -ErrorAction Stop | Out-Null
$results = New-Object System.Collections.Generic.List[object]

function Add-Result([string]$Name, [bool]$Ok, [string]$Detail) {
    $results.Add([pscustomobject]@{ Name = $Name; Ok = $Ok; Detail = $Detail })
    $prefix = if ($Ok) { 'PASS' } else { 'FAIL' }
    Write-Host ("[{0}] {1}: {2}" -f $prefix, $Name, $Detail)
}

function Stop-Acceptance([string]$Reason) {
    $failedRows = @($results | Where-Object { -not $_.Ok })
    [pscustomobject]@{
        passed = $results.Count - $failedRows.Count
        failed = $failedRows.Count
        stopped_reason = $Reason
        results = @($results.ToArray())
    } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $WorkRoot 'acceptance-results.json') -Encoding UTF8
    Write-Host ('WINDOWS ACCEPTANCE STOPPED: ' + $Reason)
    exit 1
}

function Invoke-Logged([string]$Label, [scriptblock]$Action) {
    try {
        $output = & $Action 2>&1 | Out-String
        return [pscustomobject]@{ Ok = $true; Output = $output; Error = '' }
    } catch {
        return [pscustomobject]@{ Ok = $false; Output = ''; Error = $_.Exception.Message }
    }
}

function Invoke-CmdScript([string]$Path, [string[]]$Arguments) {
    $output = & $Path @Arguments 2>&1 | Out-String
    return [pscustomobject]@{ ExitCode = $LASTEXITCODE; Output = $output }
}

function Invoke-SetupProcess([string]$Path, [string[]]$Arguments, [ValidateRange(1, 3600)][int]$TimeoutSeconds = 180) {
    $quoted = foreach ($arg in $Arguments) {
        if ($arg -match '[\s"]') { '"' + ($arg -replace '"', '\"') + '"' } else { $arg }
    }
    $proc = Start-Process -FilePath $Path -ArgumentList ($quoted -join ' ') -PassThru -WindowStyle Hidden
    try {
        if (-not $proc.WaitForExit($TimeoutSeconds * 1000)) {
            Write-Host ('EXE 安装等待超时（' + $TimeoutSeconds + ' 秒）；停止本次测试进程，保留日志。')
            # Only target this launch's process tree; never kill by executable name.
            $killInfo = New-Object System.Diagnostics.ProcessStartInfo
            $killInfo.FileName = Join-Path $env:SystemRoot 'System32\taskkill.exe'
            $killInfo.Arguments = '/PID ' + $proc.Id + ' /T /F'
            $killInfo.UseShellExecute = $false
            $killInfo.CreateNoWindow = $true
            $killer = [Diagnostics.Process]::Start($killInfo)
            try {
                if (-not $killer.WaitForExit(10000)) { $killer.Kill() }
            } finally { $killer.Dispose() }
            if (-not $proc.WaitForExit(10000)) {
                $proc.Kill()
                if (-not $proc.WaitForExit(10000)) { throw '无法停止超时的安装测试进程。' }
            }
            return 124
        }
        return $proc.ExitCode
    } finally { $proc.Dispose() }
}

function Get-FileDigest([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '').ToLowerInvariant() }
    finally { $stream.Dispose(); $sha.Dispose() }
}

function Assert-File([string]$Path, [string]$Label) {
    if (-not (Test-Path -LiteralPath $Path)) { throw "$Label 不存在: $Path" }
}

Write-Host "QQ Knowledge MCP Windows 验收"
Write-Host "WorkRoot: $WorkRoot"
$sumFile = Join-Path (Split-Path -Parent $SetupExe) 'SHA256SUMS.txt'
if ($SkipSha256) {
    Add-Result 'SHA256' $false '跳过校验不能算通过，且不会执行安装程序。'
} else {
    try {
        Assert-File $sumFile 'SHA256SUMS.txt'
        $hashes = @{}
        foreach ($line in Get-Content -LiteralPath $sumFile -Encoding UTF8) {
            if ($line -match '^([0-9a-fA-F]{64})\s{2}(.+)$') { $hashes[$matches[2]] = $matches[1].ToLowerInvariant() }
        }
        foreach ($file in @($SetupExe, $AgentZip)) {
            $name = Split-Path -Leaf $file
            if (-not $hashes.ContainsKey($name)) { throw "SHA256SUMS.txt 缺少 $name" }
            $actual = Get-FileDigest $file
            if ($actual -ne $hashes[$name]) { throw "$name SHA256 不匹配" }
        }
        Add-Result 'SHA256' $true 'EXE、Agent ZIP 与 SHA256SUMS.txt 一致'
    } catch {
        Add-Result 'SHA256' $false $_.Exception.Message
    }
}

if (@($results | Where-Object { -not $_.Ok }).Count -gt 0) {
    Stop-Acceptance 'integrity_not_verified'
}

$agentDir = Join-Path $WorkRoot 'agent'
$app = Join-Path $WorkRoot 'program'
$data = Join-Path $WorkRoot 'data'
$codex = Join-Path $WorkRoot 'codex-home'
$skills = Join-Path $WorkRoot 'skills-home'
$appBad = Join-Path $WorkRoot 'program-tampered'
$dataBad = Join-Path $WorkRoot 'data-tampered'
$codexBad = Join-Path $WorkRoot 'codex-tampered'
$skillsBad = Join-Path $WorkRoot 'skills-tampered'
Expand-Archive -LiteralPath $AgentZip -DestinationPath $agentDir -Force
$install = Join-Path $agentDir '安装QQ知识库.cmd'
$update = Join-Path $agentDir '更新QQ知识库.cmd'
$uninstall = Join-Path $agentDir '卸载QQ知识库.cmd'
$verify = Join-Path $agentDir '校验QQ知识库.cmd'
foreach ($file in @($install, $update, $uninstall, $verify)) { Assert-File $file '中文安装脚本' }

$verifyResult = Invoke-CmdScript $verify @()
Add-Result 'Agent ZIP 内置校验' ($verifyResult.ExitCode -eq 0) ("exit=" + $verifyResult.ExitCode)
if ($verifyResult.ExitCode -ne 0) { Stop-Acceptance 'bundle_verification_failed' }

$common = @('--install-dir', $app, '--data-dir', $data, '--codex-home', $codex, '--skills-home', $skills)
$first = Invoke-CmdScript $install (@('--non-interactive', '--confirm', '--demo') + $common)
$profile = Join-Path $data 'profile.json'
$db = Join-Path $data 'index.sqlite3'
$config = Join-Path $codex 'config.toml'
$firstOk = $first.ExitCode -eq 0 -and (Test-Path -LiteralPath $profile) -and (Test-Path -LiteralPath $db) -and (Test-Path -LiteralPath $config)
Add-Result '首次 ZIP 安装' $firstOk ("exit=" + $first.ExitCode)
if (-not $firstOk) {
    Write-Host $first.Output
    Stop-Acceptance 'first_install_failed'
}
$profileHash = if (Test-Path $profile) { Get-FileDigest $profile } else { '' }
$repeat = Invoke-CmdScript $install (@('--non-interactive', '--confirm', '--demo') + $common)
$repeatOk = $repeat.ExitCode -eq 0 -and (Test-Path $profile) -and ((Get-FileDigest $profile) -eq $profileHash)
Add-Result '重复安装保留数据' $repeatOk ("exit=" + $repeat.ExitCode)

try {
    $state = Get-Content -LiteralPath (Join-Path $app 'management\install-state.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $activeExe = Join-Path $app ($state.active + '\qqk.exe')
    Assert-File $activeExe '活动 qqk.exe'
    $statusOutput = & $activeExe --install-action status --install-dir $app 2>&1 | Out-String
    $statusOk = $LASTEXITCODE -eq 0 -and $statusOutput -match '"status":\s*"installed"'
    Add-Result 'MCP 状态与健康安装' $statusOk ("exit=" + $LASTEXITCODE)
} catch {
    Add-Result 'MCP 状态与健康安装' $false $_.Exception.Message
}

$skill = Join-Path $skills 'qq-research\SKILL.md'
if (Test-Path $skill) {
    Add-Content -LiteralPath $skill -Value 'synthetic acceptance user edit' -Encoding UTF8
    $conflict = Invoke-CmdScript $update (@('--non-interactive', '--confirm') + $common)
    $conflictOk = $conflict.ExitCode -eq 4
    Add-Result '修改过的 Skill 默认阻止更新' $conflictOk ("exit=" + $conflict.ExitCode)
    $replace = Invoke-CmdScript $update (@('--non-interactive', '--confirm', '--replace-skill-confirmed') + $common)
    $backup = @(Get-ChildItem -LiteralPath $data -Filter 'skill-backup-*.md' -ErrorAction SilentlyContinue)
    Add-Result '确认后更新 Skill 并备份' ($replace.ExitCode -eq 0 -and $backup.Count -gt 0) ("exit=" + $replace.ExitCode)
} else {
    Add-Result 'Skill 更新' $false '未找到 qq-research/SKILL.md'
}

$beforeExe = if (Test-Path $profile) { Get-FileDigest $profile } else { '' }
$setupArgs = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/QQKCONFIRM', '/QQKDEMO',
    "/QQKROOT=$app", "/QQKDATA=$data", "/QQKCODEXHOME=$codex", "/QQKSKILLSHOME=$skills", "/LOG=" + (Join-Path $WorkRoot 'inno.log'))
try {
    $exeCode = Invoke-SetupProcess $SetupExe $setupArgs
} catch {
    Add-Result 'ZIP 安装后由 EXE 升级' $false $_.Exception.Message
    Stop-Acceptance 'exe_launch_failed'
}
$exeOk = $exeCode -eq 0 -and (Test-Path $profile) -and ((Get-FileDigest $profile) -eq $beforeExe)
Add-Result 'ZIP 安装后由 EXE 升级' $exeOk ("exit=" + $exeCode)
if (-not $exeOk) { Stop-Acceptance 'exe_update_failed' }

$beforeZip = if (Test-Path $profile) { Get-FileDigest $profile } else { '' }
$cross = Invoke-CmdScript $update (@('--non-interactive', '--confirm') + $common)
$configText = if (Test-Path $config) { Get-Content -LiteralPath $config -Raw -Encoding UTF8 } else { '' }
$crossOk = $cross.ExitCode -eq 0 -and (Test-Path $profile) -and ((Get-FileDigest $profile) -eq $beforeZip) -and ($configText -match 'qqKnowledge')
Add-Result 'EXE 安装后由 ZIP 升级' $crossOk ("exit=" + $cross.ExitCode)

if (Test-Path $config) {
    Add-Content -LiteralPath $config -Value "`n[mcp_servers.acceptance_other]`ncommand = `"other.exe`"`n" -Encoding UTF8
}
$beforeUninstall = if (Test-Path $profile) { Get-FileDigest $profile } else { '' }
$remove = Invoke-CmdScript $uninstall (@('--non-interactive', '--confirm') + $common)
$configAfter = if (Test-Path $config) { Get-Content -LiteralPath $config -Raw -Encoding UTF8 } else { '' }
$uninstallOk = $remove.ExitCode -eq 0 -and (Test-Path $profile) -and (Test-Path $db) -and
    ((Get-FileDigest $profile) -eq $beforeUninstall) -and ($configAfter -match 'acceptance_other') -and ($configAfter -notmatch 'qqKnowledge')
Add-Result '卸载保留数据及其他 MCP' $uninstallOk ("exit=" + $remove.ExitCode)
$tamperedAgent = Join-Path $WorkRoot 'agent-tampered'
Copy-Item -LiteralPath $agentDir -Destination $tamperedAgent -Recurse -Force
$tamperedExe = Join-Path $tamperedAgent 'qqk.exe'
$stream = [IO.File]::Open($tamperedExe, [IO.FileMode]::Append, [IO.FileAccess]::Write)
try { $stream.WriteByte(0) } finally { $stream.Dispose() }
$bad = Invoke-CmdScript (Join-Path $tamperedAgent '安装QQ知识库.cmd') (@('--non-interactive', '--confirm', '--demo', '--install-dir', $appBad, '--data-dir', $dataBad, '--codex-home', $codexBad, '--skills-home', $skillsBad))
$badConfig = Join-Path $codexBad 'config.toml'
$badOk = $bad.ExitCode -eq 2 -and -not (Test-Path -LiteralPath (Join-Path $dataBad 'profile.json')) -and -not (Test-Path -LiteralPath $badConfig)
Add-Result '损坏安装包阻止安装并保护配置' $badOk ("exit=" + $bad.ExitCode)

$failed = @($results | Where-Object { -not $_.Ok })
$summary = [pscustomobject]@{
    timestamp = (Get-Date).ToString('o')
    setup = $SetupExe
    agent_zip = $AgentZip
    work_root = $WorkRoot
    passed = ($results.Count - $failed.Count)
    failed = $failed.Count
    results = $results
}
$summaryPath = Join-Path $WorkRoot 'acceptance-results.json'
$summary | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $summaryPath -Encoding UTF8
$results | Format-Table -AutoSize
Write-Host "验收结果: $($summary.passed) passed, $($summary.failed) failed"
Write-Host "结果文件: $summaryPath"
if ($failed.Count -eq 0) {
    Write-Host 'WINDOWS ACCEPTANCE PASSED'
    Write-Host '隔离验收目录已保留，便于复核；本脚本不自动递归删除目录。'
    exit 0
}
Write-Host 'WINDOWS ACCEPTANCE FAILED; 保留临时目录供检查。'
exit 1
