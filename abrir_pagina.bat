@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem La clave de NVIDIA NIM sale de este archivo; no se escribe aqui.
for /f "usebackq tokens=1,* delims==" %%a in ("%USERPROFILE%\.cortex_secrets\nvidia.env") do set "%%a=%%~b"
set AGENTE_MODELO=openai/nvidia/nemotron-3-ultra-550b-a55b
set PYTHONUTF8=1
start "" http://localhost:8620/
py -3.14 -u servidor.py
