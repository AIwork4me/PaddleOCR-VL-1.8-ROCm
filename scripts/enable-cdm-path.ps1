<#
.SYNOPSIS
  Put the Windows-native CDM toolchain (TeX Live + ImageMagick) on PATH.
.DESCRIPTION
  OmniDocBench CDM shells out to kpsewhich/pdflatex/magick/gs. This machine
  has TeX Live 2026 (with bundled Ghostscript 10.08) and ImageMagick 7, only
  the directories are not on PATH. -SessionOnly changes the current process
  only; otherwise the User PATH is updated (new processes pick it up).
.PARAMETER TexliveBin
  TeX Live bin directory (default: auto-detect $env:USERPROFILE\texlive\2026\bin\windows).
.PARAMETER ImageMagickBin
  ImageMagick directory containing magick.exe (default: <repo-parent>\cdm-tools\imagemagick).
#>
[CmdletBinding()]
param(
    [string] $TexliveBin = "",
    [string] $ImageMagickBin = "",
    [switch] $SessionOnly
)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$repoParent = Split-Path -Parent $repoRoot
if (-not $TexliveBin) {
    $candidates = @(
        (Join-Path $env:USERPROFILE "texlive\2026\bin\windows"),
        (Join-Path $env:USERPROFILE "texlive\2025\bin\windows")
    )
    $TexliveBin = $candidates | Where-Object { Test-Path (Join-Path $_ "pdflatex.exe") } | Select-Object -First 1
}
if (-not $ImageMagickBin) { $ImageMagickBin = Join-Path $repoParent "cdm-tools\imagemagick" }

if (-not $TexliveBin -or -not (Test-Path (Join-Path $TexliveBin "pdflatex.exe"))) {
    throw "TeX Live bin directory not found. Pass -TexliveBin <dir containing pdflatex.exe>."
}
if (-not (Test-Path (Join-Path $ImageMagickBin "magick.exe"))) {
    throw "ImageMagick directory not found. Pass -ImageMagickBin <dir containing magick.exe>."
}
$TexliveBin = [System.IO.Path]::GetFullPath($TexliveBin).TrimEnd('\')
$ImageMagickBin = [System.IO.Path]::GetFullPath($ImageMagickBin).TrimEnd('\')

if ($SessionOnly) {
    $env:PATH = "$TexliveBin;$ImageMagickBin;$env:PATH"
    Write-Host "Session PATH updated." -ForegroundColor Green
} else {
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (-not $userPath) { $userPath = "" }
    $parts = @($userPath -split ';' | Where-Object { $_ -and $_ -notin @($TexliveBin, $ImageMagickBin) })
    $newPath = (@($TexliveBin, $ImageMagickBin) + $parts) -join ';'
    [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
    $env:PATH = "$TexliveBin;$ImageMagickBin;$env:PATH"
    Write-Host "User PATH updated (new terminals inherit it)." -ForegroundColor Green
}
Write-Host "  TeX Live    : $TexliveBin"
Write-Host "  ImageMagick : $ImageMagickBin"
Write-Host ""
Write-Host "Verify with: powershell -ExecutionPolicy Bypass -File eval-infra\02-cdm-environment\verify-windows.ps1"