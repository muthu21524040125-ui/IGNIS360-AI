@echo off
REM IGNIS 360 AI — create and populate the Python virtual environment.
setlocal
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo Python was not found on PATH. Install Python 3.10+ and retry.
    exit /b 1
)

if exist ".venv\Scripts\python.exe" if not exist "venv\Scripts\python.exe" (
    echo Using existing .venv
    goto :install
)

if not exist "venv\Scripts\python.exe" (
    echo Creating virtual environment at %CD%\venv
    python -m venv venv
    if errorlevel 1 (
        echo Failed to create the virtual environment.
        exit /b 1
    )
) else (
    echo Virtual environment already exists.
)

:install
if exist "%CD%\venv\Scripts\activate.bat" (
    call "%CD%\venv\Scripts\activate.bat"
) else (
    call "%CD%\.venv\Scripts\activate.bat"
)
python -m pip install --upgrade pip
python -m pip install -r "%CD%\requirements.txt"

echo.
echo Virtual environment is ready.
echo Activate later with:  venv\Scripts\activate
echo Then start the stack with:  start.bat
endlocal
