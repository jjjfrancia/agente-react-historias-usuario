@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".env" (
  echo Falta el archivo .env en esta carpeta. Copia .env.example como .env y pon tus claves.
  pause
  exit /b 1
)
rem El modelo y las claves salen de .env; no se escriben aqui.
for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do set "%%a=%%~b"
set PYTHONUTF8=1
start "" http://localhost:8620/
py -3.14 -u servidor.py
