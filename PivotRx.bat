@echo off
rem PivotRx launcher: double-click this file to open PivotRx in your browser.
cd /d "%~dp0"
title PivotRx

if not exist ".venv\Scripts\activate.bat" (
    echo Could not find the .venv folder in %CD%
    echo Follow the Install steps in README.md first, then double-click this file again.
    pause
    exit /b 1
)
call ".venv\Scripts\activate.bat"

python -c "import streamlit" >nul 2>&1
if errorlevel 1 (
    echo Installing the app's parts. This happens once and takes a minute or two...
    python -m pip install -e ".[app]"
    if errorlevel 1 (
        echo.
        echo The install did not finish. See the messages above.
        pause
        exit /b 1
    )
)

echo Starting PivotRx. Your browser will open in a moment.
echo Keep this window open while you use the app. Close it to stop PivotRx.
echo.
python -m pivotrx.app
pause
