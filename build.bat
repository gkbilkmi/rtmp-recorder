@echo off
chcp 65001 >nul
setlocal

set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"

set "VENV=%SCRIPT_DIR%_build_venv"
set "PYTHON=%VENV%\Scripts\python.exe"
set "PIP=%VENV%\Scripts\pip.exe"

if not exist "%PYTHON%" (
    echo [1/3] Creating virtual environment _build_venv ...
    where python >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python not found. Please install Python 3.10 or newer.
        pause
        exit /b 1
    )
    python -m venv "%VENV%"
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

echo [2/3] Installing dependencies ...
"%PIP%" install -r "%SCRIPT_DIR%requirements.txt"
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

echo [3/3] Building Stream Recorder to dist\rtmp_recorder_app.exe ...
"%PYTHON%" -m PyInstaller --noconfirm --clean "%SCRIPT_DIR%rtmp_recorder_app.spec"
if errorlevel 1 (
    echo [ERROR] Build failed.
    pause
    exit /b 1
)

echo.
echo Done: %SCRIPT_DIR%dist\rtmp_recorder_app.exe
echo Run run.bat or double-click the exe above.
pause
