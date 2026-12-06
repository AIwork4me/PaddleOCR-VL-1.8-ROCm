<#
.SYNOPSIS
    Run the official MDPBench end-to-end evaluation on a prediction directory.

.DESCRIPTION
    Wraps the official MDPBench evaluator (MultimodalOCR @ 5770b5c9):
        code/MultimodalOCR-5770b5c/MDPBench/pdf_validation.py
        code/MultimodalOCR-5770b5c/MDPBench/tools/calculate_scores.py
    using the dedicated Python 3.11 venv .venv-mdpbench (no shared venv needed).

    Modes:
      nocdm : Edit_dist (text / formula / reading order) + TEDS. Fast, no TeX.
      cdm   : formula CDM only (for CDM validation runs).
      full  : the official four-metric configuration including formula CDM.

    For cdm/full the Windows-native CDM bridge must be installed once:
        .venv-mdpbench\Scripts\python.exe apply_cdm_patch.py

    Predictions: one Markdown file per page, named exactly like the GT image
    stem (e.g. ar_newspaper_21.md for ar_newspaper_21.JPEG).  The official code
    names the result folder <prediction-dir-basename>_result and
    tools/calculate_scores.py depends on that name, so it is preserved here.

.PARAMETER PredDir
    Directory containing <image-stem>.md / .mmd predictions (required).

.PARAMETER Mode
    nocdm (default), cdm, or full.

.PARAMETER GtPath
    Ground-truth JSON. Default: data/MDPBench_public.json (2720 pages).

.PARAMETER RunName
    Output folder name under logs/eval_ready/runs. Default: timestamp + mode.

.PARAMETER OutRoot
    Root for run folders. Default: logs/eval_ready/runs.

.PARAMETER CdmWorkers
    CDM worker processes (Windows uses spawn); default 8.

.PARAMETER RequireFullCoverage
    Fail when the number of predictions is lower than the GT page count.

.PARAMETER KeepResultInCodeTree
    Keep MDPBench/result/<save_name> (default: copied out then removed).

.PARAMETER TexliveRoot
    TeX Live root for CDM; default C:\Users\AMD\texlive\2026.

.PARAMETER MagickDir
    ImageMagick 7 directory for CDM; default C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick.

.PARAMETER ExcludePageList
    Optional text file of page names/stems to exclude from the page-level task
    score population (use the 174-page fixed-decoding list for a diagnostic
    pure-default 2,546-page table score; this is not the official population).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File run_eval.ps1 -PredDir predictions\vl18 -Mode full

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File run_eval.ps1 -PredDir logs\eval_ready\nocdm\preds -GtPath logs\eval_ready\nocdm\gt_mini.json -Mode nocdm
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$PredDir,
    [ValidateSet('nocdm', 'cdm', 'full')][string]$Mode = 'nocdm',
    [string]$GtPath = '',
    [string]$RunName = '',
    [string]$OutRoot = '',
    [int]$CdmWorkers = 8,
    [switch]$RequireFullCoverage,
    [switch]$KeepResultInCodeTree,
    [string]$TexliveRoot = 'C:\Users\AMD\texlive\2026',
    [string]$MagickDir = 'C:\Users\AMD\Desktop\paddleocr\cdm-tools\imagemagick',
    [string]$ExcludePageList = ''
)

$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Py = Join-Path $Root '.venv-mdpbench\Scripts\python.exe'
$MdpBench = Join-Path $Root 'code\MultimodalOCR-5770b5c\MDPBench'
$Nl = [Environment]::NewLine

function Write-Step([string]$Message) {
    Write-Host ('[run_eval] ' + $Message)
}

function Stop-WithError([string]$Message) {
    Write-Host ('[run_eval] ERROR: ' + $Message) -ForegroundColor Red
    exit 1
}

function Resolve-InputPath([string]$Path) {
    if ([System.IO.Path]::IsPathRooted($Path)) { return $Path }
    return (Join-Path $Root $Path)
}

function To-YamlPath([string]$Path) {
    return $Path.Replace('\', '/')
}

function Read-Utf8([string]$Path) {
    return [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
}

function Write-Utf8NoBom([string]$Path, [string]$Text) {
    $enc = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $Text, $enc)
}

function Invoke-PythonLogged([string]$WorkingDirectory, [string[]]$Arguments, [string]$LogPath) {
    # Run python with raw stdout/stderr redirection (no PowerShell encoding of
    # native output) and merge both streams into one UTF-8 log file.
    $stdoutPath = $LogPath + '.stdout.tmp'
    $stderrPath = $LogPath + '.stderr.tmp'
    $quoted = @()
    foreach ($argument in $Arguments) {
        if ($argument -match '\s') { $quoted += ('"' + $argument + '"') } else { $quoted += $argument }
    }
    $argumentLine = ($quoted -join ' ')
    $process = Start-Process -FilePath $Py -ArgumentList $argumentLine -WorkingDirectory $WorkingDirectory -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -NoNewWindow -Wait -PassThru
    $stdoutBytes = [System.IO.File]::ReadAllBytes($stdoutPath)
    $stderrBytes = [System.IO.File]::ReadAllBytes($stderrPath)
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    $stream = [System.IO.File]::Create($LogPath)
    try {
        $stream.Write($stdoutBytes, 0, $stdoutBytes.Length)
        if ($stderrBytes.Length -gt 0) {
            $separator = $utf8.GetBytes(($Nl + '--- stderr ---' + $Nl))
            $stream.Write($separator, 0, $separator.Length)
            $stream.Write($stderrBytes, 0, $stderrBytes.Length)
        }
    } finally {
        $stream.Close()
    }
    Remove-Item -LiteralPath $stdoutPath, $stderrPath -Force
    return $process.ExitCode
}

function Get-Overall([string]$Text, [string]$Label) {
    $pattern = '\[Overall\][\s\S]*?\n[\s]*' + [regex]::Escape($Label) + '[\s]*:[\s]*([^\r\n]+)'
    $match = [regex]::Match($Text, $pattern)
    if ($match.Success) { return $match.Groups[1].Value.Trim() }
    return $null
}

# --- preflight ---------------------------------------------------------------
if (-not (Test-Path -LiteralPath $Py)) {
    Stop-WithError ('dedicated venv missing: ' + $Py + ' (see README_EVAL.md section 1)')
}
if (-not (Test-Path -LiteralPath $MdpBench)) {
    Stop-WithError ('MDPBench vendored code missing: ' + $MdpBench + ' (run: python provision.py code)')
}

$PredDir = Resolve-InputPath $PredDir
if (-not (Test-Path -LiteralPath $PredDir -PathType Container)) {
    Stop-WithError ('prediction directory not found: ' + $PredDir)
}

if (-not $GtPath) { $GtPath = Join-Path $Root 'data\MDPBench_public.json' }
$GtPath = Resolve-InputPath $GtPath
if (-not (Test-Path -LiteralPath $GtPath -PathType Leaf)) {
    Stop-WithError ('ground-truth JSON not found: ' + $GtPath)
}

$predFiles = @(Get-ChildItem -LiteralPath $PredDir -File | Where-Object { $_.Extension -eq '.md' -or $_.Extension -eq '.mmd' })
if ($predFiles.Count -eq 0) {
    Stop-WithError ('no .md/.mmd predictions in ' + $PredDir)
}

$gtCount = [int](& $Py -c "import json,sys; sys.stdout.write(str(len(json.load(open(sys.argv[1], encoding='utf-8')))))" $GtPath | Select-Object -First 1)
if ($gtCount -le 0) { Stop-WithError ('ground-truth JSON has no pages: ' + $GtPath) }
$coverage = [math]::Round(100.0 * $predFiles.Count / $gtCount, 2)
Write-Step ('mode=' + $Mode + ' predictions=' + $predFiles.Count + ' gt_pages=' + $gtCount + ' coverage=' + $coverage + '%')
if ($RequireFullCoverage -and $predFiles.Count -lt $gtCount) {
    Stop-WithError ('coverage ' + $predFiles.Count + '/' + $gtCount + ' is below the required full coverage')
}

$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
if (-not $RunName) { $RunName = $stamp + '_' + $Mode }
if (-not $OutRoot) { $OutRoot = Join-Path $Root 'logs\eval_ready\runs' }
$OutRoot = Resolve-InputPath $OutRoot
$RunDir = Join-Path $OutRoot $RunName
New-Item -ItemType Directory -Force -Path $RunDir | Out-Null

$saveName = (Split-Path -Leaf ($PredDir.TrimEnd('\', '/'))) + '_result'
$configPath = Join-Path $RunDir 'config.yaml'

$templateName = 'eval_nocdm.yaml.template'
if ($Mode -eq 'cdm') { $templateName = 'eval_cdm.yaml.template' }
if ($Mode -eq 'full') { $templateName = 'eval_full.yaml.template' }
$templatePath = Join-Path $Root ('configs\' + $templateName)
if (-not (Test-Path -LiteralPath $templatePath)) { Stop-WithError ('config template missing: ' + $templatePath) }

$configText = Read-Utf8 $templatePath
$configText = $configText.Replace('__GT_PATH__', (To-YamlPath $GtPath)).Replace('__PRED_DIR__', (To-YamlPath $PredDir))
Write-Utf8NoBom $configPath ($configText + $Nl)
Write-Step ('config: ' + $configPath)

# --- CDM environment ---------------------------------------------------------
$cdmEnv = $null
if ($Mode -ne 'nocdm') {
    & $Py (Join-Path $Root 'apply_cdm_patch.py') --check *> $null
    if ($LASTEXITCODE -ne 0) {
        Stop-WithError ('Windows-native CDM bridge not installed. Run: ' + $Py + ' apply_cdm_patch.py')
    }
    if (-not (Test-Path -LiteralPath $TexliveRoot)) {
        Stop-WithError ('TeX Live root not found: ' + $TexliveRoot + ' (pass -TexliveRoot)')
    }
    $texBin = Join-Path $TexliveRoot 'bin\windows'
    if (-not (Test-Path -LiteralPath (Join-Path $texBin 'pdflatex.exe'))) {
        Stop-WithError ('pdflatex not found under ' + $texBin + ' (pass -TexliveRoot)')
    }
    if (-not (Test-Path -LiteralPath $MagickDir)) {
        Stop-WithError ('ImageMagick directory not found: ' + $MagickDir + ' (pass -MagickDir)')
    }
    $magickExe = Join-Path $MagickDir 'magick.exe'
    if (-not (Test-Path -LiteralPath $magickExe)) {
        Stop-WithError ('magick.exe not found in ' + $MagickDir + ' (pass -MagickDir)')
    }
    $kpsewhichExe = Join-Path $texBin 'kpsewhich.exe'
    $cjkSty = (& $kpsewhichExe 'CJK.sty' 2>$null | Select-Object -First 1)
    if (-not $cjkSty) {
        Stop-WithError ('CJK.sty not found by kpsewhich under ' + $texBin)
    }
    $env:PATH = $MagickDir + ';' + $texBin + ';' + $env:PATH
    $env:CDM_TEXLIVE_ROOT = $TexliveRoot
    $env:CDM_TEXLIVE_BIN = $texBin
    $env:CDM_CJK_FONT = 'gkai'
    $env:MDPBENCH_CDM_WORKERS = [string]$CdmWorkers
    $cdmEnv = [ordered]@{
        texlive_root = $TexliveRoot
        texlive_bin = $texBin
        magick_dir = $MagickDir
        cjk_sty = $cjkSty
        cjk_font = 'gkai'
        workers = $CdmWorkers
    }
    Write-Step ('CDM env: pdflatex=' + (Join-Path $texBin 'pdflatex.exe') + ' magick=' + $magickExe + ' CJK.sty=' + $cjkSty)
}
$env:PYTHONUTF8 = '1'

# --- run the official evaluator ---------------------------------------------
$pdfLog = Join-Path $RunDir 'pdf_validation.log'
$scoreLog = Join-Path $RunDir 'calculate_scores.log'
$codeResult = Join-Path $MdpBench ('result\' + $saveName)
if (Test-Path -LiteralPath $codeResult) { Remove-Item -LiteralPath $codeResult -Recurse -Force }

Write-Step ('running official pdf_validation.py ...')
$stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
$pdfExit = Invoke-PythonLogged -WorkingDirectory $MdpBench -Arguments @('pdf_validation.py', '--config', $configPath) -LogPath $pdfLog
$stopwatch.Stop()
if ($pdfExit -ne 0) {
    Stop-WithError ('pdf_validation.py failed with exit ' + $pdfExit + '; see ' + $pdfLog)
}
if (-not (Test-Path -LiteralPath $codeResult)) {
    Stop-WithError ('official evaluator produced no result directory: ' + $codeResult + '; see ' + $pdfLog)
}

$resultDir = Join-Path $RunDir $saveName
if (Test-Path -LiteralPath $resultDir) { Remove-Item -LiteralPath $resultDir -Recurse -Force }
Copy-Item -LiteralPath $codeResult -Destination $resultDir -Recurse -Force
if (-not $KeepResultInCodeTree) { Remove-Item -LiteralPath $codeResult -Recurse -Force }
Write-Step ('result: ' + $resultDir)

Write-Step ('running official tools/calculate_scores.py ...')
$scoreExit = Invoke-PythonLogged -WorkingDirectory $MdpBench -Arguments @('tools\calculate_scores.py', '--result_folder', $resultDir) -LogPath $scoreLog

$scoreText = Read-Utf8 $scoreLog
$overallAll = Get-Overall $scoreText 'All'
$overallDigit = Get-Overall $scoreText 'Digit.'
$overallPhoto = Get-Overall $scoreText 'Photo.'
if ($null -eq $overallAll -and $Mode -eq 'cdm') {
    $overallAll = 'see calculate_scores.log'
}

$cdmAll = $null
if ($Mode -ne 'nocdm') {
    $metricPath = Join-Path $resultDir ($saveName + '_metric_result.json')
    if (Test-Path -LiteralPath $metricPath) {
        $cdmAll = (& $Py -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); print((d.get('display_formula',{}).get('all',{}).get('CDM',{}) or {}).get('all',''))" $metricPath | Select-Object -First 1)
    }
    $cdmValue = 0.0
    $parsed = [double]::TryParse([string]$cdmAll, [ref]$cdmValue)
    if ($parsed -and $cdmValue -le 0.0) {
        Stop-WithError ('CDM score is 0.0 - CDM environment is broken; see ' + $pdfLog)
    }
    if (-not $parsed -and $cdmAll -ne 'N/A') {
        Stop-WithError ('CDM metric missing from metric_result.json; see ' + $pdfLog)
    }
}

# --- official page-level task scores (table TEDS etc.) -----------------------
# MDPBench's official task score is the page-level mean; metric_result.*.all.*
# is a pooled per-element average and must not be reported as the benchmark
# table score.  This step is non-fatal; the official evaluator remains primary.
$taskTool = Join-Path $Root 'tools\task_scores.py'
$taskOut = Join-Path $RunDir 'task_scores.json'
$taskExit = $null
$taskScores = $null
if (Test-Path -LiteralPath $taskTool) {
    $taskArgs = @($taskTool, '--result-dir', $resultDir, '--gt', $GtPath, '--out', $taskOut, '--label', ($RunName + '_tasks'))
    if ($ExcludePageList) { $taskArgs += @('--exclude-page-list', $ExcludePageList) }
    $taskExit = Invoke-PythonLogged -WorkingDirectory $Root -Arguments $taskArgs -LogPath (Join-Path $RunDir 'task_scores.log')
    if ($taskExit -eq 0 -and (Test-Path -LiteralPath $taskOut)) {
        $taskScores = Get-Content -Raw -Encoding UTF8 $taskOut | ConvertFrom-Json
    } else {
        Write-Step ('WARNING: task-score extraction failed (exit ' + $taskExit + '); see ' + (Join-Path $RunDir 'task_scores.log'))
    }
} else {
    Write-Step ('WARNING: page-level task-score tool not found: ' + $taskTool)
}

$tableTedsPage = $null
$tableTedsPooled = $null
if ($taskScores) {
    $tableTedsPage = $taskScores.official_page_level.table_teds
    $tableTedsPooled = $taskScores.pooled_element_level.table_teds
}

$summary = [ordered]@{
    run_name = $RunName
    timestamp = (Get-Date).ToString('o')
    mode = $Mode
    root = $Root
    python = $Py
    python_version = ((& $Py -V 2>&1) | Out-String).Trim()
    gt_path = $GtPath
    gt_pages = $gtCount
    pred_dir = $PredDir
    pred_files = $predFiles.Count
    coverage_pct = $coverage
    save_name = $saveName
    config_path = $configPath
    config_sha256 = (Get-FileHash -LiteralPath $configPath -Algorithm SHA256).Hash
    pdf_validation_log = $pdfLog
    calculate_scores_log = $scoreLog
    result_dir = $resultDir
    duration_seconds = [math]::Round($stopwatch.Elapsed.TotalSeconds, 1)
    pdf_validation_exit = $pdfExit
    calculate_scores_exit = $scoreExit
    overall_all = $overallAll
    overall_digit = $overallDigit
    overall_photo = $overallPhoto
    cdm_all = $cdmAll
    cdm_env = $cdmEnv
    task_scores_path = $taskOut
    task_scores_exit = $taskExit
    table_teds_page_level = $tableTedsPage
    table_teds_pooled = $tableTedsPooled
    task_scores = $taskScores
}
$summaryPath = Join-Path $RunDir 'run_summary.json'
Write-Utf8NoBom $summaryPath (($summary | ConvertTo-Json -Depth 30) + $Nl)

Write-Host ''
Write-Host '========== MDPBench evaluation summary =========='
Write-Host ('mode           : ' + $Mode)
Write-Host ('predictions    : ' + $predFiles.Count + ' / ' + $gtCount + ' GT pages (' + $coverage + '%)')
Write-Host ('Overall All    : ' + [string]$overallAll)
Write-Host ('Overall Digit. : ' + [string]$overallDigit)
Write-Host ('Overall Photo. : ' + [string]$overallPhoto)
if ($Mode -ne 'nocdm') { Write-Host ('Formula CDM    : ' + [string]$cdmAll) }
if ($taskScores) {
    Write-Host ('Table TEDS official page-level : ' + [string]$taskScores.official_page_level.table_teds)
    Write-Host ('Table TEDS pooled (diagnostic) : ' + [string]$taskScores.pooled_element_level.table_teds)
}
Write-Host ('duration       : ' + [math]::Round($stopwatch.Elapsed.TotalSeconds, 1) + ' s')
Write-Host ('run folder     : ' + $RunDir)
Write-Host '================================================='

if ($scoreExit -ne 0) {
    Stop-WithError ('calculate_scores.py failed with exit ' + $scoreExit + '; see ' + $scoreLog)
}
if ($null -eq $overallAll) {
    Stop-WithError ('no Overall scores found in ' + $scoreLog)
}
Write-Step 'done'
exit 0