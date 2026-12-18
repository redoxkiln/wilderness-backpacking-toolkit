@echo off
rem Starts the route planner map app and opens it in your browser. Close this window to stop it.
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" planner_app.py %*
) else (
  py -3 planner_app.py %* || python planner_app.py %*
)
pause
