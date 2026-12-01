@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Mouse Keyboard Simulator - Launcher
cd /d "%~dp0\.."

echo.
echo ========================================
echo Mouse Keyboard Simulator
echo ========================================
echo.

set "PYTHON_EXE="

REM 1. Explicit override via environment variable
if defined MKS_PYTHON (
    if exist "%MKS_PYTHON%" set "PYTHON_EXE=%MKS_PYTHON%"
)

REM 2. Project-local virtualenv
if not defined PYTHON_EXE (
    if exist "venv\Scripts\python.exe" set "PYTHON_EXE=%CD%\venv\Scripts\python.exe"
)
if not defined PYTHON_EXE (
    if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=%CD%\.venv\Scripts\python.exe"
)

REM 3. Active conda environment
if not defined PYTHON_EXE (
    if defined CONDA_PREFIX (
        if exist "%CONDA_PREFIX%\python.exe" set "PYTHON_EXE=%CONDA_PREFIX%\python.exe"
    )
)

REM 4. Optional scripts\环境配置.ini custom CONDA_ENV_PATH
if not defined PYTHON_EXE (
    if exist "scripts\环境配置.ini" (
        for /f "usebackq tokens=1,* delims==" %%A in ("scripts\环境配置.ini") do (
            if /i "%%~A"=="CONDA_ENV_PATH" (
                for /f "tokens=* delims= " %%V in ("%%B") do (
                    if exist "%%~V\python.exe" set "PYTHON_EXE=%%~V\python.exe"
                )
            )
        )
    )
)

REM 5. Fallback to PATH python
if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
    )
)

if not defined PYTHON_EXE (
    echo [ERROR] Python not found. Please install Python 3.8+ or set MKS_PYTHON.
    pause
    exit /b 1
)

echo Using Python: "%PYTHON_EXE%"

if not exist "main.py" (
    echo [ERROR] main.py not found in %CD%
    pause
    exit /b 1
)

REM Pre-flight dependency check so missing PyQt5 is visible before elevation
"%PYTHON_EXE%" -X utf8 -c "import PyQt5" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Selected Python environment is missing PyQt5.
    echo Please run: "%PYTHON_EXE%" -m pip install -r requirements.txt
    echo Or set MKS_PYTHON / scripts\环境配置.ini to your virtual environment.
    pause
    exit /b 1
)

REM Launch main.py (main.py handles UAC elevation and graceful fallback)
"%PYTHON_EXE%" -X utf8 main.py %*
if errorlevel 1 (
    echo.
    echo [ERROR] Program exited with code %errorlevel%.
    pause
    exit /b %errorlevel%
)
endlocal
