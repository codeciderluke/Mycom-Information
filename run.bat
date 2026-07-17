@echo off
rem ---------------------------------------------------------------------------
rem  System Information Viewer launcher.
rem
rem  Creates the .venv virtual environment and installs dependencies on first
rem  run, then starts the app. Safe to run repeatedly: setup is skipped once the
rem  environment is in place.
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"

set "VENV_DIR=%~dp0.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "VENV_PYW=%VENV_DIR%\Scripts\pythonw.exe"

rem --- 1. Create the virtual environment if it is missing --------------------
if not exist "%VENV_PY%" (
    echo [setup] Creating virtual environment in .venv ...
    where py >nul 2>&1
    if errorlevel 1 (
        python -m venv "%VENV_DIR%"
    ) else (
        py -3 -m venv "%VENV_DIR%"
    )
    if errorlevel 1 goto :no_python
)

rem --- 2. Install dependencies if they are not importable --------------------
"%VENV_PY%" -c "import PyQt5, psutil" >nul 2>&1
if errorlevel 1 (
    echo [setup] Installing dependencies from requirements.txt ...
    "%VENV_PY%" -m pip install --disable-pip-version-check -q -r requirements.txt
    if errorlevel 1 goto :pip_failed
)

rem --- 3. Launch without a console window ------------------------------------
echo [run] Starting System Information ...
start "System Information" "%VENV_PYW%" "%~dp0system_info_viewer.py"
exit /b 0

:no_python
echo.
echo [error] Python 3.10+ was not found on PATH.
echo         Install it from https://www.python.org/downloads/ and try again.
echo.
pause
exit /b 1

:pip_failed
echo.
echo [error] Failed to install dependencies.
echo         Check your network connection and try again.
echo.
pause
exit /b 1
