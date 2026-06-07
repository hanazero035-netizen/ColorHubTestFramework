@echo off
cd /d "%~dp0"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\run_full_stability_tests.ps1"
echo.
echo Exit code: %ERRORLEVEL%
pause
exit /b %ERRORLEVEL%
