@echo off
title Procesar Matriculaciones DGT
color 0A

echo ========================================================
echo        PROCESANDO MATRICULACIONES DGT (INCREMENTAL)
echo ========================================================
echo.

:: Cambiar al directorio donde reside este script
cd /d "%~dp0"

:: Ejecutar el script usando el entorno virtual limpio local
set "VENV_PYTHON=E:\venvs\proyecto_dgt\Scripts\python.exe"
if not exist "%VENV_PYTHON%" (
    echo [ERROR] No se encontro el entorno virtual en %VENV_PYTHON%
    exit /b 1
)
"%VENV_PYTHON%" "%~dp0procesar_dgt.py"

echo.
echo ========================================================
echo                 PROCESO FINALIZADO
echo ========================================================
echo.
pause
