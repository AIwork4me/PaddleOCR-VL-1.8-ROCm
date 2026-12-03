<#
.SYNOPSIS
  Collect Windows/AMD GPU hardware + runtime evidence as JSON (read-only).
.DESCRIPTION
  Captures host/OS/CPU/memory/GPU/driver/disk identity, HSA/HIP environment at
  Process/User/Machine scope, DXGI adapter identity (LUID/memory) via
  scripts/dxgi-adapters.py, and the ROCm runtime report via
  scripts/check_runtime.py when the venv exists.
.PARAMETER OutFile
  Output JSON (default: <repo>/tmp/hardware-evidence.json).
#>
[CmdletBinding()]
param(
    [string] $OutFile = "",
    [string] $VenvPath = ""
)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $OutFile) { $OutFile = Join-Path $repoRoot "tmp\hardware-evidence.json" }
if (-not $VenvPath) { $VenvPath = Join-Path $repoRoot ".venv-vl18-rocm" }
$OutFile = [System.IO.Path]::GetFullPath($OutFile)
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutFile) | Out-Null

$evidence = [ordered]@{
    schema_version = 1
    collected_at = (Get-Date).ToString("o")
    host = [ordered]@{
        computer = (Get-CimInstance Win32_ComputerSystem | Select-Object -First 1 Manufacturer, Model, TotalPhysicalMemory)
        bios = (Get-CimInstance Win32_BIOS | Select-Object -First 1 Manufacturer, SMBIOSBIOSVersion, ReleaseDate)
    }
    os = (Get-CimInstance Win32_OperatingSystem | Select-Object -First 1 Caption, Version, BuildNumber, OSArchitecture)
    cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1 Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed)
    memory_modules = @(Get-CimInstance Win32_PhysicalMemory | Select-Object BankLabel, Capacity, Speed, Manufacturer, PartNumber)
    gpu = @(Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion, DriverDate, AdapterRAM, VideoProcessor, DeviceID, Status)
    disks = @(Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | Select-Object DeviceID, FileSystem, Size, FreeSpace)
    environment = [ordered]@{}
    dxgi = $null
    runtime = $null
}

foreach ($scope in @("Process", "User", "Machine")) {
    $evidence.environment[$scope] = [ordered]@{}
    foreach ($name in @("HSA_OVERRIDE_GFX_VERSION", "HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES",
                        "CUDA_VISIBLE_DEVICES", "HIP_PATH", "ROCM_PATH", "HIP_PLATFORM",
                        "TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL")) {
        $evidence.environment[$scope][$name] = [Environment]::GetEnvironmentVariable($name, $scope)
    }
}

$python = Join-Path $VenvPath "Scripts\python.exe"
if (Test-Path $python) {
    $dxgi = Join-Path $PSScriptRoot "dxgi-adapters.py"
    if (Test-Path $dxgi) {
        try { $evidence.dxgi = (& $python $dxgi | Out-String | ConvertFrom-Json) }
        catch { $evidence.dxgi = @{ error = $_.Exception.Message } }
    }
    $runtime = Join-Path $PSScriptRoot "check_runtime.py"
    if (Test-Path $runtime) {
        $tmp = Join-Path $env:TEMP "vl18-runtime-$PID.json"
        try {
            & $python $runtime --out $tmp --skip-ops | Out-Null
            $evidence.runtime = (Get-Content -Raw -Encoding UTF8 $tmp | ConvertFrom-Json)
        } catch { $evidence.runtime = @{ error = $_.Exception.Message } }
        finally { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
    }
} else {
    $evidence.runtime = @{ error = "venv python not found: $python" }
}

$json = $evidence | ConvertTo-Json -Depth 10
Set-Content -LiteralPath $OutFile -Value $json -Encoding UTF8
Write-Host "Hardware evidence written: $OutFile" -ForegroundColor Green