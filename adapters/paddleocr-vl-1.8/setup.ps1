<#
.SYNOPSIS
  Provision PaddleOCR-VL-1.8 model directories for the adapter (idempotent).
.DESCRIPTION
  Resolution order for the models root: -ModelsRoot, VL18_MODELS_ROOT env var,
  then <repo>\models\vl18. When the evaluation repo carries a locked
  locks\vl18\MODEL_LOCK.json, model archives are fetched/verified with
  01-models\fetch_models.py; otherwise the existing model directories are
  only checked. Machine-local path is written to .env.local (gitignored).
.PARAMETER ModelsRoot
  Directory that contains (or will receive) the three *_infer model folders.
.PARAMETER NoDownload
  Only verify existing directories; never download.
#>
[CmdletBinding()]
param(
    [string] $ModelsRoot = "",
    [switch] $NoDownload
)
$ErrorActionPreference = "Stop"
$adapterDir = $PSScriptRoot
$repoRoot = Split-Path -Parent (Split-Path -Parent $adapterDir)

if (-not $ModelsRoot) {
    if ($env:VL18_MODELS_ROOT) { $ModelsRoot = $env:VL18_MODELS_ROOT }
    else { $ModelsRoot = Join-Path $repoRoot "models\vl18" }
}
$ModelsRoot = [System.IO.Path]::GetFullPath($ModelsRoot)
Write-Host "Models root: $ModelsRoot"

$required = @(
    @{ Dir = "PaddleOCR-VL-1.8_infer"; Files = @("config.json", "model.safetensors", "modeling_paddleocr_vl.py", "processor_config.json") },
    @{ Dir = "PP-DocLayoutV4_infer"; Files = @("inference.json", "inference.pdiparams") },
    @{ Dir = "PaddleOCR-VL-1.8-doc-postprocess-models"; Files = @("bundle.json") }
)

$missing = @()
foreach ($m in $required) {
    $dir = Join-Path $ModelsRoot $m.Dir
    if (-not (Test-Path $dir)) { $missing += $dir; continue }
    foreach ($f in $m.Files) {
        if (-not (Test-Path (Join-Path $dir $f))) { $missing += (Join-Path $dir $f) }
    }
}

$lock = Join-Path $repoRoot "locks\vl18\MODEL_LOCK.json"
$fetch = Join-Path $adapterDir "01-models\fetch_models.py"
if ($missing.Count -gt 0) {
    if ($NoDownload) { throw "Models missing (NoDownload): $($missing -join ', ')" }
    if (-not (Test-Path $lock)) { throw "Models missing and no MODEL_LOCK.json at $lock: $($missing -join ', ')" }
    Write-Host "Fetching/verifying model archives from MODEL_LOCK.json ..."
    $py = Join-Path $repoRoot ".venv-vl18-rocm\Scripts\python.exe"
    if (-not (Test-Path $py)) { $py = "python" }
    & $py $fetch --lock $lock --root $ModelsRoot
    if ($LASTEXITCODE -ne 0) { throw "fetch_models.py failed with exit code $LASTEXITCODE" }
}

foreach ($m in $required) {
    $dir = Join-Path $ModelsRoot $m.Dir
    if (-not (Test-Path $dir)) { throw "Required model directory still missing: $dir" }
}

$envFile = Join-Path $adapterDir ".env.local"
$lines = @()
if (Test-Path $envFile) { $lines = @(Get-Content -Encoding UTF8 $envFile | Where-Object { $_ -notmatch '^VL18_MODELS_ROOT=' }) }
$lines += "VL18_MODELS_ROOT=$($ModelsRoot.Replace('\', '/'))"
Set-Content -LiteralPath $envFile -Value $lines -Encoding UTF8
Write-Host "OK: models verified; wrote $envFile" -ForegroundColor Green