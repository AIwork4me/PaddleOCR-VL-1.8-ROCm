<#
.SYNOPSIS
  Run PaddleOCR-VL-1.8 inference over the MDPBench public split (2,720 pages).
.DESCRIPTION
  Wraps scripts/run-adapter-with-watchdog.ps1 with the MDPBench image directory:
  generates the fixed page list from MDPBench_public.json, then runs the same
  GPU_HYBRID adapter used for OmniDocBench and merges attempts. This is a
  separate multi-hour run (2,720 photographed/digital pages); do not run it
  concurrently with the OmniDocBench full run on the same GPU.
.PARAMETER MdpbenchRoot
  Provisioned MDPBench root (default: sibling of the repo, ../mdpbench).
.PARAMETER EvalRepo
  omnidocbench-amd-windows checkout whose .venv-vl18-rocm runs the adapter.
#>
[CmdletBinding()]
param(
    [string] $MdpbenchRoot = "",
    [string] $EvalRepo = "",
    [string] $ModelsRoot = "C:/Users/AMD/Desktop/paddleocr/vl18-models",
    [string] $VenvPython = "",
    [string] $OutDir = "",
    [string] $PageList = "",
    [double] $StallMinutes = 20,
    [int] $MaxStallEvents = 120
)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$parent = Split-Path -Parent $repoRoot
if (-not $MdpbenchRoot) { $MdpbenchRoot = Join-Path $parent "mdpbench" }
if (-not $EvalRepo) { $EvalRepo = Join-Path $parent "omnidocbench-amd-windows" }
$MdpbenchRoot = [System.IO.Path]::GetFullPath($MdpbenchRoot)
$EvalRepo = [System.IO.Path]::GetFullPath($EvalRepo)
if (-not $VenvPython) { $VenvPython = Join-Path $EvalRepo ".venv-vl18-rocm\Scripts\python.exe" }
if (-not $OutDir) { $OutDir = Join-Path $EvalRepo "predictions\vl18_rocm_mdpbench_2720" }
if (-not $PageList) { $PageList = Join-Path $MdpbenchRoot "manifests\mdpbench-pages.txt" }

$gt = Join-Path $MdpbenchRoot "data\MDPBench_public.json"
$imgDir = Join-Path $MdpbenchRoot "data\MDPBench_img_public"
if (-not (Test-Path $gt)) { throw "MDPBench GT not found: $gt (run mdpbench/provision.py first)" }
if (-not (Test-Path $imgDir)) { throw "MDPBench images not found: $imgDir" }
$imageCount = @(Get-ChildItem $imgDir -File).Count
if ($imageCount -ne 2720) { Write-Host "WARN: image count $imageCount != 2720" -ForegroundColor Yellow }

if (-not (Test-Path $PageList)) {
    Write-Host "Generating page list from $gt"
    $py = $VenvPython
    $code = @"
import json
from pathlib import Path
data = json.loads(Path(r'$gt').read_text(encoding='utf-8'))
names = [Path(p['page_info']['image_path']).name for p in data]
out = Path(r'$PageList')
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text('\n'.join(names) + '\n', encoding='utf-8')
print('pages', len(names), 'unique', len(set(names)))
"@
    $tmp = Join-Path $env:TEMP "mdpbench-pages-$PID.py"
    Set-Content -LiteralPath $tmp -Value $code -Encoding UTF8
    try { & $py $tmp } finally { Remove-Item $tmp -Force -ErrorAction SilentlyContinue }
    if ($LASTEXITCODE -ne 0) { throw "page list generation failed" }
}

Write-Host "MDPBench root : $MdpbenchRoot"
Write-Host "Images        : $imgDir ($imageCount files)"
Write-Host "Page list     : $PageList ($(@(Get-Content $PageList).Count) lines)"
Write-Host "Output        : $OutDir"
Write-Host "This run is expected to take many hours (2,720 content-heavy pages)." -ForegroundColor Yellow

$watchdog = Join-Path $repoRoot "scripts\run-adapter-with-watchdog.ps1"
& powershell -ExecutionPolicy Bypass -File $watchdog -ImgDir $imgDir -PageList $PageList -OutDir $OutDir `
    -ModelsRoot $ModelsRoot -VenvPython $VenvPython -StallMinutes $StallMinutes -MaxStallEvents $MaxStallEvents
exit $LASTEXITCODE