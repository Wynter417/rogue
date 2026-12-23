@echo off
chcp 65001 >nul
setlocal
set "PROJ=%~dp0"
set "PY=%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe"
if not exist "%PY%" set "PY=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"

if exist "%PY%" (
    "%PY%" -c "import pygame" >nul 2>nul
    if errorlevel 1 (
        echo [INFO] pygame not found, installing...
        "%PY%" -m pip install pygame
    )
    start "" "%PY%" "%PROJ%action\main.py"
    exit /b
)

where py >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python 3.13 not found.
    echo Please install it first:
    echo   winget install --id Python.Python.3.13 --exact
    pause
    exit /b
)

py -3.13 -c "import pygame" >nul 2>nul
if errorlevel 1 (
    echo [INFO] installing pygame for Python 3.13...
    py -3.13 -m pip install pygame
)
start "" py -3.13 "%PROJ%action\main.py"