<#
.SYNOPSIS
  Verify the PaddleOCR-VL-1.8 adapter prerequisites (read-only). Exit 0 = PASS.
.PARAMETER RunProbe
  Also run a one-page GPU_HYBRID pipeline probe (slow: model load + one page).
#>
[CmdletBinding()]
param(
    [string] $ModelsRoot = "",
    [string] $SampleImage = "",
    [switch] $RunProbe
)
$ErrorActionPreference = "Stop"
$adapterDir = $PSScriptRoot
$repoRoot = Split-Path -Parent (Split-Path -Parent $adapterDir)
$failed = @()
function Check($condition, $message) {
    if ($condition) { Write-Host "OK:   $message" -ForegroundColor Green }
    else { Write-Host "FAIL: $message" -ForegroundColor Red; $script:failed += $message }
}

$envFile = Join-Path $adapterDir ".env.local"
if (-not $ModelsRoot -and (Test-Path $envFile)) {
    $line = Get-Content -Encoding UTF8 $envFile | Where-Object { $_ -match '^VL18_MODELS_ROOT=' } | Select-Object -First 1
    if ($line) { $ModelsRoot = ($line -split '=', 2)[1] }
}
if (-not $ModelsRoot -and $env:VL18_MODELS_ROOT) { $ModelsRoot = $env:VL18_MODELS_ROOT }
Check ([bool]$ModelsRoot) "models root resolved ($ModelsRoot)"

if ($ModelsRoot) {
    Check (Test-Path (Join-Path $ModelsRoot "PaddleOCR-VL-1.8_infer\model.safetensors")) "PaddleOCR-VL-1.8_infer weights present"
    Check (Test-Path (Join-Path $ModelsRoot "PP-DocLayoutV4_infer\inference.pdiparams")) "PP-DocLayoutV4_infer weights present"
    Check (Test-Path (Join-Path $ModelsRoot "PaddleOCR-VL-1.8-doc-postprocess-models\bundle.json")) "doc postprocess bundle present"
}

$py = Join-Path $repoRoot ".venv-vl18-rocm\Scripts\python.exe"
Check (Test-Path $py) "ROCm venv python present ($py)"
if (Test-Path $py) {
    $savedEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $imports = & $py -c "import torch, transformers, paddle, paddlex, paddleocr; print(torch.__version__); print(getattr(torch.version,'hip',None)); print(transformers.__version__); print(paddlex.__version__); print(paddleocr.__version__)" 2>&1
    $importsCode = $LASTEXITCODE
    $ErrorActionPreference = $savedEap
    $importsText = ($imports | Out-String)
    Check ($importsCode -eq 0) "core imports (torch/transformers/paddle/paddlex/paddleocr)"
    Check ($importsText -match '\+rocm') "torch is a ROCm build"
    Check ($importsText -match '5\.21\.1') "transformers 5.21.1"
}

Check (Test-Path (Join-Path $adapterDir "configs\PaddleOCR-VL-1.8.gpu_hybrid.yaml")) "GPU_HYBRID pipeline config present"
Check (Test-Path (Join-Path $adapterDir "backend_proof.py")) "backend_proof.py present"

if ($RunProbe) {
    if (-not $SampleImage) { throw "RunProbe requires -SampleImage" }
    $out = Join-Path $repoRoot "tmp\verify-probe"
    New-Item -ItemType Directory -Force -Path (Split-Path $out) | Out-Null
    $probeImage = Join-Path (Split-Path $out) "probe-input.png"
    Copy-Item $SampleImage $probeImage -Force
    $savedEap2 = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $py (Join-Path $adapterDir "pipeline_probe.py") --template PaddleOCR-VL-1.8.gpu_hybrid.yaml --models-root ($ModelsRoot.Replace('\', '/')) --inputs $probeImage --out $out --mode GPU_HYBRID 2>&1 | Out-Host
    $probeCode = $LASTEXITCODE
    $ErrorActionPreference = $savedEap2
    Check ($probeCode -eq 0) "GPU_HYBRID one-page probe"
}

if ($failed.Count -gt 0) {
    Write-Host ""
    Write-Host "VERIFY FAILED ($($failed.Count) check(s)): $($failed -join '; ')" -ForegroundColor Red
    exit 1
}
Write-Host "VERIFY OK: PaddleOCR-VL-1.8 adapter prerequisites are satisfiable." -ForegroundColor Green
exit 0