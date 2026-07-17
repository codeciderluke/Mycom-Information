@echo off
rem ---------------------------------------------------------------------------
rem  Build the release executable into dist\SystemInfoViewer.exe
rem
rem  Reuses the .venv created by run.bat, installing PyInstaller into it on the
rem  first build. The result is a single self-contained file with no console
rem  window.
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"

set "VENV_DIR=%~dp0.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [setup] No virtual environment yet - creating it ...
    where py >nul 2>&1
    if errorlevel 1 (
        python -m venv "%VENV_DIR%"
    ) else (
        py -3 -m venv "%VENV_DIR%"
    )
    if errorlevel 1 goto :no_python
    "%VENV_PY%" -m pip install --disable-pip-version-check -q -r requirements.txt
    if errorlevel 1 goto :pip_failed
)

"%VENV_PY%" -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo [setup] Installing PyInstaller ...
    "%VENV_PY%" -m pip install --disable-pip-version-check -q pyinstaller
    if errorlevel 1 goto :pip_failed
)

echo [build] Cleaning previous output ...
if exist "%~dp0build" rmdir /s /q "%~dp0build"
if exist "%~dp0dist"  rmdir /s /q "%~dp0dist"

echo [build] Building release executable ...
"%VENV_PY%" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --windowed ^
    --name SystemInfoViewer ^
    --collect-submodules PyQt5.QtPrintSupport ^
    --exclude-module tkinter ^
    --exclude-module PyQt5.QtWebEngineWidgets ^
    system_info_viewer.py
if errorlevel 1 goto :build_failed

echo.
echo [done] dist\SystemInfoViewer.exe
echo.
echo Reminder: this binary links against the GPL build of PyQt5. If you
echo distribute it, you must also make the corresponding source available
echo under the GPL. See README.md and THIRD_PARTY_NOTICES.md.
exit /b 0

:no_python
echo.
echo [error] Python 3.10+ was not found on PATH.
pause
exit /b 1

:pip_failed
echo.
echo [error] Failed to install dependencies.
pause
exit /b 1

:build_failed
echo.
echo [error] PyInstaller build failed - see the output above.
pause
exit /b 1
