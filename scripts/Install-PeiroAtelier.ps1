# Install Peiro Atelier for the current Windows user.
# - Copies app to %LOCALAPPDATA%\PeiroAtelier
# - Creates Start Menu shortcut
# - Optional Desktop shortcut
# No admin rights required. Works on Windows 10 / 11.

$ErrorActionPreference = "Stop"

$SourceDir = if ($PSScriptRoot) {
    # When run from scripts\, portable package is sibling under dist\
    $fromScripts = Join-Path (Split-Path $PSScriptRoot -Parent) "dist\PeiroAtelier_Portable"
    if (Test-Path (Join-Path $fromScripts "PeiroAtelier.exe")) {
        $fromScripts
    } else {
        # When Install.bat lives inside the portable folder
        Split-Path -Parent $MyInvocation.MyCommand.Path
    }
} else {
    Get-Location
}

# Prefer the folder that contains this script if it has the exe
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (Test-Path (Join-Path $here "PeiroAtelier.exe")) {
    $SourceDir = $here
} elseif (Test-Path (Join-Path $here "..\dist\PeiroAtelier_Portable\PeiroAtelier.exe")) {
    $SourceDir = (Resolve-Path (Join-Path $here "..\dist\PeiroAtelier_Portable")).Path
}

$ExeSource = Join-Path $SourceDir "PeiroAtelier.exe"
if (-not (Test-Path $ExeSource)) {
    Write-Host "ERROR: PeiroAtelier.exe not found next to the installer."
    Write-Host "Expected near: $SourceDir"
    exit 1
}

$InstallDir = Join-Path $env:LOCALAPPDATA "PeiroAtelier"
$StartMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Peiro Atelier"
$DesktopDir = [Environment]::GetFolderPath("Desktop")

Write-Host "============================================================"
Write-Host "  Peiro Atelier — Install"
Write-Host "============================================================"
Write-Host "  From: $SourceDir"
Write-Host "  To:   $InstallDir"
Write-Host ""

New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
New-Item -ItemType Directory -Force -Path $StartMenuDir | Out-Null

# Copy app files (preserve existing data\ if re-installing)
$filesToCopy = @(
    "PeiroAtelier.exe",
    "Footwear_Barcode_Data.xlsx",
    "README_FOR_USER.txt",
    "PACKAGING_README.txt"
)
foreach ($name in $filesToCopy) {
    $src = Join-Path $SourceDir $name
    if (Test-Path $src) {
        Copy-Item -Force -Path $src -Destination (Join-Path $InstallDir $name)
        Write-Host "  Copied $name"
    }
}

# Ensure data folder exists (do not wipe existing stock)
$dataDir = Join-Path $InstallDir "data"
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null

# Create Start Menu shortcut
$WshShell = New-Object -ComObject WScript.Shell
$lnkPath = Join-Path $StartMenuDir "Peiro Atelier.lnk"
$Shortcut = $WshShell.CreateShortcut($lnkPath)
$Shortcut.TargetPath = Join-Path $InstallDir "PeiroAtelier.exe"
$Shortcut.WorkingDirectory = $InstallDir
$Shortcut.WindowStyle = 1
$Shortcut.Description = "Peiro Atelier Inventory Management"
$Shortcut.Save()
Write-Host "  Start Menu: $lnkPath"

# Desktop shortcut
$deskLnk = Join-Path $DesktopDir "Peiro Atelier.lnk"
$DeskShortcut = $WshShell.CreateShortcut($deskLnk)
$DeskShortcut.TargetPath = Join-Path $InstallDir "PeiroAtelier.exe"
$DeskShortcut.WorkingDirectory = $InstallDir
$DeskShortcut.WindowStyle = 1
$DeskShortcut.Description = "Peiro Atelier Inventory Management"
$DeskShortcut.Save()
Write-Host "  Desktop:    $deskLnk"

# Uninstall helper in install dir
$uninstallPs1 = Join-Path $InstallDir "Uninstall-PeiroAtelier.ps1"
@'
$InstallDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$StartMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Peiro Atelier"
$DesktopLnk = Join-Path ([Environment]::GetFolderPath("Desktop")) "Peiro Atelier.lnk"
Write-Host "Removing shortcuts..."
Remove-Item -Force -ErrorAction SilentlyContinue $DesktopLnk
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $StartMenuDir
Write-Host "App files are in: $InstallDir"
Write-Host "Your stock database is in: $InstallDir\data"
Write-Host "Delete that folder manually if you want a full remove (after backup)."
pause
'@ | Set-Content -Path $uninstallPs1 -Encoding UTF8

Write-Host ""
Write-Host "============================================================"
Write-Host "  INSTALL COMPLETE"
Write-Host ""
Write-Host "  Open from Start Menu:  Peiro Atelier"
Write-Host "  Or desktop shortcut:   Peiro Atelier"
Write-Host ""
Write-Host "  Data (backup this):    $InstallDir\data"
Write-Host "============================================================"
Write-Host ""

$launch = Read-Host "Launch Peiro Atelier now? (Y/N)"
if ($launch -match '^[Yy]') {
    Start-Process -FilePath (Join-Path $InstallDir "PeiroAtelier.exe") -WorkingDirectory $InstallDir
}
