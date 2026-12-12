@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto setup
where py >nul 2>nul
if errorlevel 1 goto standard
py -3.12 -m venv .venv && goto setup
:standard
python -m venv .venv || goto fail
:setup
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import flask, waitress, psycopg2, pgserver" >nul 2>nul
if errorlevel 1 (
  "%PY%" -m pip install --only-binary=:all: -r requirements-local.txt || goto fail
)
"%PY%" run.py --open
if errorlevel 1 goto fail
exit /b 0
:fail
echo Startup failed. See the error above.
pause
exit /b 1
