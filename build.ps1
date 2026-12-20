# Builds dist\PoE2BuildOverlay.exe (single portable file).
# Needs Python 3.10+ on the build machine only; the .exe runs without Python.
# The venv and PyInstaller's work folder live in %TEMP% because deep project
# paths exceed Windows' 260-character limit for some native DLLs.
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$work = Join-Path $env:TEMP "poe2ov-build"
$venv = Join-Path $work "venv"

if (-not (Test-Path "$venv\Scripts\python.exe")) {
    python -m venv $venv
    & "$venv\Scripts\python.exe" -m pip install --upgrade pip
}
& "$venv\Scripts\python.exe" -m pip install -r "$here\requirements.txt"

& "$venv\Scripts\python.exe" -m PyInstaller `
    --noconfirm --clean --onefile --windowed `
    --name PoE2BuildOverlay `
    --workpath "$work\pyi" --specpath "$work" `
    --distpath "$here\dist" `
    --collect-all webview `
    "$here\overlay.py"

Write-Host "Fertig: $here\dist\PoE2BuildOverlay.exe"
