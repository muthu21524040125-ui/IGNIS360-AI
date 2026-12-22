# IGNIS 360 AI — create and populate the Python virtual environment.
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python was not found on PATH. Install Python 3.10+ and retry."
}

$venvPython = Join-Path $PSScriptRoot "venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment at $PSScriptRoot\venv"
    python -m venv (Join-Path $PSScriptRoot "venv")
} else {
    Write-Host "Virtual environment already exists."
}

& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $PSScriptRoot "requirements.txt")

Write-Host ""
Write-Host "Virtual environment is ready."
Write-Host "Activate later with:  .\venv\Scripts\Activate.ps1"
Write-Host "Then start the stack with:  .\start.bat"
