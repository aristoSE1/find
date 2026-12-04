@echo off
setlocal
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 (
  echo Install uv 0.13.4 first. See README.md.
  pause
  exit /b 1
)
uv sync --locked --python 3.11
if errorlevel 1 goto failed
uv run --locked --no-sync python scripts/activity_demo.py --open-console
if errorlevel 1 goto failed
echo.
echo Offline rehearsal finished. No real Google account was changed.
pause
exit /b 0
:failed
echo.
echo The demonstration failed. Keep the output and investigate before retrying.
pause
exit /b 1
