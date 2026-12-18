@echo off
rem PivotRx launcher: double-click this file to open PivotRx in your browser.
rem The first time, it also puts a PivotRx icon on your desktop.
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
    python -m pip install -e ".[app,pdf]"
    if errorlevel 1 (
        echo.
        echo The install did not finish. See the messages above.
        pause
        exit /b 1
    )
)

rem Add a "PivotRx" icon to the desktop if there isn't one. It opens this file
rem with this window minimized, so you only see the app in your browser.
set "PIVOTRX_DIR=%~dp0"
powershell -NoProfile -Command "$d=[Environment]::GetFolderPath('Desktop'); $l=Join-Path $d 'PivotRx.lnk'; if (-not (Test-Path $l)) { $s=(New-Object -ComObject WScript.Shell).CreateShortcut($l); $s.TargetPath=$env:PIVOTRX_DIR+'PivotRx.bat'; $s.WorkingDirectory=$env:PIVOTRX_DIR; $s.IconLocation=$env:PIVOTRX_DIR+'assets\pivotrx.ico'; $s.WindowStyle=7; $s.Description='Open PivotRx'; $s.Save(); Write-Host 'Added a PivotRx icon to your desktop.' }"

echo Starting PivotRx. Your browser will open in a moment.
echo Keep this window open (you can minimize it) while you use the app.
echo Close it to stop PivotRx.
echo.
python -m pivotrx.app
pause
