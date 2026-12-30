@echo off
title LEGO CAD Manual Studio
echo Starting LEGO-to-3D-CAD ^& Visual Manual Studio...
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
  set PY=py -3
) else if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
  set PY="%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
) else (
  set PY=python
)

echo Checking required package (Pillow)...
%PY% -m pip install -q -r requirements.txt

echo Opening browser at http://127.0.0.1:8765 ...
start "" http://127.0.0.1:8765
%PY% app.py
pause
