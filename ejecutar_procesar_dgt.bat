@echo off
title Procesar Matriculaciones DGT
color 0A

echo ========================================================
echo        PROCESANDO MATRICULACIONES DGT (INCREMENTAL)
echo ========================================================
echo.

:: Cambiar al disco y directorio del proyecto
E:
cd "E:\Proyecto_DGT"

:: Ejecutar el script usando el ejecutable exacto de Python de tu entorno
"C:\Users\kano_\AppData\Local\Python\pythoncore-3.14-64\python.exe" "E:\Proyecto_DGT\procesar_dgt.py"

echo.
echo ========================================================
echo                 PROCESO FINALIZADO
echo ========================================================
echo.
pause