# Build SermonTranslator for Windows.
# Usage (PowerShell, from repo root):   .\packaging\build_windows.ps1            # CPU + NVIDIA GPU support
#                                       .\packaging\build_windows.ps1 -NoCuda    # smaller, CPU only
param([switch]$NoCuda)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

py -3.11 -m venv .venv-build
.\.venv-build\Scripts\Activate.ps1
python -m pip install --upgrade pip
if ($NoCuda) { pip install ".[dev]" } else { pip install ".[dev,cuda]" }

pyinstaller packaging\sermon_translator.spec --noconfirm --clean

# Optional installer: requires Inno Setup (https://jrsoftware.org/isinfo.php)
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (Test-Path $iscc) {
  & $iscc packaging\installer.iss
  Write-Host "Built dist\SermonTranslator-Setup.exe"
} else {
  Compress-Archive -Path dist\SermonTranslator\* -DestinationPath dist\SermonTranslator-windows.zip -Force
  Write-Host "Built dist\SermonTranslator-windows.zip (install Inno Setup for a proper installer)"
}
