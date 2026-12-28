@echo off
setlocal
cd /d "%~dp0" || goto :error

rem Con runtime propio (paquete entregable) o con el .venv del proyecto (desarrollo).
set "PY=%~dp0runtime\python.exe"
if exist "%PY%" (
  set "TCL_LIBRARY=%~dp0runtime\tcl\tcl8.6"
  set "TK_LIBRARY=%~dp0runtime\tcl\tk8.6"
) else (
  set "PY=%~dp0..\.venv\Scripts\python.exe"
)
if not exist "%PY%" goto :incompleto
if not exist "%~dp0FTIR_Centro\app.py" goto :incompleto

"%PY%" -B -m FTIR_Centro.app %*
if errorlevel 1 goto :error
exit /b 0

:incompleto
echo No se encuentra Python ni la carpeta FTIR_Centro.
echo Extrae todo el ZIP y abre INICIAR.bat desde la carpeta extraida.
pause
exit /b 1

:error
echo No se pudo iniciar la aplicacion. Revisa el mensaje de arriba.
pause
exit /b 1
