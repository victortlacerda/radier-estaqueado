@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PY=python
where python >nul 2>nul || set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
rem Abre o app: radier, estacas, solo, calculo no PLAXIS 3D e resultados na mesma tela.
cd /d "%~dp0"
title App de radier estaqueado - deixe esta janela aberta
%PY% app_radier_estaqueado.py %*
if errorlevel 1 pause
