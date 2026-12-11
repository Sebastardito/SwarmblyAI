@echo off
rem Swarmbly AI - double-click to start it on Windows (closing this window closes Swarmbly).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1" %*
echo.
pause
