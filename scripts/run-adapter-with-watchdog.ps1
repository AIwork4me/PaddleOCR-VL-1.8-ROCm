<#
.SYNOPSIS
  Run the PaddleOCR-VL-1.8 adapter with a hard stall watchdog and merge attempts.
.DESCRIPTION
  The current adapter cannot interrupt a running generation (no hard page
  timeout on Windows). This wrapper starts the adapter over the remaining page
  set, watches the run ledger, and when no new page completes for -StallMinutes
  it kills the process tree, records the stalled page as failed and restarts on
  the remaining pages in a fresh attempt directory. At the end all attempt
  output directories are merged into -OutDir with a merged schema-v2
  _run_stats.json and an evidence summary. Predictions from completed pages are
  never discarded.
.PARAMETER PageList
  Fixed page list (one image file name per line), e.g. the 10-page smoke list.
.PARAMETER MaxNewTokens
  0 keeps the official default (8192 per crop, long-tail risk); a smaller cap
  bounds per-crop latency but may truncate output (record it in the evidence).
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)] [string] $ImgDir,
    [Parameter(Mandatory=$true)] [string] $PageList,
    [Parameter(Mandatory=$true)] [string] $OutDir,
    [Parameter(Mandatory=$true)] [string] $ModelsRoot,
    [string] $VenvPython = "",
    [string] $AdapterDir = "",
    [string] $Mode = "GPU_HYBRID",
    [int] $VlmBatch = -1,
    [int] $MaxNewTokens = 0,
    [double] $RepetitionPenalty = 0,
    [switch] $UseCache,
    [double] $StallMinutes = 10,
[int] $PollSeconds = 15,
    [int] $MaxStallEvents = 20,
    [switch] $MergeOnly
)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $AdapterDir) { $AdapterDir = Join-Path $repoRoot "adapters\paddleocr-vl-1.8" }
if (-not $VenvPython) { $VenvPython = Join-Path $repoRoot ".venv-vl18-rocm\Scripts\python.exe" }
if (-not (Test-Path $VenvPython)) { throw "venv python not found: $VenvPython" }
$ImgDir = [System.IO.Path]::GetFullPath($ImgDir)
$OutDir = [System.IO.Path]::GetFullPath($OutDir)
$PageList = [System.IO.Path]::GetFullPath($PageList)
$ModelsRoot = ($ModelsRoot -replace '\\', '/')
$allPages = @(Get-Content -Encoding UTF8 $PageList | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() })
if ($allPages.Count -eq 0) { throw "empty page list: $PageList" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

function Read-LedgerPages([string] $dir) {
    $ledger = $null
    $ledgerAlt = Join-Path ($dir.TrimEnd('\') + '__evidence') "_ledger.json"
    if (Test-Path $ledgerAlt) { $ledger = $ledgerAlt }
    if (-not $ledger -or -not (Test-Path $ledger)) { return @{} }
    try {
        $obj = Get-Content -Raw -Encoding UTF8 $ledger | ConvertFrom-Json
        $result = @{}
        if ($obj.pages) {
            foreach ($prop in $obj.pages.PSObject.Properties) { $result[$prop.Name] = $prop.Value }
        }
        return $result
    } catch { return @{} }
}

function Get-AttemptDirs {
    $dirs = @()
    if (Test-Path $OutDir) { $dirs += $OutDir }
    $dirs += @(Get-ChildItem $OutDir -Directory -Filter 'attempt*' -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike '*__*' } | Sort-Object Name | ForEach-Object { $_.FullName })
    return $dirs
}

$failed = @()
$attempts = @()
if (-not $MergeOnly) {
    # Crash-resilient resume: pages already present in this run directory are not redone.
    $existingDirs = @(Get-AttemptDirs)
    $existingStems = @{}
    foreach ($d in $existingDirs) {
        foreach ($mf in @(Get-ChildItem $d -File -Filter "*.md" -ErrorAction SilentlyContinue)) { $existingStems[$mf.BaseName] = $true }
        $pages = Read-LedgerPages $d
        foreach ($k in $pages.Keys) { $existingStems[[System.IO.Path]::GetFileNameWithoutExtension($k)] = $true }
    }
    $remaining = @($allPages | Where-Object { -not $existingStems.ContainsKey([System.IO.Path]::GetFileNameWithoutExtension($_)) })
    $usedNumbers = @(Get-ChildItem $OutDir -Directory -Filter "attempt*" -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike "*__*" } | ForEach-Object { [int]($_.Name -replace "attempt", "") })
    $attemptIndex = 1
    if ($usedNumbers.Count -gt 0) { $attemptIndex = ($usedNumbers | Measure-Object -Maximum).Maximum + 1 }
    elseif ($remaining.Count -lt $allPages.Count) { $attemptIndex = 2 }
    if ($remaining.Count -eq 0) { Write-Host "All pages already present in $OutDir; skipping inference." -ForegroundColor Green }
    while ($remaining.Count -gt 0) {
        if ($attemptIndex -gt (1 + $MaxStallEvents)) { throw "too many stalled attempts; giving up" }
        if ($attemptIndex -eq 1) { $attemptDir = $OutDir } else { $attemptDir = Join-Path $OutDir ("attempt{0}" -f $attemptIndex) }
        New-Item -ItemType Directory -Force -Path $attemptDir | Out-Null
        $listFile = Join-Path $attemptDir "pages.txt"
        $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllLines($listFile, [string[]]$remaining, $utf8NoBom)
        $adapterArgs = @((Join-Path $AdapterDir "run_adapter.py"),
            '--img-dir', $ImgDir, '--page-list', $listFile, '--out-dir', $attemptDir,
            '--models-root', $ModelsRoot, '--mode', $Mode, '--vlm-batch', "$VlmBatch")
        if ($MaxNewTokens -gt 0) { $adapterArgs += @('--max-new-tokens', "$MaxNewTokens") }
        if ($RepetitionPenalty -gt 0) { $adapterArgs += @('--repetition-penalty', "$RepetitionPenalty") }
        if ($UseCache) { $adapterArgs += @('--use-cache') }
        $stdout = Join-Path $attemptDir "stdout.log"
        $stderr = Join-Path $attemptDir "stderr.log"
        $proc = Start-Process -FilePath $VenvPython -ArgumentList $adapterArgs -PassThru -NoNewWindow -RedirectStandardOutput $stdout -RedirectStandardError $stderr
        $attempt = [ordered]@{ attempt = $attemptIndex; dir = $attemptDir; pages = @($remaining); started = (Get-Date).ToString('o'); stalled_page = $null; exit_code = $null; completed = 0 }
        $lastCount = (Read-LedgerPages $attemptDir).Count
        $lastProgress = Get-Date
        while (-not $proc.HasExited) {
            Start-Sleep -Seconds $PollSeconds
            $pages = Read-LedgerPages $attemptDir
            $count = $pages.Count
            if ($count -gt $lastCount) { $lastCount = $count; $lastProgress = Get-Date }
            $stalledMinutes = ((Get-Date) - $lastProgress).TotalMinutes
            if ($stalledMinutes -ge $StallMinutes) {
                $done = @(@($pages.Keys))
                $stuck = $null
                foreach ($p in $remaining) { if ($done -notcontains $p) { $stuck = $p; break } }
                if (-not $stuck) { break }
                Write-Host "WATCHDOG: no page completed for $([math]::Round($stalledMinutes,1)) min; killing attempt $attemptIndex, marking failed: $stuck" -ForegroundColor Yellow
                & taskkill /PID $proc.Id /T /F 2>&1 | Out-Null
                Start-Sleep -Seconds 3
                $attempt.stalled_page = $stuck
                $failed += $stuck
                break
            }
        }
        if (-not $proc.HasExited) { try { $proc.WaitForExit(5000) | Out-Null } catch {} }
        try { $proc.Refresh() } catch {}
        $attempt.exit_code = $(if ($proc.HasExited) { $proc.ExitCode } else { $null })
        $pages = Read-LedgerPages $attemptDir
        $done = @(@($pages.Keys))
        $attempt.completed = $done.Count
        $attempt.finished = (Get-Date).ToString('o')
        $attempts += [pscustomobject]$attempt
        $remaining = @($remaining | Where-Object { $done -notcontains $_ -and $failed -notcontains $_ })
        $attemptIndex += 1
    }
}

# ---- merge attempts into OutDir (cache ledgers once; O(n) not O(n^2)) ----
$attemptDirs = @(Get-AttemptDirs)
$attemptPageMaps = @()
$attemptMdStems = @{}
foreach ($d in $attemptDirs) {
    $map = Read-LedgerPages $d
    $attemptPageMaps += ,@($d, $map)
    $stems = @{}
    foreach ($mf in @(Get-ChildItem $d -File -Filter '*.md' -ErrorAction SilentlyContinue)) { $stems[$mf.BaseName] = $true }
    $attemptMdStems[$d] = $stems
}
$pagesOut = [ordered]@{}
$failedOut = @()
foreach ($p in $allPages) {
    $stem = [System.IO.Path]::GetFileNameWithoutExtension($p)
    $found = $null
    foreach ($d in $attemptDirs) { if ($attemptMdStems[$d].ContainsKey($stem)) { $found = $d; break } }
    if ($found) {
        if ($found -ne $OutDir) { Copy-Item (Join-Path $found ($stem + '.md')) (Join-Path $OutDir ($stem + '.md')) -Force }
        $info = $null
        $attemptDirOfPage = $null
        foreach ($pair in $attemptPageMaps) {
            if ($pair[1].ContainsKey($p)) { $info = $pair[1][$p]; $attemptDirOfPage = $pair[0]; break }
        }
        $pagesOut[$p] = [ordered]@{ status = 'ok'; seconds = $(if ($info) { $info.seconds } else { $null }); source = 'attempt'; attempt_dir = $attemptDirOfPage }
    } else {
        $pagesOut[$p] = [ordered]@{ status = 'failed: watchdog'; seconds = $null; source = 'fresh' }
        $failedOut += $p
    }
}
$stats = [ordered]@{
    schema_version = 2
    engine = 'paddleocr-vl-1.8-official'
    selected_pages = $allPages.Count
    count = $allPages.Count
    ok = $allPages.Count - $failedOut.Count
    fail = $failedOut.Count
    newly_processed = $pagesOut.Count
    skipped_existing = 0
    pages = $pagesOut
    failed_pages = $failedOut
    invocations = @($attempts)
    watchdog = [ordered]@{ stall_minutes = $StallMinutes; max_new_tokens = $MaxNewTokens; repetition_penalty = $RepetitionPenalty; use_cache = [bool]$UseCache; attempts = $attempts.Count; failed_pages = $failedOut }
}
$statsPath = Join-Path $OutDir '_run_stats.json'
$utf8NoBom2 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($statsPath, ($stats | ConvertTo-Json -Depth 8), $utf8NoBom2)
$evDir = ($OutDir.TrimEnd('\') + '__evidence')
New-Item -ItemType Directory -Force -Path $evDir | Out-Null
$summaryPath = Join-Path $evDir 'watchdog-summary.json'
[System.IO.File]::WriteAllText($summaryPath, ([ordered]@{ attempts = $attempts; failed_pages = $failedOut; stall_minutes = $StallMinutes; max_new_tokens = $MaxNewTokens; repetition_penalty = $RepetitionPenalty; use_cache = [bool]$UseCache } | ConvertTo-Json -Depth 8), $utf8NoBom2)
Write-Host ""
Write-Host ("Merged {0}/{1} pages into {2}; failed={3}" -f ($allPages.Count - $failedOut.Count), $allPages.Count, $OutDir, $failedOut.Count) -ForegroundColor Green
if ($failedOut.Count -gt 0) { Write-Host ("Failed pages: " + ($failedOut -join ', ')) -ForegroundColor Yellow; exit 2 }
exit 0