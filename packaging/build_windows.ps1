# Build the Windows installer.
# Usage (PowerShell, from repo root):
#   .\packaging\build_windows.ps1          # Standard edition: works on every PC (speech recognition on the CPU)
#   .\packaging\build_windows.ps1 -Cuda    # NVIDIA edition: adds GPU libraries (~700 MB more) for fast recognition
param([switch]$Cuda)
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true  # fail on pip/pyinstaller errors (PowerShell 7.3+)
Set-Location (Join-Path $PSScriptRoot "..")

# Graphics-card speech recognition (AMD/Intel/NVIDIA via Vulkan). Skipped if already built.
pwsh -NoProfile -File packaging\build_whispercpp.ps1

python -m venv .venv-build   # needs Python 3.11 or 3.12 on PATH
.\.venv-build\Scripts\Activate.ps1
python -m pip install --upgrade pip
if ($Cuda) { pip install ".[dev,cuda]" } else { pip install ".[dev]" }

$version = python packaging\version.py
$name = if ($Cuda) { "SermonTranslator-NVIDIA-Setup" } else { "SermonTranslator-Setup" }
$edition = if ($Cuda) { "NVIDIA" } else { "Standard" }
Write-Host "Building Sermon Translator $version ($edition edition)"

pyinstaller packaging\sermon_translator.spec --noconfirm --clean

# Check the packaged app can load all its components.
$p = Start-Process -FilePath dist\SermonTranslator\SermonTranslator.exe -ArgumentList "--self-test" -Wait -PassThru
if ($p.ExitCode -ne 0) {
  Get-Content "$env:LOCALAPPDATA\SermonTranslator\self-test.txt" -ErrorAction SilentlyContinue
  throw "Packaged app self-test failed"
}
Write-Host "Packaged app self-test passed"

# Installer: requires Inno Setup (https://jrsoftware.org/isinfo.php)
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (Test-Path $iscc) {
  & $iscc "/DAppVersion=$version" "/DOutputName=$name" "/DEdition=$edition" packaging\installer.iss
  Write-Host "Built dist\$name.exe"
} else {
  Compress-Archive -Path dist\SermonTranslator\* -DestinationPath "dist\$name.zip" -Force
  Write-Host "Built dist\$name.zip (install Inno Setup for a proper installer)"
}
