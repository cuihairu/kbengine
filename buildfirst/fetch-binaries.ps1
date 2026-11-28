# Fetch and verify kbengine 0.1.2 prebuilt binaries for testing (Windows).
# Usage: .\fetch-binaries.ps1 [-Repo cuihairu/kbengine] [-Tag 0.1.2]
param(
    [string]$Repo = "cuihairu/kbengine",
    [string]$Tag = "0.1.2"
)
$ErrorActionPreference = "Stop"

$asset = "kbengine-$Tag-win32.zip"
$base = "https://github.com/$Repo/releases/download/$Tag"

Write-Host "==> downloading $asset + SHA256SUMS"
Invoke-WebRequest "$base/$asset" -OutFile $asset
Invoke-WebRequest "$base/SHA256SUMS" -OutFile SHA256SUMS

Write-Host "==> verifying checksum"
$expected = (Select-String -Path SHA256SUMS -Pattern ([regex]::Escape($asset))).Line.Split(' ')[0]
$actual = (Get-FileHash $asset -Algorithm SHA256).Hash.ToLower()
if ($expected.ToLower() -ne $actual) { throw "SHA256 mismatch: $asset" }
Write-Host "OK $actual"

Write-Host "==> extracting"
Expand-Archive $asset -DestinationPath .

Write-Host @"

Done. To run a test server (cmd.exe):

    set KBE_ROOT=%CD%\kbe\
    set KBE_RES_PATH=%KBE_ROOT%res\
    set KBE_HYBRID_PATH=%KBE_ROOT%bin\Hybrid\

    cd kbe && start_server.bat
"@
