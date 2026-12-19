<#
.SYNOPSIS
  Install Tickframe DEMO-ONLY EA files into a Windows MetaTrader 5 Data Folder
  and optionally compile TickframeDemo.mq5 with MetaEditor.
.EXAMPLE
  .\Tools\windows\install_mt5_ea.ps1 -Mt5DataFolder "$env:APPDATA\MetaQuotes\Terminal\<HASH>\MQL5" -MetaEditorPath "C:\Program Files\MetaTrader 5\metaeditor64.exe"
#>
param(
  [Parameter(Mandatory = $true)]
  [string]$Mt5DataFolder,
  [string]$MetaEditorPath = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$ExpertsDst = Join-Path $Mt5DataFolder "Experts\Tickframe"
$IncludeDst = Join-Path $Mt5DataFolder "Include\USTS"

New-Item -ItemType Directory -Force -Path $ExpertsDst | Out-Null
New-Item -ItemType Directory -Force -Path $IncludeDst | Out-Null

Copy-Item -Force (Join-Path $RepoRoot "EA\Experts\TickframeDemo.mq5") $ExpertsDst
Copy-Item -Force (Join-Path $RepoRoot "EA\Experts\TickframeFoundation.mq5") $ExpertsDst
Copy-Item -Recurse -Force (Join-Path $RepoRoot "EA\Include\USTS\*") $IncludeDst

Write-Host "[OK] Copied TickframeDemo.mq5, TickframeFoundation.mq5, and USTS headers into $Mt5DataFolder"

if ($MetaEditorPath -and (Test-Path $MetaEditorPath)) {
  $TargetMq5 = Join-Path $ExpertsDst "TickframeDemo.mq5"
  $LogPath = Join-Path $ExpertsDst "TickframeDemo.compile.log"
  Write-Host "[BUILD] Compiling $TargetMq5 via MetaEditor..."
  & $MetaEditorPath "/compile:$TargetMq5" "/log:$LogPath" | Out-Null
  if (Test-Path $LogPath) {
    Get-Content $LogPath
  }
} else {
  Write-Host "[INFO] Open MetaEditor and compile Experts\Tickframe\TickframeDemo.mq5 manually (DEMO Hedging account only)."
}
