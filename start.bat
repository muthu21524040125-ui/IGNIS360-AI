@echo off
REM IGNIS 360 AI — start backend (8000) and frontend (5173), then open the UI.
setlocal EnableDelayedExpansion
cd /d "%~dp0"

set "VENV_ACTIVATE="
if exist "venv\Scripts\activate.bat" set "VENV_ACTIVATE=venv\Scripts\activate.bat"
if not defined VENV_ACTIVATE if exist ".venv\Scripts\activate.bat" set "VENV_ACTIVATE=.venv\Scripts\activate.bat"
if not defined VENV_ACTIVATE (
    echo Virtual environment not found. Run setup_venv.bat first.
    exit /b 1
)

if not exist ".env" (
    echo Creating .env from .env.example
    copy /Y ".env.example" ".env" >nul
)

call "%VENV_ACTIVATE%"
set "PYTHONPATH=%CD%"

echo Starting IGNIS 360 AI backend on http://127.0.0.1:8000
start "IGNIS 360 AI Backend" cmd /k "cd /d "%CD%" && call %VENV_ACTIVATE% && set PYTHONPATH=%CD% && python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload"

if exist "frontend\package.json" (
    echo Starting IGNIS 360 AI frontend on http://localhost:5173
    start "IGNIS 360 AI Frontend" cmd /k "cd /d "%CD%\frontend" && npm run dev -- --host localhost --port 5173"
) else (
    echo Frontend folder is missing package.json. Skip UI start.
)

echo Opening browser...
timeout /t 3 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo Backend:  http://127.0.0.1:8000/api/health
echo Frontend: http://localhost:5173
echo Close the Backend and Frontend windows to stop the stack.
endlocal
