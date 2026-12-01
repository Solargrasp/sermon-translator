# Build whisper.cpp's server with Vulkan, so speech recognition can run on any graphics card
# (AMD Radeon, Intel Arc, NVIDIA). Output: packaging\whispercpp\windows\ (bundled into the app).
# Usage (PowerShell, repo root):  .\packaging\build_whispercpp.ps1
param([string]$Version = "v1.9.6")
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
Set-Location (Join-Path $PSScriptRoot "..")

$out = "packaging\whispercpp\windows"
if (Test-Path "$out\whisper-server.exe") { Write-Host "whisper.cpp already built in $out"; exit 0 }

# Vulkan SDK: only needed to compile (shader compiler + headers). Users only need a graphics driver.
if (-not $env:VULKAN_SDK -or -not (Test-Path $env:VULKAN_SDK)) {
  $ver = (Invoke-RestMethod "https://vulkan.lunarg.com/sdk/latest/windows.txt").ToString().Trim()
  Write-Host "Installing Vulkan SDK $ver"
  $installer = Join-Path ([IO.Path]::GetTempPath()) "vulkan-sdk.exe"
  $urls = @("https://sdk.lunarg.com/sdk/download/$ver/windows/vulkansdk-windows-X64-$ver.exe",
            "https://sdk.lunarg.com/sdk/download/$ver/windows/VulkanSDK-$ver-Installer.exe")
  $ok = $false
  foreach ($u in $urls) { try { Invoke-WebRequest $u -OutFile $installer; $ok = $true; break } catch { Write-Host "Not at $u" } }
  if (-not $ok) { throw "Could not download the Vulkan SDK $ver" }
  Start-Process -FilePath $installer -ArgumentList "--accept-licenses","--default-answer","--confirm-command","install" -Wait
  $env:VULKAN_SDK = "C:\VulkanSDK\$ver"
  $env:PATH = "$env:VULKAN_SDK\Bin;$env:PATH"
}
Write-Host "VULKAN_SDK = $env:VULKAN_SDK"

$src = "build\whisper.cpp-src"
$bld = "build\whisper.cpp-build"
if (-not (Test-Path $src)) { git clone --depth 1 --branch $Version https://github.com/ggml-org/whisper.cpp $src }
cmake -S $src -B $bld -DGGML_VULKAN=ON -DGGML_NATIVE=OFF -DBUILD_SHARED_LIBS=ON `
      -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=ON -DWHISPER_BUILD_SERVER=ON -DWHISPER_SDL2=OFF
cmake --build $bld --config Release -j --target whisper-server

New-Item -ItemType Directory -Force $out | Out-Null
$bin = if (Test-Path "$bld\bin\Release") { "$bld\bin\Release" } else { "$bld\bin" }
Copy-Item "$bin\whisper-server.exe", "$bin\*.dll" $out
Get-ChildItem $out | Format-Table Name, Length
if (-not (Test-Path "$out\ggml-vulkan.dll")) { throw "ggml-vulkan.dll missing: Vulkan support didn't build" }
Write-Host "Built whisper.cpp $Version with Vulkan into $out"
