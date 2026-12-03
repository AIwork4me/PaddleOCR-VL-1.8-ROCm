<#
.SYNOPSIS
  Verify the PaddleOCR-VL-1.8 Windows ROCm runtime. Exit 0 = PASS.
.PARAMETER VenvPath
  ROCm venv to verify (default: <repo>/.venv-vl18-rocm).
.PARAMETER OutFile
  Optional JSON evidence output path.
#>
[CmdletBinding()]
param(
    [string] $VenvPath = "",
    [string] $OutFile = ""
)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $VenvPath) { $VenvPath = Join-Path $repoRoot ".venv-vl18-rocm" }
$python = Join-Path $VenvPath "Scripts\python.exe"
$failed = @()
function Check($condition, $message) {
    if ($condition) { Write-Host "OK:   $message" -ForegroundColor Green }
    else { Write-Host "FAIL: $message" -ForegroundColor Red; $script:failed += $message }
}
Check (Test-Path $python) "venv python present ($python)"
if (-not (Test-Path $python)) { Write-Host "VERIFY FAILED" -ForegroundColor Red; exit 1 }

$checkScript = Join-Path $PSScriptRoot "check_runtime.py"
$tmpOut = $null
if ($OutFile) {
    $tmpOut = [System.IO.Path]::GetFullPath($OutFile)
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $tmpOut) | Out-Null
    & $python $checkScript --out $tmpOut | Out-Null
} else {
    & $python $checkScript | Out-Null
}
Check ($LASTEXITCODE -eq 0) "check_runtime.py verdict PASS (torch ROCm + gfx1151 + bf16 GPU op + imports)"

$uvExe = $null
$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if ($uvCmd) { $uvExe = $uvCmd.Source }
if (-not $uvExe) {
    $known = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\uv.exe"
    if (Test-Path $known) { $uvExe = $known }
}
if ($uvExe) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $check = & $uvExe pip check --python $python 2>&1 | Out-String
        $uvExit = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    Check ($uvExit -eq 0) "uv pip check (dependency compatibility)"
} else {
    Write-Host "WARN: uv not found; skipping uv pip check" -ForegroundColor Yellow
}

foreach ($scope in @("Process", "User", "Machine")) {
    $name = "HSA_OVERRIDE_GFX_VERSION"
    $value = [Environment]::GetEnvironmentVariable($name, $scope)
    Check ([string]::IsNullOrEmpty($value)) "HSA_OVERRIDE_GFX_VERSION empty at $scope scope"
}

if ($failed.Count -gt 0) {
    Write-Host ""
    Write-Host "VERIFY FAILED ($($failed.Count) check(s)): $($failed -join '; ')" -ForegroundColor Red
    exit 1
}
Write-Host "VERIFY OK: GFX1151_PHYSICAL_ROCM runtime is available." -ForegroundColor Green
exit 0