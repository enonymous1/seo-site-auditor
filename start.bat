@echo off
rem seo-site-auditor: double-click to start the local web UI.
rem First run creates .venv and installs the package; later runs
rem just start the server and open your browser. Ctrl+C stops it.
setlocal
cd /d "%~dp0"
title seo-site-auditor

if exist ".venv\Scripts\python.exe" goto have_venv
echo First run: creating .venv ...
where py >nul 2>nul
if errorlevel 1 goto try_python
py -3 -m venv .venv
goto venv_done
:try_python
where python >nul 2>nul
if errorlevel 1 goto no_python
python -m venv .venv
:venv_done
if errorlevel 1 goto failed
if not exist ".venv\Scripts\python.exe" goto failed

:have_venv
if exist ".venv\Scripts\seo-auditor.exe" goto run
echo Installing seo-site-auditor into .venv (first run only) ...
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 goto failed

:run
echo Starting seo-site-auditor; your browser will open in a moment.
echo Leave this window open while you use it. Ctrl+C stops the server.
".venv\Scripts\seo-auditor.exe" serve --open
if errorlevel 1 goto failed
exit /b 0

:no_python
echo Python 3.11 or newer was not found on PATH.
echo Install it from https://www.python.org/downloads/ and run start.bat again.
pause
exit /b 1

:failed
echo.
echo Something failed above. The window stays open so you can read it.
pause
exit /b 1
