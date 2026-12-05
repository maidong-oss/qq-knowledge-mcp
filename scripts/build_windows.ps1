param([string]$Iscc = 'ISCC.exe', [string]$OutputDir = 'dist')
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Build on Windows x64.' }
python scripts/privacy_scan.py
if ($LASTEXITCODE -ne 0) { throw 'Source privacy scan failed.' }
python -m PyInstaller --noconfirm --clean --distpath $OutputDir packaging/windows/qqknowledge.spec
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
$payload = (Resolve-Path (Join-Path $OutputDir 'QQKnowledge')).Path
python scripts/prepare_agent_bundle.py $payload
if ($LASTEXITCODE -ne 0) { throw 'Agent bundle generation failed.' }
python scripts/check_frozen.py $payload
if ($LASTEXITCODE -ne 0) { throw 'Bundle inventory check failed.' }
python scripts/smoke_frozen.py --executable (Join-Path $payload 'qqk.exe')
if ($LASTEXITCODE -ne 0) { throw 'Standalone acceptance failed.' }
$destination = (Resolve-Path $OutputDir).Path
& $Iscc "/DPayloadDir=$payload" "/DOutputPath=$destination" packaging/windows/installer.iss
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup failed.' }
python scripts/smoke_agent_install.py --bundle $payload
if ($LASTEXITCODE -ne 0) { throw 'Agent lifecycle failed.' }
python scripts/build_agent_zip.py $payload (Join-Path $OutputDir 'QQKnowledge-0.2.0-rc.3-onboarding2-windows-x64.zip')
python scripts/checksums.py generate $OutputDir
if ($LASTEXITCODE -ne 0) { throw 'Checksum generation failed.' }
python scripts/checksums.py verify $OutputDir
if ($LASTEXITCODE -ne 0) { throw 'Checksum verification failed.' }
