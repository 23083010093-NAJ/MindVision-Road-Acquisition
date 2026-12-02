<#
.SYNOPSIS
    Configure, build and test the C++ version with Visual Studio 2022 (x64).

.EXAMPLE
    .\scripts\build.ps1 -OpenCVDir "C:\opencv\build"

.EXAMPLE
    .\scripts\build.ps1 -SdkRoot "D:\MindVision" -OpenCVDir "C:\opencv\build" -Config Debug
#>
param(
    [string]$SdkRoot = $(if ($env:MINDVISION_SDK_ROOT) { $env:MINDVISION_SDK_ROOT } else { "C:\Program Files (x86)\MindVision" }),
    [string]$OpenCVDir = $env:OpenCV_DIR,
    [ValidateSet("Release", "Debug")]
    [string]$Config = "Release",
    [switch]$Clean,
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BuildDir = Join-Path $ProjectRoot "build"

if (-not (Get-Command cmake -ErrorAction SilentlyContinue)) {
    throw "cmake tidak ditemukan. Instal CMake 3.21+ (atau gunakan 'Developer PowerShell for VS 2022')."
}
if (-not $OpenCVDir) {
    throw "Lokasi OpenCV belum diatur. Gunakan -OpenCVDir 'C:\opencv\build' atau set environment variable OpenCV_DIR."
}
if (-not (Test-Path (Join-Path $OpenCVDir "OpenCVConfig.cmake"))) {
    throw "OpenCVConfig.cmake tidak ada di '$OpenCVDir'. Arahkan ke folder <opencv>\build."
}
if (-not (Test-Path $SdkRoot)) {
    throw "Folder MindVision SDK tidak ditemukan: '$SdkRoot'. Gunakan -SdkRoot."
}

if ($Clean -and (Test-Path $BuildDir)) {
    Remove-Item -Recurse -Force $BuildDir
}

$sdkCMake = $SdkRoot -replace '\\', '/'
$cvCMake = $OpenCVDir -replace '\\', '/'

Write-Host "== Configure ==" -ForegroundColor Cyan
cmake -S $ProjectRoot -B $BuildDir -G "Visual Studio 17 2022" -A x64 `
    "-DMINDVISION_SDK_ROOT=$sdkCMake" `
    "-DOpenCV_DIR=$cvCMake"
if ($LASTEXITCODE -ne 0) { throw "CMake configure gagal." }

Write-Host "== Build ($Config) ==" -ForegroundColor Cyan
cmake --build $BuildDir --config $Config --parallel
if ($LASTEXITCODE -ne 0) { throw "Build gagal." }

if (-not $SkipTests) {
    Write-Host "== Test (tanpa kamera) ==" -ForegroundColor Cyan
    ctest --test-dir $BuildDir -C $Config --output-on-failure
    if ($LASTEXITCODE -ne 0) { throw "Unit test gagal." }
}

Write-Host "Selesai: $BuildDir\$Config\MindVisionRoadAcquisition.exe" -ForegroundColor Green
Write-Host "Jalankan dengan: .\scripts\run.ps1 -Config $Config"
