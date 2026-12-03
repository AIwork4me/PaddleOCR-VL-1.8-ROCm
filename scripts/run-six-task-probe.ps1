<#
.SYNOPSIS
  Run the six PaddleOCR-VL-1.8 region tasks on a sample image (VL04 evidence).
.DESCRIPTION
  Uses the official Transformers engine on the ROCm GPU (like the adapter) and
  records per-task text, token counts, latency and device placement for OCR,
  table, formula, chart, spotting and seal prompts.
.PARAMETER Image
  Sample page image (default: vl18-samples/paddleocr_vl_demo.png if present).
#>
[CmdletBinding()]
param(
    [string] $Image = "",
    [string] $ModelDir = "C:/Users/AMD/Desktop/paddleocr/vl18-models/PaddleOCR-VL-1.8_infer",
    [string] $VenvPython = "",
    [string] $OutFile = ""
)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$parent = Split-Path -Parent $repoRoot
if (-not $VenvPython) { $VenvPython = Join-Path $parent "omnidocbench-amd-windows\.venv-vl18-rocm\Scripts\python.exe" }
if (-not $Image) {
    $candidate = Join-Path $parent "omnidocbench-amd-windows\samples\paddleocr_vl_demo.png"
    $candidate2 = Join-Path $parent "vl18-samples\paddleocr_vl_demo.png"
    if (Test-Path $candidate) { $Image = $candidate } elseif (Test-Path $candidate2) { $Image = $candidate2 } else { throw "sample image not found; pass -Image" }
}
if (-not $OutFile) { $OutFile = Join-Path $repoRoot "tmp\six-task-probe.json" }
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutFile) | Out-Null
$probe = Join-Path $repoRoot "adapters\paddleocr-vl-1.8\02-runtime\vlm_probe.py"
& $VenvPython $probe --model-dir $ModelDir --images $Image --device cuda:0 --dtype bfloat16 --attn sdpa `
    --tasks ocr table formula chart spotting seal --max-new-tokens 512 --out $OutFile
if ($LASTEXITCODE -ne 0) { throw "six-task probe failed with exit code $LASTEXITCODE" }
Write-Host "Six-task probe evidence: $OutFile" -ForegroundColor Green
exit 0