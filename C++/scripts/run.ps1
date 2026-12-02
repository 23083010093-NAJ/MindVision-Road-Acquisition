<#
.SYNOPSIS
    Run MindVisionRoadAcquisition.exe with the MindVision SDK runtime folder on PATH.

.DESCRIPTION
    The SDK DLL (MVCAMSDK_X64.dll) loads its camera-interface plugins from its own
    folder, so it is used in place instead of being copied next to the executable.
    The OpenCV DLLs are copied next to the executable by the build.

.EXAMPLE
    .\scripts\run.ps1
#>
param(
    [string]$SdkRoot = $(if ($env:MINDVISION_SDK_ROOT) { $env:MINDVISION_SDK_ROOT } else { "C:\Program Files (x86)\MindVision" }),
    [ValidateSet("Release", "Debug")]
    [string]$Config = "Release"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Exe = Join-Path $ProjectRoot "build\$Config\MindVisionRoadAcquisition.exe"

if (-not (Test-Path $Exe)) {
    throw "Executable belum ada: $Exe. Jalankan .\scripts\build.ps1 terlebih dahulu."
}

$RuntimeDir = Join-Path $SdkRoot "SDK\X64"
if (-not (Test-Path (Join-Path $RuntimeDir "MVCAMSDK_X64.dll"))) {
    throw "MVCAMSDK_X64.dll tidak ditemukan di '$RuntimeDir'. Periksa instalasi MindVision SDK atau gunakan -SdkRoot."
}

$env:PATH = "$RuntimeDir;$env:PATH"   # only for this PowerShell process and its children
& $Exe
exit $LASTEXITCODE
