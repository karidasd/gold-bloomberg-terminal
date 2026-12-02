@echo off
title GOLD // BLOOMBERG TERMINAL (XAUUSD)
color 06
cls

echo ============================================================================
echo               GOLD // BLOOMBERG TERMINAL  (XAUUSD COCKPIT)
echo        Live MT5 + Macro Correlations + News/Calendar + Bot Control
echo ============================================================================
echo.

cd /d "%~dp0"

set "PY_EXE="
if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
) else (
    py -3 --version >nul 2>&1
    if %errorlevel% equ 0 (
        set "PY_EXE=py -3"
    ) else (
        set "PY_EXE=python"
    )
)

echo [1/2] Using Python: %PY_EXE%
echo [2/2] Starting Terminal Server on http://127.0.0.1:8095 ...
echo.

start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8095"

%PY_EXE% -m uvicorn backend.app:app --host 127.0.0.1 --port 8095 --log-level warning

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Terminal server exited with an error.
    echo Make sure dependencies are installed: pip install -r requirements.txt
    pause
)
