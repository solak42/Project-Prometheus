@echo off
setlocal
title Project Prometheus v1.0.1 - Realm Awakening

set "ROOT_DIR=%~dp0"
set "VENV_PY=%ROOT_DIR%backend\.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [ERROR] Local Python environment not found at:
    echo   %VENV_PY%
    echo Please follow the README.md setup steps to install Python dependencies.
    pause
    exit /b 1
)

if not exist "%ROOT_DIR%frontend\dist\index.html" (
    echo [ERROR] Compiled offline frontend bundle not found at:
    echo   %ROOT_DIR%frontend\dist\index.html
    echo Please run "npm run build" inside the frontend folder once to build the offline UI.
    pause
    exit /b 1
)

"%VENV_PY%" "%ROOT_DIR%launcher.py" %*
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [Project Prometheus exited with code %EXIT_CODE%.]
    pause
)

endlocal
exit /b %EXIT_CODE%
