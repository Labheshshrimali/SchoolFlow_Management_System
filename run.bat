@echo off
setlocal
set "PYTHON_CMD="

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import flask" >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=.venv\Scripts\python.exe"
)

if not defined PYTHON_CMD (
    python -c "import flask" >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=python"
)

if not defined PYTHON_CMD (
    if not exist ".venv\Scripts\python.exe" (
        echo Creating a local Python environment...
        python -m venv .venv
        if errorlevel 1 goto no_python
    )
    echo Flask is missing. Installing project dependencies; internet access may be required...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto install_failed
    set "PYTHON_CMD=.venv\Scripts\python.exe"
)

echo Starting SchoolFlow with %PYTHON_CMD%...
"%PYTHON_CMD%" app.py
if errorlevel 1 (
    echo.
    echo SchoolFlow stopped with an error. Read the message above.
    pause
    exit /b 1
)
exit /b 0

:no_python
echo Python could not create the virtual environment. Install Python 3 and try again.
pause
exit /b 1

:install_failed
echo.
echo Dependency installation failed. If this computer is offline, connect to the internet
echo and run this file again, or install requirements.txt from a local wheel folder.
echo You can also use another Python installation that already has Flask installed.
pause
exit /b 1
