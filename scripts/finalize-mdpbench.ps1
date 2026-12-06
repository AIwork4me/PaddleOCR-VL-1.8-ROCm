<#
.SYNOPSIS
  Evaluate completed MDPBench predictions with the official evaluator.
.DESCRIPTION
  Merges one or more prediction directories, builds the exact MDPBench GT
  subset for the pages that actually have predictions, runs the official
  MDPBench end-to-end evaluator (full = text/formula/table incl. CDM, or
  nocdm), and archives the results. Coverage is reported explicitly: a partial
  run is scored on the completed pages only and must be labelled as such.
  After evaluation it also computes the official page-level task scores
  (backend: benchmarks/mdpbench/tools/task_scores.py): the full population and,
  when the 174-page fixed-decoding list is available, the diagnostic
  pure-default 2,546-page subset (not the official population). The pooled
  metric_result values are recorded only as diagnostics.
.PARAMETER MdpbenchRoot
  Provisioned MDPBench root (default: sibling ../mdpbench).
.PARAMETER PredDirs
  One or more prediction directories with <image-stem>.md files.
.PARAMETER Mode
  full (default) or nocdm.

.PARAMETER FixedPageList
  Text file with the 174 fixed-decoding page names (one per line). When present,
  an additional pure-default 2,546-page task-score population is computed.
  Default: benchmarks/mdpbench/manifests/fixed-decoding-pages-174.txt.
#>
[CmdletBinding()]
param(
    [string] $MdpbenchRoot = "",
    [string[]] $PredDirs = @(),
    [string] $EvalRepo = "",
    [ValidateSet("full", "nocdm")] [string] $Mode = "full",
    [string] $RunName = "vl18_mdpbench_partial",
    [string] $EvidenceDir = "",
    [string] $FixedPageList = ""
)
$ErrorActionPreference = "Stop"

function Invoke-SimplePython {
    param([string] $Python, [string] $Script, [string[]] $Arguments)
    & $Python $Script @Arguments
    return $LASTEXITCODE
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$parent = Split-Path -Parent $repoRoot
if (-not $MdpbenchRoot) { $MdpbenchRoot = Join-Path $parent "mdpbench" }
if (-not $EvalRepo) { $EvalRepo = Join-Path $parent "omnidocbench-amd-windows" }
$MdpbenchRoot = [System.IO.Path]::GetFullPath($MdpbenchRoot)
$EvalRepo = [System.IO.Path]::GetFullPath($EvalRepo)
if ($PredDirs.Count -eq 0) {
    $PredDirs = @(Get-ChildItem (Join-Path $EvalRepo "predictions") -Directory -Filter "vl18_rocm_mdpbench_*" | Where-Object { $_.Name -notlike "*__evidence" } | Sort-Object Name | ForEach-Object { $_.FullName })
}
# Accept a single comma-separated string (PowerShell -File binds arrays as one string).
$PredDirs = @($PredDirs | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if (-not $EvidenceDir) { $EvidenceDir = Join-Path $EvalRepo "outputs\vl18\MDPBench" }
New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null
$work = Join-Path $MdpbenchRoot "logs\eval_ready\partial"
New-Item -ItemType Directory -Force -Path $work | Out-Null
$pyEval = Join-Path $MdpbenchRoot ".venv-mdpbench\Scripts\python.exe"
if (-not (Test-Path $pyEval)) { throw "MDPBench evaluation venv not found: $pyEval" }
$helper = Join-Path $repoRoot "benchmarks\mdpbench\tools\build_prediction_subset.py"

Write-Host "=== 1. merge predictions + build GT subset ===" -ForegroundColor Cyan
$helperArgs = @($helper, "--gt", (Join-Path $MdpbenchRoot "data\MDPBench_public.json"),
    "--pred-dirs") + $PredDirs + @("--out-pred-dir", (Join-Path $work "preds"),
    "--out-gt", (Join-Path $work "gt_subset.json"), "--out-stats", (Join-Path $work "subset.json"))
& $pyEval @helperArgs
if ($LASTEXITCODE -ne 0) { throw "subset builder failed" }
Copy-Item (Join-Path $work "subset.json") $EvidenceDir -Force
Copy-Item (Join-Path $work "gt_subset.json") $EvidenceDir -Force

Write-Host "=== 2. ensure CDM bridge (idempotent) ===" -ForegroundColor Cyan
& $pyEval (Join-Path $MdpbenchRoot "apply_cdm_patch.py")
if ($LASTEXITCODE -ne 0) { throw "apply_cdm_patch.py failed" }

Write-Host "=== 3. official MDPBench evaluation (mode=$Mode) ===" -ForegroundColor Cyan
$runEval = Join-Path $MdpbenchRoot "run_eval.ps1"
$log = Join-Path $EvidenceDir ("eval_" + $Mode + ".log")
& powershell -ExecutionPolicy Bypass -File $runEval -PredDir (Join-Path $work "preds") -GtPath (Join-Path $work "gt_subset.json") -Mode $Mode -RunName $RunName 2>&1 | Tee-Object -FilePath $log
$evalExit = $LASTEXITCODE

$runDir = Join-Path $MdpbenchRoot ("logs\eval_ready\runs\" + $RunName)
if (Test-Path $runDir) { Copy-Item -Recurse -Force $runDir (Join-Path $EvidenceDir $RunName) }
# --- page-level task scores (official MDPBench convention) -------------------
# metric_result.*.all.* is a pooled per-element average; the benchmark task
# score is the page-level mean.  Compute both the full mixed-decoding
# population and, when the 174-page fixed-decoding list is available, the
# diagnostic pure-default 2,546-page subset (not the official population).
$taskTool = Join-Path $repoRoot "benchmarks\mdpbench\tools\task_scores.py"
$taskFull = Join-Path $EvidenceDir "task_scores-full.json"
$taskDefault = Join-Path $EvidenceDir "task_scores-default2546.json"
$taskScores = [ordered]@{ full = $null; default2546 = $null; exit_full = $null; exit_default2546 = $null }
$resultInEvidence = Join-Path (Join-Path $EvidenceDir $RunName) "preds_result"
if ((Test-Path -LiteralPath $taskTool) -and (Test-Path -LiteralPath $resultInEvidence)) {
    $taskScores.exit_full = (Invoke-SimplePython $pyEval $taskTool @("--result-dir", $resultInEvidence, "--gt", (Join-Path $work "gt_subset.json"), "--out", $taskFull, "--label", "full"))
    if (Test-Path -LiteralPath $taskFull) { $taskScores.full = (Get-Content -Raw -Encoding UTF8 $taskFull | ConvertFrom-Json) }
    if (-not $FixedPageList) {
        $candidate = Join-Path $repoRoot "benchmarks\mdpbench\manifests\fixed-decoding-pages-174.txt"
        if (Test-Path -LiteralPath $candidate) { $FixedPageList = $candidate }
    }
    if ($FixedPageList -and (Test-Path -LiteralPath $FixedPageList)) {
        $taskScores.exit_default2546 = (Invoke-SimplePython $pyEval $taskTool @("--result-dir", $resultInEvidence, "--gt", (Join-Path $work "gt_subset.json"), "--exclude-page-list", $FixedPageList, "--out", $taskDefault, "--label", "default2546"))
        if (Test-Path -LiteralPath $taskDefault) { $taskScores.default2546 = (Get-Content -Raw -Encoding UTF8 $taskDefault | ConvertFrom-Json) }
    }
} else {
    Write-Host "WARNING: task-score tool or result dir missing; page-level table score not computed" -ForegroundColor Yellow
}

$summary = [ordered]@{
    schema = "vl18-mdpbench-partial-summary/1";
    finished_at = (Get-Date).ToString("o");
    mode = $Mode;
    run_name = $RunName;
    eval_exit_code = $evalExit;
    prediction_dirs = $PredDirs;
    subset_stats = (Get-Content -Raw -Encoding UTF8 (Join-Path $work "subset.json") | ConvertFrom-Json);
    evidence_dir = $EvidenceDir;
    task_scores = $taskScores
}
[System.IO.File]::WriteAllText((Join-Path $EvidenceDir "summary.json"), ($summary | ConvertTo-Json -Depth 30), (New-Object System.Text.UTF8Encoding($false)))
Write-Host ""
if ($evalExit -eq 0) { Write-Host "MDPBENCH EVALUATION DONE (partial coverage)" -ForegroundColor Green } else { Write-Host "MDPBENCH EVALUATION FAILED see $log" -ForegroundColor Red }
exit $evalExit