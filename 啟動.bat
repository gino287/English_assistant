@echo off
cd /d "%~dp0"
start "English Vocab" cmd /k "C:\conda\python.exe app.py"
timeout /t 4 /nobreak >nul
start http://localhost:5000
pause