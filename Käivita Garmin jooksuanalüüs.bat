@echo off
setlocal
cd /d "%~dp0"

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_run_analyzer.ps1"
set "RUN_EXIT_CODE=%ERRORLEVEL%"

if not "%RUN_EXIT_CODE%"=="0" (
    echo.
    echo Programmi kaivitamine ebaonnestus. Vaata uleval olevat veateadet.
    pause
)

exit /b %RUN_EXIT_CODE%
