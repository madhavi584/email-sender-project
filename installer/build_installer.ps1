$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$specFile = Join-Path $scriptDir "setup.iss"
$exeFile = Join-Path $projectRoot "dist\main.exe"

if (-not (Test-Path $exeFile)) {
    throw "Build artifact not found: $exeFile. Run PyInstaller first."
}

$iscc = Get-Command iscc -ErrorAction SilentlyContinue
if ($iscc) {
    & $iscc.Source $specFile
    exit $LASTEXITCODE
}

$commonPaths = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
)

foreach ($path in $commonPaths) {
    if (Test-Path $path) {
        & $path $specFile
        exit $LASTEXITCODE
    }
}

throw "Inno Setup compiler not found. Install Inno Setup 6, then rerun this script."
