<#
.SYNOPSIS
  Recompute MDPBench official page-level task scores from an existing result
  directory (no inference, no re-scoring).

.DESCRIPTION
  The official MDPBench task score is the page-level mean (tools/calculate_scores.py
  and the leaderboard metadata), NOT the pooled metric_result.*.all.* value.
  This script recomputes both from an existing evaluator result directory:

    * full 2,720-page mixed-decoding population;
    * pure-default 2,546-page population (exclude the documented 174-page
      fixed-decoding subset) as a diagnostic; this is not the official full-set
      comparison.

  It then runs verify_metric_convention.py and writes the evidence bundle.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\recompute-mdpbench-task-scores.ps1
#>
[CmdletBinding()]
param(
    [string] $RunDir = "",
    [string] $GtPath = "",
    [string] $FixedPageList = "",
    [string] $OutDir = ""
)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$parent = Split-Path -Parent $repoRoot
if (-not $RunDir) {
    $candidate = Get-ChildItem (Join-Path $parent "omnidocbench-amd-windows\outputs\vl18\MDPBench") -Directory -Filter "vl18_mdpbench_full*" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $candidate) { throw "no MDPBench full run directory found; pass -RunDir" }
    $RunDir = $candidate.FullName
}
if (-not $GtPath) { $GtPath = Join-Path $parent "mdpbench\data\MDPBench_public.json" }
if (-not $FixedPageList) { $FixedPageList = Join-Path $repoRoot "benchmarks\mdpbench\manifests\fixed-decoding-pages-174.txt" }
if (-not $OutDir) { $OutDir = Join-Path $repoRoot "evidence\mdpbench-full2720-fixed174" }
$RunDir = [System.IO.Path]::GetFullPath($RunDir)
$resultDir = Join-Path $RunDir "preds_result"
if (-not (Test-Path -LiteralPath $resultDir)) { throw "result directory not found: $resultDir" }
if (-not (Test-Path -LiteralPath $GtPath)) { throw "GT not found: $GtPath" }
if (-not (Test-Path -LiteralPath $FixedPageList)) { throw "fixed-page list not found: $FixedPageList" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$py = Join-Path $parent "mdpbench\.venv-mdpbench\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $py)) { throw "MDPBench venv python not found: $py" }
$tool = Join-Path $repoRoot "benchmarks\mdpbench\tools\task_scores.py"
$verify = Join-Path $repoRoot "benchmarks\mdpbench\tools\verify_metric_convention.py"
$env:PYTHONIOENCODING = "utf-8"

$fullPath = Join-Path $OutDir "task_scores-full2720.json"
$defaultPath = Join-Path $OutDir "task_scores-default2546.json"
$combinedPath = Join-Path $OutDir "task_scores.json"

Write-Host "=== 1. full 2,720-page page-level task scores ===" -ForegroundColor Cyan
& $py $tool --result-dir $resultDir --gt $GtPath --out $fullPath --label "full_2720"
if ($LASTEXITCODE -ne 0) { throw "task_scores.py (full) failed" }

Write-Host "=== 2. pure-default 2,546-page page-level task scores ===" -ForegroundColor Cyan
& $py $tool --result-dir $resultDir --gt $GtPath --exclude-page-list $FixedPageList --out $defaultPath --label "default_2546"
if ($LASTEXITCODE -ne 0) { throw "task_scores.py (default) failed" }

Write-Host "=== 3. combine populations ===" -ForegroundColor Cyan
$full = Get-Content -Raw -Encoding UTF8 $fullPath | ConvertFrom-Json
$default = Get-Content -Raw -Encoding UTF8 $defaultPath | ConvertFrom-Json
$combined = [ordered]@{
    schema = "mdpbench-task-scores/1"
    generated_at = (Get-Date).ToString("o")
    run_dir = $RunDir
    gt = $GtPath
    fixed_decoding_page_list = $FixedPageList
    convention = $full.convention
    populations = [ordered]@{
        full_2720 = $full
        default_2546 = $default
    }
}
$json = $combined | ConvertTo-Json -Depth 30
[System.IO.File]::WriteAllText($combinedPath, $json + [Environment]::NewLine, (New-Object System.Text.UTF8Encoding($false)))
Write-Host ("wrote " + $combinedPath)

Write-Host "=== 4. verify metric convention ===" -ForegroundColor Cyan
& $py $verify --full $fullPath --default $defaultPath --out (Join-Path $OutDir "metric_convention_verification.json")
if ($LASTEXITCODE -ne 0) { throw "metric-convention verification failed" }

Write-Host ""
Write-Host "MDPBENCH TASK SCORES DONE" -ForegroundColor Green
Write-Host ("  full 2,720 page-level table TEDS : " + [string]$full.official_page_level.table_teds)
Write-Host ("  default 2,546 page-level table TEDS: " + [string]$default.official_page_level.table_teds)
Write-Host ("  evidence: " + $OutDir)