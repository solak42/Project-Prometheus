@echo off
setlocal
title Project Prometheus v1.1.0-dev.10 - Standalone Installer Builder

set "ROOT_DIR=%~dp0"
set "VENV_PY=%ROOT_DIR%backend\.venv\Scripts\python.exe"
set "FRONTEND_DIR=%ROOT_DIR%frontend"
set "DIST_HTML=%FRONTEND_DIR%\dist\index.html"
set "INSTALLER_DIR=%ROOT_DIR%installer"
set "SPEC_FILE=%INSTALLER_DIR%\prometheus.spec"
set "ISS_FILE=%INSTALLER_DIR%\prometheus_v11_dev.iss"
set "FROZEN_EXE=%INSTALLER_DIR%\dist\ProjectPrometheus\ProjectPrometheus.exe"
set "SETUP_EXE=%INSTALLER_DIR%\output\Project_Prometheus_Setup_1.1.0-dev.10.exe"

echo ====================================================================
echo   PROJECT PROMETHEUS v1.1.0-dev.10 - Sovereign Worlds
echo   Standalone Windows Installer Build Script (PyInstaller + Inno)
echo ====================================================================

if not exist "%VENV_PY%" (
    echo [ERROR] Python virtual environment not found at: %VENV_PY%
    exit /b 1
)

if /I "%~1"=="--rebuild-frontend" goto :build_frontend
if not exist "%DIST_HTML%" goto :build_frontend
echo [1/4] Using verified compiled offline frontend: %DIST_HTML%
goto :build_pyinstaller

:build_frontend
echo [1/4] Building offline frontend bundle...
pushd "%FRONTEND_DIR%"
call npm run build
if errorlevel 1 (
    popd
    echo [ERROR] Frontend build failed.
    exit /b 1
)
popd

:build_pyinstaller
echo [2/4] Building standalone executable with PyInstaller...
"%VENV_PY%" -m PyInstaller --noconfirm --clean --distpath "%INSTALLER_DIR%\dist" --workpath "%INSTALLER_DIR%\build" "%SPEC_FILE%"
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    exit /b 1
)

if not exist "%FROZEN_EXE%" (
    echo [ERROR] Expected executable not produced: %FROZEN_EXE%
    exit /b 1
)

echo [3/4] Running offline self-check on packaged executable...
"%FROZEN_EXE%" --check-only
if errorlevel 1 (
    echo [ERROR] Packaged executable self-check failed.
    exit /b 1
)

set "ISCC_EXE="
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not "%ISCC_EXE%"=="" goto :found_iscc
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not "%ISCC_EXE%"=="" goto :found_iscc
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not "%ISCC_EXE%"=="" goto :found_iscc
for /f "delims=" %%I in ('where iscc.exe 2^>nul') do set "ISCC_EXE=%%I"

:found_iscc
if "%ISCC_EXE%"=="" (
    echo [ERROR] Inno Setup 6 compiler ISCC.exe not found.
    echo         Install via: winget install JRSoftware.InnoSetup
    exit /b 1
)

echo [4/4] Compiling Windows installer with Inno Setup 6...
echo       Compiler: %ISCC_EXE%
"%ISCC_EXE%" "%ISS_FILE%"
if errorlevel 1 (
    echo [ERROR] Inno Setup compilation failed.
    exit /b 1
)

if not exist "%SETUP_EXE%" (
    echo [ERROR] Expected installer not produced: %SETUP_EXE%
    exit /b 1
)

echo.
echo ====================================================================
echo   SUCCESS! Standalone Windows Installer created:
echo   %SETUP_EXE%
echo ====================================================================
endlocal
exit /b 0