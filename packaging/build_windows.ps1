# Build SermonTranslator for Windows.
# Usage (PowerShell, from repo root):   .\packaging\build_windows.ps1            # CPU + NVIDIA GPU support
#                                       .\packaging\build_windows.ps1 -NoCuda    # smaller, CPU only
param([switch]$NoCuda)
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true  # fail on pip/pyinstaller errors (PowerShell 7.3+)
Set-Location (Join-Path $PSScriptRoot "..")

python -m venv .venv-build   # needs Python 3.10-3.12 on PATH
.\.venv-build\Scripts\Activate.ps1
python -m pip install --upgrade pip
if ($NoCuda) { pip install ".[dev]" } else { pip install ".[dev,cuda]" }

pyinstaller packaging\sermon_translator.spec --noconfirm --clean

# Check the packaged app can load all its components.
$p = Start-Process -FilePath dist\SermonTranslator\SermonTranslator.exe -ArgumentList "--self-test" -Wait -PassThru
if ($p.ExitCode -ne 0) {
  Get-Content "$env:LOCALAPPDATA\SermonTranslator\self-test.txt" -ErrorAction SilentlyContinue
  throw "Packaged app self-test failed"
}
Write-Host "Packaged app self-test passed"

# Optional installer: requires Inno Setup (https://jrsoftware.org/isinfo.php)
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (Test-Path $iscc) {
  & $iscc packaging\installer.iss
  Write-Host "Built dist\SermonTranslator-Setup.exe"
} else {
  Compress-Archive -Path dist\SermonTranslator\* -DestinationPath dist\SermonTranslator-windows.zip -Force
  Write-Host "Built dist\SermonTranslator-windows.zip (install Inno Setup for a proper installer)"
}
