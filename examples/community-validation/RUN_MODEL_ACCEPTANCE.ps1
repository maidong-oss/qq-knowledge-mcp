[CmdletBinding()]
param(
    [string]$CodexExe,
    [string]$RunsDirectory = (Join-Path ([IO.Path]::GetTempPath()) 'qqk-order007-runs'),
    [switch]$PrepareOnly
)

$ErrorActionPreference = 'Stop'
$pinnedSource = 'c37a95e3637280b7602edc87df1dffd0cdd262b6'
$bundlePath = Join-Path $PSScriptRoot 'QQKnowledge-0.2.0-rc.3-onboarding2-windows-x64.zip'
$fixturePath = Join-Path $PSScriptRoot 'correction.jsonl'
$promptPath = Join-Path $PSScriptRoot 'neutral-prompt.txt'
$utf8 = [Text.UTF8Encoding]::new($false)

function Assert-Digest([string]$Path, [string]$Expected) {
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Expected) {
        throw 'Candidate or fixture SHA256 mismatch.'
    }
}

function Quote-Argument([string]$Value) {
    # ProcessStartInfo.Arguments uses MS C runtime quoting in Windows PowerShell 5.1.
    '"' + (($Value -replace '(\\*)"', '$1$1\"') -replace '(\\+)$', '$1$1') + '"'
}

function Invoke-Process([string]$Exe, [string[]]$Argv, [string]$WorkingDirectory,
                        [string]$InputText, [int]$TimeoutSeconds, [hashtable]$SetEnvironment) {
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $Exe
    $start.Arguments = (($Argv | ForEach-Object { Quote-Argument $_ }) -join ' ')
    $start.WorkingDirectory = $WorkingDirectory
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardInput = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    if ($start.PSObject.Properties['StandardInputEncoding']) { $start.StandardInputEncoding = $utf8 }
    $start.StandardOutputEncoding = $utf8
    $start.StandardErrorEncoding = $utf8
    foreach ($key in @($start.EnvironmentVariables.Keys)) {
        if ($key -like 'QQK_*' -or $key -in @('OPENAI_API_KEY','OPENAI_BASE_URL','CODEX_API_KEY')) {
            $start.EnvironmentVariables.Remove($key)
        }
    }
    foreach ($key in $SetEnvironment.Keys) {
        $start.EnvironmentVariables[$key] = [string]$SetEnvironment[$key]
    }
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $proc = [Diagnostics.Process]::Start($start)
    try {
        $out = $proc.StandardOutput.ReadToEndAsync()
        $err = $proc.StandardError.ReadToEndAsync()
        if ($InputText) {
            $bytes = $utf8.GetBytes($InputText)
            $proc.StandardInput.BaseStream.Write($bytes, 0, $bytes.Length)
        }
        $proc.StandardInput.Close()
        $timedOut = -not $proc.WaitForExit(1000 * $TimeoutSeconds)
        if ($timedOut) { $proc.Kill(); [void]$proc.WaitForExit(4000) }
        $stdoutReady = $out.Wait(4000)
        $stderrReady = $err.Wait(4000)
        [pscustomobject]@{
            ExitCode = if ($proc.HasExited) { $proc.ExitCode }
            TimedOut = $timedOut
            Seconds = [Math]::Round($clock.Elapsed.TotalSeconds, 3)
            Stdout = if ($stdoutReady) { $out.Result } else { '' }
            Stderr = if ($stderrReady) { $err.Result } else { '' }
        }
    } finally {
        $proc.Dispose()
    }
}

function Read-Jsonl([string]$Text) {
    foreach ($line in ($Text -split '\r?\n')) {
        if (-not $line.StartsWith('{')) { continue }
        try { ConvertFrom-Json -InputObject $line -ErrorAction Stop } catch { continue }
    }
}

function Turn-Summary($Run) {
    $events = @(Read-Jsonl $Run.Stdout)
    $items = @($events | Where-Object type -eq 'item.completed' | ForEach-Object item)
    $answer = [string]($items | Where-Object type -eq 'agent_message' | Select-Object -Last 1).text
    # Only report known tool names and state, never tool payloads or raw stderr.
    $calls = @($items | Where-Object {
        $_.type -eq 'mcp_tool_call' -and $_.server -eq 'qqKnowledge' -and
        $_.tool -in @('qq_search','qq_get_context','qq_get_entry','qq_sources','qq_refresh_recent','qq_refresh_file_index')
    } | ForEach-Object {
        $result = if ($null -ne $_.result) { $_.result | ConvertTo-Json -Depth 16 -Compress } else { '' }
        [pscustomobject]@{
            tool = $_.tool
            status = $_.status
            reported_error = $null -ne $_.error -or $result -match '"(?:isError|is_error)":true'
            correction_uri_in_result = $result -match 'qqk://group/10001/message/109'
        }
    })
    $failures = $Run.Stderr + [Environment]::NewLine + (($events | Where-Object type -in @('error','turn.failed') | ConvertTo-Json -Depth 6) -join ' ')
    $category = if ($Run.TimedOut) { 'timeout' } elseif ($failures -match 'in-process app-server client') {
        'codex_native_initialization'
    } elseif ($failures -match '(mcp.*(?:startup|failed|timeout)|handshak).*(?:fail|error|timeout)') {
        'mcp_registration_or_startup'
    } elseif ($failures -match '401|403|429|authentication|not logged in|stream disconnected|failed to connect|quota') {
        'model_access_or_network'
    } elseif ($Run.ExitCode -ne 0) { 'codex_process' } else { 'none' }
    $code = if ($failures -match '(?:os error|WinError)\s+(\d+)') { [int]$Matches[1] } else { $null }
    $skillRead = @($items | Where-Object {
        $_.type -eq 'command_execution' -and $_.exit_code -eq 0 -and
        $_.command -match 'qq-research[\\/]+SKILL\.md'
    }).Count -gt 0
    [ordered]@{
        exit_code = $Run.ExitCode
        timed_out = $Run.TimedOut
        seconds = $Run.Seconds
        category = $category
        os_error = $code
        turn_completed = @($events | Where-Object type -eq 'turn.completed').Count -gt 0
        other_mcp_calls = @($items | Where-Object {
            $_.type -eq 'mcp_tool_call' -and $_.server -ne 'qqKnowledge'
        }).Count
        calls = $calls
        skill_read_command_observed = $skillRead
        answer = $answer
    }
}

function Save-Evidence([string]$Status) {
    $evidence['status'] = $Status
    [IO.File]::WriteAllText($evidencePath, ($evidence | ConvertTo-Json -Depth 12) + [Environment]::NewLine, $utf8)
    Write-Host "Evidence: $evidencePath"
}

function Invoke-CodexTurn([string[]]$Argv, [string]$WorkingDirectory, [string]$Prompt, [int]$Seconds) {
    try {
        Turn-Summary (Invoke-Process $CodexExe $Argv $WorkingDirectory $Prompt $Seconds @{})
    } catch {
        $cause = $_.Exception.GetBaseException()
        [ordered]@{
            exit_code = $null
            category = 'native_launch_or_capture'
            exception_type = $cause.GetType().Name
            os_error = if ($cause -is [ComponentModel.Win32Exception]) { $cause.NativeErrorCode }
            turn_completed = $false
            calls = @()
            answer = ''
        }
    }
}

Assert-Digest $bundlePath '2db21b47a83f4d98efdee5962260448a0544033d795e2aed66b2a4afaacf5548'
Assert-Digest $fixturePath '9924dbafbe6abad41bb3db441ff4b9a864f3f4411e77427226b75295950a8cf5'
Assert-Digest $promptPath '76f87315d8c641551c56c78e428dea2ac17da9ade00ccddf2db5273c93777134'

if (-not $PrepareOnly) {
    $groups = & "$env:windir\System32\whoami.exe" /groups /fo csv /nh | Out-String
    $isInteractive = [Diagnostics.Process]::GetCurrentProcess().SessionId -gt 0 -and [Environment]::UserInteractive
    if (-not $isInteractive -or $groups -notmatch 'S-1-16-8192' -or $groups -match 'S-1-5-32-544') {
        throw 'Use an independent, non-administrator Windows account in an interactive PowerShell window.'
    }
    if (-not $CodexExe) { $CodexExe = (Get-Command codex.exe -CommandType Application -ErrorAction Stop).Source }
    $CodexExe = (Resolve-Path -LiteralPath $CodexExe).Path
}

$runRoot = Join-Path ([IO.Path]::GetFullPath($RunsDirectory)) ([guid]::NewGuid().ToString('N'))
$project = Join-Path $runRoot 'synthetic-project'
$control = Join-Path $runRoot 'control'
New-Item -ItemType Directory -Path $project, $control | Out-Null
$evidencePath = Join-Path $runRoot 'ORDER007_EVIDENCE.json'
$evidence = [ordered]@{
    source = $pinnedSource
    mode = if ($PrepareOnly) { 'local_preparation_only' } else { 'standard_user_model' }
    windows_version = [Environment]::OSVersion.Version.ToString()
}
$common = @('exec','--ignore-user-config','--ephemeral','--skip-git-repo-check',
    '--sandbox','read-only','--json','--disable','plugins','--disable','remote_plugin',
    '--disable','apps','--disable','skill_mcp_dependency_install',
    '-c','approval_policy="never"','-c','web_search="disabled"',
    '-c','project_doc_max_bytes=0','-c','shell_environment_policy.inherit="none"')

if (-not $PrepareOnly) {
    $controlArgs = $common + @('-c','mcp_servers={}','-C',$control,'-')
    $first = Invoke-CodexTurn $controlArgs $control 'Synthetic connectivity check. Reply only QQK-007-OK.' 90
    $evidence['control'] = $first
    if ($first.exit_code -ne 0 -or -not $first.turn_completed -or $first.other_mcp_calls -or $first.calls.Count -or
        $first.answer -notmatch '\bQQK-007-OK\b') {
        Save-Evidence 'blocked_before_mcp'
        exit 2
    }
    Write-Host "Control completed in $($first.seconds)s."
}

$evidence['stage'] = 'offline_candidate_preparation'
try {
    $frozen = Join-Path $runRoot 'frozen-agent'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($bundlePath, $frozen)
    $qqk = Join-Path $frozen 'qqk.exe'
    $skill = Join-Path $frozen '_internal\assets\qq-research\SKILL.md'
    Assert-Digest $skill '98766d44440d498817e2287d9186a3fc3e5a2d7806b8f78ed24b07a02cb4b098'
    $skillDir = Join-Path $project '.agents\skills\qq-research'
    New-Item -ItemType Directory -Path $skillDir | Out-Null
    Copy-Item -LiteralPath $skill -Destination (Join-Path $skillDir 'SKILL.md')
    $indexPath = Join-Path $runRoot 'synthetic-index\index.sqlite3'
    $offline = @{ QQK_GROUP_IDS='10001'; QQK_DB_PATH=$indexPath }
    $import = Invoke-Process $qqk @('import-jsonl',$fixturePath) $project '' 30 $offline
    if ($import.ExitCode -ne 0 -or $import.TimedOut) { throw 'Frozen candidate import failed.' }
    $count = ($import.Stdout | ConvertFrom-Json).imported
    if ($count -ne 9) { throw 'Expected nine synthetic records.' }
    $entry = Invoke-Process $qqk @('show','msg:10001:101') $project '' 30 $offline
    $citation = 'qqk://group/10001/message/109'
    if ($entry.ExitCode -ne 0 -or $entry.Stdout -notmatch [regex]::Escape($citation)) {
        throw 'Frozen candidate CLI could not retrieve the synthetic correction.'
    }
    $evidence['fixture'] = @{ imported=$count; import_seconds=$import.Seconds; cli_correction_found=$true }
    $evidence['skill'] = @{ staged=$true; sha256=(Get-FileHash -LiteralPath $skill).Hash.ToLowerInvariant() }
} catch {
    Save-Evidence 'offline_preparation_failed'
    throw
}
if ($PrepareOnly) {
    Save-Evidence 'prepared_model_not_run'
    exit 0
}

$evidence['stage'] = 'live_model'
$command = ConvertTo-Json -Compress -InputObject $qqk
$dbSetting = ConvertTo-Json -Compress -InputObject $indexPath
$projectKey = ConvertTo-Json -Compress -InputObject $project
$server = 'mcp_servers={qqKnowledge={command=' + $command + ',args=["serve"],env={QQK_GROUP_IDS="10001",QQK_DB_PATH=' + $dbSetting + '}}}'
$modelArgs = $common + @('-c',('projects.' + $projectKey + '.trust_level="trusted"'),
    '-c',$server,'-C',$project,'-')
$prompt = [IO.File]::ReadAllText($promptPath, $utf8).Trim()
$model = Invoke-CodexTurn $modelArgs $project $prompt 180
$evidence['model'] = $model
$tools = @($model.calls | Where-Object { $_.status -eq 'completed' -and -not $_.reported_error } | ForEach-Object tool)
$evidence['checks'] = [ordered]@{
    qq_search = $tools -contains 'qq_search'
    qq_get_context = $tools -contains 'qq_get_context'
    mentions_47_seconds = $model.answer -match '(?<!\d)47\s*(?:\u79d2|seconds?\b)'
    correction_uri = $model.answer.Contains($citation)
    withdrawal_needs_semantic_review = $true
}
if ($model.exit_code -eq 0 -and $model.turn_completed -and -not $model.other_mcp_calls -and
    $evidence.checks.qq_search -and $evidence.checks.qq_get_context -and
    $evidence.checks.mentions_47_seconds -and $evidence.checks.correction_uri) {
    Save-Evidence 'review_answer_and_skill_evidence'
    exit 0
}
Save-Evidence 'model_acceptance_not_met'
exit 3
