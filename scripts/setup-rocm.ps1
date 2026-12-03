<#
.SYNOPSIS
  Idempotently create the isolated PaddleOCR-VL-1.8 Windows ROCm runtime venv.
.DESCRIPTION
  Requires uv (https://docs.astral.sh/uv/) and the local TheRock ROCm 7.2.1
  Windows wheelhouse plus the pre-release PaddleX/PaddleOCR source checkouts.
  The tracked locks/requirements-vl18-rocm.lock.txt freezes the working set;
  machine-local file:/// paths in that lock are rewritten to -Wheelhouse and
  -Vl18SrcRoot so the same lock can be replayed on another machine.
.PARAMETER Wheelhouse
  Directory containing torch-2.9.1+rocm7.2.1 / torchvision / rocm_sdk wheels.
.PARAMETER Vl18SrcRoot
  Directory containing the PaddleX and PaddleOCR source checkouts.
.PARAMETER VenvPath
  Target venv (default: <repo>/.venv-vl18-rocm).
#>
[CmdletBinding()]
param(
    [string] $Wheelhouse = "",
    [string] $Vl18SrcRoot = "",
    [string] $VenvPath = "",
    [string] $PythonVersion = "3.12"
)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $VenvPath) { $VenvPath = Join-Path $repoRoot ".venv-vl18-rocm" }
if (-not $Wheelhouse) { $Wheelhouse = Join-Path (Split-Path -Parent $repoRoot) "wheelhouse-rocm-7.2.1" }
if (-not $Vl18SrcRoot) { $Vl18SrcRoot = Join-Path (Split-Path -Parent $repoRoot) "vl18-src" }
$Wheelhouse = [System.IO.Path]::GetFullPath($Wheelhouse)
$Vl18SrcRoot = [System.IO.Path]::GetFullPath($Vl18SrcRoot)

function Find-Uv {
    $cmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $known = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\uv.exe"
    if (Test-Path $known) { return $known }
    throw "uv not found. Install with: winget install --id astral-sh.uv -e"
}
$uv = Find-Uv
Write-Host "uv: $uv"

$venvPython = Join-Path $VenvPath "Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating venv at $VenvPath (Python $PythonVersion) ..."
    & $uv venv $VenvPath --python $PythonVersion
    if ($LASTEXITCODE -ne 0) { throw "uv venv failed" }
} else {
    Write-Host "Using existing venv: $VenvPath"
}

$lock = Join-Path $repoRoot "locks\requirements-vl18-rocm.lock.txt"
if (-not (Test-Path $lock)) { throw "Lock file not found: $lock" }
$tmpLock = Join-Path $env:TEMP "vl18-rocm-lock-$PID.txt"
try {
    $lines = Get-Content -Encoding UTF8 $lock
    $rewritten = foreach ($line in $lines) {
        $out = $line
        $out = $out -replace 'file:///[A-Za-z]:/[^ ]*?/wheelhouse-rocm-7\.2\.1/', ('file:///' + ($Wheelhouse -replace '\\', '/') + '/')
        $out = $out -replace 'file:///[A-Za-z]:/[^ ]*?/vl18-src/', ('file:///' + ($Vl18SrcRoot -replace '\\', '/') + '/')
        $out
    }
    Set-Content -LiteralPath $tmpLock -Value $rewritten -Encoding UTF8
    Write-Host "Installing frozen runtime (rewritten wheel/source paths) ..."
    & $uv pip install --python $venvPython -r $tmpLock
    if ($LASTEXITCODE -ne 0) { throw "uv pip install failed with exit code $LASTEXITCODE" }
} finally {
    Remove-Item -LiteralPath $tmpLock -Force -ErrorAction SilentlyContinue
}

Write-Host "uv pip check ..."
& $uv pip check --python $venvPython
if ($LASTEXITCODE -ne 0) { throw "uv pip check reported incompatible packages" }

Write-Host ""
Write-Host "Runtime ready: $venvPython" -ForegroundColor Green
Write-Host "Next: powershell -ExecutionPolicy Bypass -File scripts\verify-rocm.ps1"