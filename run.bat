@echo off
chcp 65001 >nul
setlocal

set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"

set "APP_EXE=%SCRIPT_DIR%dist\rtmp_recorder_app.exe"
if exist "%APP_EXE%" (
    start "" /D "%SCRIPT_DIR%dist" "%APP_EXE%"
    exit /b 0
)

set "PYTHON=%SCRIPT_DIR%_build_venv\Scripts\python.exe"
if exist "%PYTHON%" (
    "%PYTHON%" "%SCRIPT_DIR%rtmp_recorder_app.py"
    if errorlevel 1 pause
    exit /b %errorlevel%
)

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No executable or Python environment found.
    echo.
    echo Run build.bat first, or set up the environment manually:
    echo   python -m venv _build_venv
    echo   _build_venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

python "%SCRIPT_DIR%rtmp_recorder_app.py"
if errorlevel 1 pause
