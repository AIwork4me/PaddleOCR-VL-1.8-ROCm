<#
.SYNOPSIS
  Score and verify a finished PaddleOCR-VL-1.8 OmniDocBench v1.6 full run.
.DESCRIPTION
  End-to-end post-processing after a full 1,651-page prediction run:
  Windows-native CDM PATH setup, official four-metric scoring, scoring verify,
  prediction-set validation, strict prediction-set gate, prediction-tree hash
  and metric-result archival. Idempotent and safe to re-run; every step's exit
  code and log are kept under the evidence directory.
.PARAMETER EvalRepo
  Path to the omnidocbench-amd-windows checkout (default: sibling directory).
.PARAMETER PredictionDir
  Prediction directory (default: <EvalRepo>\predictions\vl18_rocm_full_1651).
#>
[CmdletBinding()]
param(
    [string] $EvalRepo = "",
    [string] $PredictionDir = "",
    [string] $Config = "v16-cdm-vl18-full-1651.yaml",
    [string] $SaveName = "vl18_rocm_full_1651_quick_match",
    [string] $EvidenceDir = "",
    [double] $MinCoverage = 0.998,
    [int] $MaxFailedPages = 4,
    [string[]] $AllowedFailedPageStems = @()
)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $EvalRepo) { $EvalRepo = Join-Path (Split-Path -Parent $repoRoot) "omnidocbench-amd-windows" }
$EvalRepo = [System.IO.Path]::GetFullPath($EvalRepo)
if (-not (Test-Path (Join-Path $EvalRepo "eval-infra\01-omnidocbench\data\images"))) { throw "Eval repo not found/incomplete: $EvalRepo" }
if (-not $PredictionDir) { $PredictionDir = Join-Path $EvalRepo "predictions\vl18_rocm_full_1651" }
$PredictionDir = [System.IO.Path]::GetFullPath($PredictionDir)
if (-not $EvidenceDir) { $EvidenceDir = Join-Path $EvalRepo "outputs\vl18\VL09" }
$EvidenceDir = [System.IO.Path]::GetFullPath($EvidenceDir)
New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null

$python = Join-Path $EvalRepo ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "evaluation venv not found: $python" }
$env:PYTHONUTF8 = "1"

# --- Windows native CDM toolchain on PATH (session only) --------------------
$texlive = Join-Path $env:USERPROFILE "texlive\2026\bin\windows"
$magick = Join-Path (Split-Path -Parent $repoRoot) "cdm-tools\imagemagick"
if (Test-Path (Join-Path $texlive "pdflatex.exe")) { $env:PATH = "$texlive;$env:PATH" } else { Write-Host "WARN: TeX Live bin not found at $texlive" -ForegroundColor Yellow }
if (Test-Path (Join-Path $magick "magick.exe")) { $env:PATH = "$magick;$env:PATH" } else { Write-Host "WARN: ImageMagick not found at $magick" -ForegroundColor Yellow }

$results = [ordered]@{}
function Invoke-Step([string] $name, [string] $workdir, [scriptblock] $block) {
    Write-Host ""
    Write-Host "=== $name ===" -ForegroundColor Cyan
    $log = Join-Path $EvidenceDir ($name + ".log")
    $code = 1
    try {
        Push-Location $workdir
        try {
            & $block 2>&1 | Tee-Object -FilePath $log | ForEach-Object { Write-Host $_ }
            $code = $LASTEXITCODE
        } finally { Pop-Location }
    } catch {
        Write-Host ("ERROR: " + $_.Exception.Message) -ForegroundColor Red
        Add-Content -LiteralPath $log -Value ($_.Exception.Message) -Encoding UTF8
        $code = 1
    }
    $script:results[$name] = $code
    Write-Host ("exit=" + $code) -ForegroundColor $(if ($code -eq 0) { "Green" } else { "Red" })
}

$manifest = Join-Path $EvalRepo "eval-infra\01-omnidocbench\data\OmniDocBench.json"
$images = Join-Path $EvalRepo "eval-infra\01-omnidocbench\data\images"

Invoke-Step -name "01-hash-prediction-tree" -workdir $EvalRepo -block {
    & $python "scripts\hash_prediction_tree.py" --manifest $manifest --pred-dir $PredictionDir --out (Join-Path $EvidenceDir "prediction-tree.json")
}
Invoke-Step -name "02-validate-predictions" -workdir $EvalRepo -block {
    & $python "scripts\validate_predictions.py" --manifest $manifest --pred-dir $PredictionDir --min-coverage $MinCoverage
}
Invoke-Step -name "03-score-cdm" -workdir $EvalRepo -block {
    & powershell -ExecutionPolicy Bypass -File "eval-infra\03-scoring\score.ps1" -Config $Config -PredictionDir $PredictionDir
}
Invoke-Step -name "04-verify-scoring" -workdir $EvalRepo -block {
    & powershell -ExecutionPolicy Bypass -File "eval-infra\03-scoring\verify.ps1" -WindowsOnly -RequireCdm -SaveName $SaveName
}
Invoke-Step -name "05-verify-prediction-set" -workdir $EvalRepo -block {
    $verifyArgs = @("scripts\verify_prediction_set.py", "--manifest", $manifest, "--pred-dir", $PredictionDir, "--expected-pages", "1651", "--min-coverage", "$MinCoverage", "--max-failed-pages", "$MaxFailedPages", "--require-selected", "--prediction-tree-json", (Join-Path $EvidenceDir "prediction-tree.json"), "--summary-out", (Join-Path $EvidenceDir "prediction-summary.json"))
    if ($AllowedFailedPageStems.Count -gt 0) { $verifyArgs += @("--allowed-failed-page-stems", ($AllowedFailedPageStems -join ",")) }
    & $python @verifyArgs
}

# --- archive scorer outputs -------------------------------------------------
$resultDir = Join-Path $EvalRepo "eval-infra\01-omnidocbench\OmniDocBench\result"
foreach ($pattern in @("$($SaveName)_metric_result.json", "$($SaveName)_run_summary.json", "$($SaveName)_stage_execution.json", "$($SaveName)_runtime_environment.json")) {
    $src = Join-Path $resultDir $pattern
    if (Test-Path $src) { Copy-Item $src (Join-Path $EvidenceDir $pattern) -Force }
}
$status = [ordered]@{
    schema_version = 1
    finished_at = (Get-Date).ToString("o")
    prediction_dir = $PredictionDir
    config = $Config
    save_name = $SaveName
    steps = $results
    formal_gates = @("01-hash-prediction-tree", "03-score-cdm", "04-verify-scoring", "05-verify-prediction-set")
    all_pass = -not ($results.GetEnumerator() | Where-Object { $_.Key -in @("01-hash-prediction-tree", "03-score-cdm", "04-verify-scoring", "05-verify-prediction-set") -and $_.Value -ne 0 })
    validate_step_exit = $results["02-validate-predictions"]
}
Set-Content -LiteralPath (Join-Path $EvidenceDir "finalize-status.json") -Value ($status | ConvertTo-Json -Depth 5) -Encoding UTF8
Write-Host ""
if ($status.all_pass) { Write-Host "FULL-RUN FINALIZE: PASS (all gates exit 0)" -ForegroundColor Green; exit 0 }
Write-Host "FULL-RUN FINALIZE: FAILED - see evidence logs under $EvidenceDir" -ForegroundColor Red
exit 1