@echo off
chcp 65001 >nul
setlocal DisableDelayedExpansion
set "QQK_BUNDLE_DIR=%~dp0"
powershell.exe -NoLogo -NoProfile -Command "$ErrorActionPreference='Stop';try{$r=[IO.Path]::GetFullPath($env:QQK_BUNDLE_DIR).TrimEnd('\');$mp=Join-Path $r 'BUNDLE-MANIFEST.json';if((Get-Item -LiteralPath $mp).Length -gt 4194304){exit 2};$m=Get-Content -LiteralPath $mp -Raw -Encoding UTF8|ConvertFrom-Json;if($m.schema -ne 1){exit 2};$names=New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase);$size=0L;foreach($e in $m.files.PSObject.Properties){$n=$e.Name;if($n -match '[\\:\r\n]' -or $n.StartsWith('/') -or ($n.Split('/') -contains '..') -or -not $names.Add($n) -or $e.Value -notmatch '^[0-9a-f]{64}$'){exit 2};$p=[IO.Path]::GetFullPath((Join-Path $r $n));if(-not $p.StartsWith($r+'\',[StringComparison]::OrdinalIgnoreCase)){exit 2};$f=Get-Item -LiteralPath $p;if($f.PSIsContainer -or ($f.Attributes -band 1024)){exit 2};$a=$f.Directory;while($a){if($a.Attributes -band 1024){exit 2};$a=$a.Parent};$size+=$f.Length;if($size -gt 536870912 -or $names.Count -gt 8000){exit 2};$stream=[IO.File]::OpenRead($p);$sha=[Security.Cryptography.SHA256]::Create();try{$hash=[BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','').ToLowerInvariant()}finally{$stream.Dispose();$sha.Dispose()};if($hash -ne $e.Value){exit 2}};foreach($f in Get-ChildItem -LiteralPath $r -Recurse -Force -File){$n=$f.FullName.Substring($r.Length+1).Replace('\','/');if($n -ne 'BUNDLE-MANIFEST.json' -and -not $names.Contains($n)){exit 2}};if(-not $names.Contains('qqk.exe') -or -not $names.Contains('QQKnowledge.exe')){exit 2};exit 0}catch{exit 2}"
if errorlevel 1 goto integrity_failed
echo SHA256 文件校验通过；哈希不能证明发布者身份。
if /i "%~1"=="verify" exit /b 0
set "QQK_EXEC_DIR=%~dp0"
if /i not "%~1"=="uninstall" goto launch
set "QQK_EXEC_DIR=%TEMP%\qqk-uninstall-%RANDOM%-%RANDOM%-%RANDOM%"
if exist "%QQK_EXEC_DIR%" exit /b 2
robocopy "%~dp0." "%QQK_EXEC_DIR%" /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto copy_failed
:launch
if "%~2"=="" goto interactive
"%QQK_EXEC_DIR%\qqk.exe" --install-action %*
set "QQK_RESULT=%errorlevel%"
goto done
:interactive
start "" /wait "%QQK_EXEC_DIR%\QQKnowledge.exe" --installer-ui %1
set "QQK_RESULT=%errorlevel%"
:done
if /i not "%~1"=="uninstall" exit /b %QQK_RESULT%
powershell.exe -NoLogo -NoProfile -Command "$p=[IO.Path]::GetFullPath($env:QQK_EXEC_DIR);$t=[IO.Path]::GetFullPath($env:TEMP).TrimEnd('\')+'\';if($p.StartsWith($t,[StringComparison]::OrdinalIgnoreCase) -and [IO.Path]::GetFileName($p).StartsWith('qqk-uninstall-')){Remove-Item -LiteralPath $p -Recurse -Force -ErrorAction SilentlyContinue}"
exit /b %QQK_RESULT%
:integrity_failed
echo SHA256 校验失败或校验命令被系统策略阻止；安装已停止。
exit /b 2
:copy_failed
echo 无法准备卸载临时程序；接入尚未清理。请检查临时目录权限、磁盘空间或程序占用后重试。
exit /b 2
